"""Past-only receiver extension of SHADOW; no attempt windows or source feedback."""
from copy import deepcopy
from datetime import datetime, timezone
from . import HISTORICAL
from .integrity import ROOT
from .policy_adapters import Policies
from .receiver_events import LIVE, MOCK_LABEL, REAL_LABEL, ReceiverEventAdapter, validate_receiver_event
from .receiver_parser import LineFramer, ReceiverTelemetryParser, TelemetryError, UnsupportedTelemetry
from .receiver_transport import MockSerialTransport, ReadOnlySerialTransport
from .receiver_safety import load_settings
from .recorded_capture import RECORDED, RECORDED_LABEL, RECORDED_NOTICE, RecordedSerialTransport
from Application.Environment.actions import action


class LiveShadowSession:
    def __init__(self, root=ROOT, policies=None, session_id='host:mock-fixture-8b'):
        self.settings=load_settings(root)
        if not isinstance(session_id,str) or not session_id.startswith('host:'):
            raise ValueError('Host session identifier must be explicitly namespaced')
        self.policies=policies or Policies(root)
        self.session_id=session_id
        self.transport=None;self.origin=None;self.elapsed=0.;self.ended=False
        self.connection='DISCONNECTED';self.telemetry='WAITING FOR HARDWARE APPROVAL'
        self.framer=LineFramer(self.settings['maximum_line_bytes']);self.parser=ReceiverTelemetryParser()
        self.adapter=ReceiverEventAdapter();self.raw_records=[];self.events=[];self.observations=[];self.accepted=[]
        self.segment=0;self.boot_id=None;self.device_id=None;self.observed=None;self.role=None
        self.last_error=None;self.last_event=None;self.last_rx=None;self.last_valid=None;self.last_uptime=None
        self.last_interval=None;self.seen=set();self.duplicate_count=0;self.rejected=0;self.port=None
        self.ignored=0;self.frame_context=None;self.receipt=None;self.capture_provenance=None
        self.last_legacy_id=None;self.payload_reported_tx=None;self.gps=None
        self.recommendations=self._recommend()

    @property
    def label(self):
        if self.origin==RECORDED: return RECORDED_LABEL
        return REAL_LABEL if self.origin=='REAL_SERIAL' else MOCK_LABEL if self.origin else 'DISCONNECTED — NO RECEIVER EVIDENCE'

    @property
    def source_mode(self):
        return RECORDED if self.origin==RECORDED else LIVE

    def _recommend(self):
        # Reuse the original adapter's unsupported-context branch, without
        # ingesting historical data or supplying an invented PDR/burst state.
        rows=self.policies.recommend(None,HISTORICAL,self.observed)
        for row in rows:
            row.update(source_mode=self.source_mode,evidence_label=self.label,source_origin=self.origin)
            if row['recommended_configuration'] is None: row['support']='UNKNOWN TX DENOMINATOR / PACKET ID; INSUFFICIENT EVIDENCE'
            if self.origin==RECORDED and row['recommended_configuration'] is None:
                row['reason']='INSUFFICIENT EVIDENCE — VERIFIED PDR UNKNOWN'
                row['support']='NO VERIFIED TX ATTEMPT LEDGER; RECEIVER PHY CONFIGURATION UNKNOWN'
        return rows

    def log(self, kind, **data):
        self.events.append(dict(log_index=len(self.events)+1,source_event_index=len(self.raw_records),
            kind=kind,source_mode=self.source_mode,evidence_label=self.label,source_origin=self.origin,
            logical_time_s=self.elapsed,radio_command_sent=False,data=deepcopy(data),
            input_provenance=deepcopy(dict(receipt=self.receipt,frame=self.frame_context))))

    def _boundary(self, reason):
        self.segment+=1;self.boot_id=None;self.device_id=None;self.observed=None;self.role=None
        self.last_uptime=None;self.last_interval=None;self.seen.clear();self.last_valid=None
        self.last_legacy_id=None;self.payload_reported_tx=None;self.gps=None
        self.recommendations=self._recommend()
        self.log('RECEIVER_BOUNDARY',reason=reason,segment=self.segment)

    def start_mock(self, records):
        self._start(MockSerialTransport(records))

    def start_recorded(self, root=ROOT):
        transport=RecordedSerialTransport(root)
        self.capture_provenance=deepcopy(transport.provenance)
        self._start(transport)

    def start_approved_receiver(self, transport):
        if type(transport) is not ReadOnlySerialTransport or self.settings['hardware_enabled'] is not True:
            raise PermissionError('Stage A session cannot open hardware; Stage B requires separately reviewed runtime integration')
        self._start(transport)

    def _start(self, transport):
        if self.transport is not None or self.ended: raise ValueError('Create a fresh session; no automatic reconnect')
        self.origin=transport.origin
        try: transport.open()
        except (OSError,ValueError,PermissionError) as error:
            self.connection='ERROR';self.last_error=str(error);self.log('CONNECTION_ERROR',reason=str(error));raise
        self.transport=transport
        self.port=getattr(transport,'port',None)
        self.connection='DISCONNECTED' if self.origin==RECORDED else 'MOCK TEST' if self.origin=='MOCK_SERIAL' else 'CONNECTED'
        self.telemetry='NO TELEMETRY'
        self.recommendations=self._recommend()
        self.log('SESSION_START',reason='REPLAYING SAVED CAPTURE' if self.origin==RECORDED else
                 'Explicit mock start' if self.origin=='MOCK_SERIAL' else 'Approved receiver open')

    def _frames(self, frames):
        for frame in frames:
            self.frame_context=dict(start_byte=frame.start_byte,end_byte=frame.end_byte,line_number=frame.line_number)
            if frame.error:
                self._reject(frame.data,frame.error)
                continue
            if not frame.data or set(frame.data)=={61}:
                self.ignored+=1
                self.log('IGNORED_INPUT',reason='Empty line' if not frame.data else 'Separator line',raw_hex=frame.data.hex())
                continue
            try: record=self.parser.parse(frame.data)
            except TelemetryError as error:
                self._reject(frame.data,str(error),isinstance(error,UnsupportedTelemetry));continue
            self._accept(record)
        self.frame_context=None

    def _reject(self, raw, reason, unsupported=False):
        self.rejected+=1;self.last_error=reason
        self.telemetry='UNSUPPORTED TELEMETRY' if unsupported else 'ERROR'
        self.log('UNSUPPORTED_TELEMETRY' if unsupported else 'PARSE_FAILURE',reason=reason,raw_hex=raw.hex())

    def _accept(self, record):
        kind=record['kind'];boot=record['boot_id']
        if kind=='DATA':
            if self.last_legacy_id is not None and record['packet_id']<=self.last_legacy_id:
                self.log('LEGACY_ID_AMBIGUITY',reason='Repeated/decreasing payload ID; no confirmed RF duplicate, boot or loss')
                if record['packet_id']<self.last_legacy_id:
                    self._boundary('Payload ID moved backwards; reset/wrap/reordering unverified')
            self.last_legacy_id=record['packet_id']
            self.payload_reported_tx=deepcopy(record['payload_reported_tx']);self.gps=deepcopy(record['gps'])
        if kind=='BOOT' or boot is not None and self.boot_id is not None and boot!=self.boot_id:
            self._boundary('Explicit BOOT' if kind=='BOOT' else 'Reported receiver boot changed; TX boot remains unknown')
        if boot is not None: self.boot_id=boot
        if record['device_id'] is not None: self.device_id=record['device_id']
        if kind=='RX':
            key=(boot,record['receiver_uptime_us'],record['config_id'],record['payload_hex'])
            if key in self.seen:
                self.duplicate_count+=1;self.log('DUPLICATE',reason='Repeated serial reception identity; excluded from RX count',raw=record['raw']);return
            if self.last_uptime is not None and record['receiver_uptime_us']<self.last_uptime:
                self._boundary('Receiver clock moved backwards; ambiguous reset/order, no TX-loss inference')
                self.boot_id=boot
            self.seen.add(key)
        if record['config_id'] is not None:
            if self.observed!=record['config_id']:
                self.last_uptime=None;self.last_interval=None
            self.observed=record['config_id']
        if record['role'] is not None: self.role=record['role']
        timestamp=datetime.now(timezone.utc).isoformat() if self.origin=='REAL_SERIAL' else None
        if self.origin==RECORDED:
            timestamp=self.receipt['host_received_utc'] if self.receipt else None
        event=validate_receiver_event(self.adapter.convert(record,len(self.accepted)+1,self.session_id,
            self.segment,self.elapsed,self.origin,timestamp))
        self.accepted.append(event);self.last_event=event;self.last_valid=self.elapsed
        self.telemetry='SUPPORTED LEGACY DATA SYNTAX' if kind=='DATA' else 'SUPPORTED DIAGNOSTIC SYNTAX'
        self.log(kind,event=event,reason=record.get('reason','Diagnostic record accepted'),raw=record['raw'])
        if kind in {'RX','DATA'}:
            uptime=record['receiver_uptime_us']
            self.last_interval=(uptime-self.last_uptime)/1e6 if uptime is not None and self.last_uptime is not None else None
            self.last_uptime=uptime;self.last_rx=event;self.observations.append(event)
            self.log('MISSING_FIELDS',reason='TX boot, attempts, losses and verified PDR remain UNKNOWN; receiver PHY not independently verified')
        if kind=='ERROR': self.last_error=record['reason'];self.telemetry='ERROR'
        if self.role==2: self.last_error='Unexpected transmitter role reported; SHADOW sends no commands'
        self.recommendations=self._recommend()
        for recommendation in self.recommendations: self.log('RECOMMENDATION',**recommendation)

    def step(self):
        if self.ended or self.transport is None: return False
        if len(self.raw_records)>=self.settings['maximum_session_records']:
            self.last_error='Session record limit reached; stopped without reopening'
            self.close();return False
        try: result=self.transport.read()
        except (OSError,ValueError) as error:
            self.last_error=str(error);self.connection='ERROR';self.log('READ_ERROR',reason=str(error));self.close();return False
        if result.elapsed_s<self.elapsed:
            self.last_error='Nonchronological transport clock';self.connection='ERROR';self.close()
            raise ValueError(self.last_error)
        self.elapsed=result.elapsed_s
        self.receipt=deepcopy(getattr(self.transport,'last_receipt',None))
        self.raw_records.append(dict(index=len(self.raw_records)+1,kind=result.kind,elapsed_s=self.elapsed,
            raw_hex=result.data.hex(),detail=result.detail,source_origin=self.origin,evidence_label=self.label,
            host_receipt=deepcopy(self.receipt)))
        if result.kind=='DATA':
            if self.connection not in {'CONNECTED','MOCK TEST'} and self.origin!=RECORDED:
                self._reject(result.data,'Data arrived outside an open connection')
            else: self._frames(self.framer.feed(result.data))
        elif result.kind=='DISCONNECTED':
            self._frames(self.framer.flush());self._boundary('Serial connection lost')
            self.connection='CONNECTION LOST';self.telemetry='NO TELEMETRY';self.log('DISCONNECTED',reason=result.detail)
            if self.origin=='REAL_SERIAL': self.close()
        elif result.kind=='RECONNECTED':
            if self.origin!='MOCK_SERIAL': raise PermissionError('Automatic real reconnect prohibited')
            self._frames(self.framer.flush());self._boundary('Simulated reconnection')
            self.connection='MOCK TEST';self.telemetry='NO TELEMETRY';self.log('MOCK_RECONNECTED',reason=result.detail)
        elif result.kind=='TIMEOUT':
            if self.last_valid is None or self.elapsed-self.last_valid>=self.settings['no_telemetry_seconds']:
                self.telemetry='NO TELEMETRY'
            self.log('TIMEOUT',reason=result.detail or 'No serial bytes; RF losses UNKNOWN')
        elif result.kind=='END': self.close()
        return True

    def close(self):
        if self.ended: return
        self._frames(self.framer.flush())
        if self.transport is not None: self.transport.close()
        self.ended=True
        if self.connection in {'CONNECTED','MOCK TEST'}: self.connection='DISCONNECTED'
        self.policies.verify_unchanged();self.log('SESSION_END',reason='Read stream stopped; no radio command')

    def run(self):
        while self.step(): pass
        return self.view()

    def view(self):
        signals=self.observations
        summary=dict(source_mode=self.source_mode,evidence_label=self.label,source_origin=self.origin,
            event_schema='8B.1' if self.origin==RECORDED or self.payload_reported_tx else '8B.0',
            received=len(signals),duplicates=self.duplicate_count,rejected_lines=self.rejected,
            ignored_lines=self.ignored,accepted_legacy_data=sum(e['source_record']['kind']=='DATA' for e in signals),
            consumed_events=len(self.raw_records),ended=self.ended,attempts=None,losses=None,verified_pdr=None,
            unknown_attempt_count=None,window_count=0,transmission_energy=None,switching_overhead=None,
            current_loss_burst=None,policy_counterfactual_pdr=None,training=False,model_updates=False,
            no_radio_control=True,source_influenced_by_recommendations=False,
            mean_rssi_dbm=sum(x['rssi_dbm'] for x in signals)/len(signals) if signals else None,
            mean_snr_db=sum(x['snr_db'] for x in signals)/len(signals) if signals else None)
        ids=[e['packet_id'] for e in signals if e['packet_id'] is not None]
        summary.update(packet_id_min=min(ids) if ids else None,packet_id_max=max(ids) if ids else None,
            rssi_min=min((e['rssi_dbm'] for e in signals),default=None),rssi_max=max((e['rssi_dbm'] for e in signals),default=None),
            snr_min=min((e['snr_db'] for e in signals),default=None),snr_max=max((e['snr_db'] for e in signals),default=None))
        panel=dict(connection=self.connection,telemetry_status=self.telemetry,format='phase3-probe-0.1.1 (syntax; current firmware unverified)',
            hardware_enabled=False,approval='WAITING FOR HARDWARE APPROVAL',port=self.port,
            boot_id=self.boot_id,device_id=self.device_id,host_session_id=self.session_id,segment=self.segment,
            last_error=self.last_error,role=self.role,last_reception_interval_s=self.last_interval,
            elapsed_s=self.elapsed,clock='MOCK FIXTURE CLOCK' if self.origin=='MOCK_SERIAL' else 'HOST MONOTONIC CLOCK')
        if self.payload_reported_tx:
            panel['format']='legacy-data-12 (payload-reported parameters; receiver PHY UNKNOWN)'
        if self.origin==RECORDED:
            panel.update(connection='DISCONNECTED',playback='REPLAY COMPLETE' if self.ended else 'REPLAYING SAVED CAPTURE',
                approval='HARDWARE APPROVAL CONSUMED — NEW APPROVAL REQUIRED',port=None,
                clock='ORIGINAL HOST RECEIPT CLOCK; PLAYBACK SPEED IS PRESENTATION ONLY',notice=RECORDED_NOTICE,
                captured_port=self.capture_provenance['captured_port'])
        return deepcopy(dict(summary=summary,receiver=panel,observed_configuration=self.observed,
            capture_provenance=self.capture_provenance,payload_reported_tx=self.payload_reported_tx,gps=self.gps,
            accepted_records=self.observations[-80:],
            observed_tuple=action(self.observed) if self.observed is not None else None,
            last_received=self.last_rx,last_event=self.last_event,recommendations=self.recommendations,
            events=self.events[-80:],window=None,open_window=False,windows=[],recent_attempts=[],current_loss_burst=None))
