"""Validated telemetry -> persistent outcome -> guarded recommendation/control."""
from pathlib import Path
import json, math, os, threading, time
from . import VERSION, MODEL_VERSION, PHYSICAL, SYNTHETIC, RENDEZVOUS
from .evidence import MeasurementGate, parse_line, registers_match
from .learning import Learner, Parameters, context, cost
from .protocol import Kind
from .safety import Safety, MODES
from .store import ExperienceStore, encoded


class Controller:
    def __init__(self, folder, qualification, key, scenario='UNLABELLED', distance_m=None,
                 clock=time.monotonic, wall=time.time, parameters=None):
        if distance_m is not None and (not math.isfinite(distance_m) or distance_m < 0):
            raise ValueError('Distance must be supplied, finite and nonnegative')
        self.folder = Path(folder).resolve(); self.folder.mkdir(parents=True, exist_ok=True)
        self.q, self.key, self.scenario, self.distance = qualification, key, scenario, distance_m
        self.clock, self.wall = clock, wall
        self.lock = threading.RLock()
        self.safety = Safety(qualification, clock, wall)
        self.gate = MeasurementGate(qualification, qualification.domain)
        self.store = ExperienceStore(self.folder/'experiences.sqlite3', qualification.domain)
        self.learner = Learner(self.store, parameters, physical_gate=self.gate.authentic)
        self.previous = None; self.ctx = context(None, scenario)
        self.transport = None; self.connected = False; self.phase = 'AWAITING APPROVAL'
        self.applied = None; self.requested = None; self.link = False; self.peer_boot = None
        self.rx_boot = None; self.session = None; self.transaction = 0; self.dwell = 0
        self.latest = None; self.result = None; self.history = []; self.events = []
        self.invalid_windows = 0; self.scheduled_at = None; self.exploration = False
        self.recommendation = self.recommend()
        self.raw = (self.folder/f'raw-{time.time_ns()}.jsonl').open('x', encoding='utf-8')

    def event(self, kind, **details):
        item = dict(time=self.wall(), event=kind, **details)
        self.events.append(item); self.events = self.events[-150:]
        self.store.audit(item)

    def recommend(self):
        eligible_configs=self.q.configurations if self.q.domain==SYNTHETIC or self.wall()<self.q.expires_utc else ()
        return self.learner.choose(self.ctx, self.wall(), self.applied or RENDEZVOUS,
            eligible_configs, self.q.fallback, self.dwell,
            switch_airtime_ms=4*cost(25)['packet_airtime_ms'], exploration=self.exploration)

    def attach(self, transport):
        with self.lock:
            if self.transport is not None: raise PermissionError('No automatic reconnect')
            self.transport = transport
            transport.open(); self.connected = True
            self.event('SERIAL_OPENED_ONCE', port=self.safety.authority['port'])
            if 'write' in self.safety.authority['allowed_actions']:transport.send('READ')

    def ingest(self, raw):
        with self.lock:
            self.raw.write(encoded(dict(host_utc=self.wall(), domain=self.q.domain, raw_hex=raw.hex()))+'\n')
            self.raw.flush()
            os.fsync(self.raw.fileno())
            if raw.startswith((b'B1,', b'E1,', b'S1,')):
                self.event('FIRMWARE_DIAGNOSTIC', line=raw.decode('ascii',errors='replace').strip())
                if raw.startswith((b'B1,', b'E1,')):
                    self.gate.invalidate('REBOOT_OR_FIRMWARE_ERROR'); self.link = False
                    self.safety.disarm('REBOOT_OR_FIRMWARE_ERROR'); self.phase = 'RECOVERING'
                if raw.startswith(b'B1,'):
                    try:
                        fields=raw.strip().split(b',')
                        if fields[1]!=b'RX' or int(fields[2],16)!=self.q.rx_node or int(fields[4],16)!=self.q.rx_firmware:raise ValueError('Wrong receiver identity')
                        self.rx_boot=int(fields[3],16)
                        if self.rx_boot<=0:raise ValueError('Invalid boot')
                        self.event('RECEIVER_USB_IDENTITY',boot=self.rx_boot,qualification='Firmware-reported identity; physical receipt still required')
                    except (ValueError,IndexError) as error:self.rx_boot=None;self.event('REJECTED_IDENTITY',reason=str(error))
                if raw.startswith(b'S1,'):
                    try:
                        fields=raw.strip().split(b','); state=int(fields[2])
                        self.phase={0:'RENDEZVOUS',1:'CONTROL PROPOSED',2:'ACKNOWLEDGED',3:'SWITCHING',4:'APPLIED',5:'LINK VERIFIED',6:'DISARMED'}[state]
                        if state in (0,6):
                            self.link=False;self.applied=None
                            if self.gate.window:
                                self.gate.invalidate('WINDOW_ENDED_WITHOUT_SUMMARY');self.invalid_windows+=1;self.gate.window=None
                            # Auto starts a new bounded trial only after a valid prior outcome.
                            if state==0 and self.result and self.result.get('valid') and self.safety.mode==MODES[2]:self.scheduled_at=self.clock()+10
                    except (ValueError,IndexError,KeyError): self.gate.invalidate('INVALID_STATE_DIAGNOSTIC')
                return
            try:
                t = parse_line(raw, self.key)
            except ValueError as error:
                self.gate.invalidate('SERIAL_PARSE_ERROR'); self.event('REJECTED_LINE', reason=str(error)); return
            f=t.frame
            if self.q.domain==PHYSICAL and (not self.safety.authority or f.session!=self.safety.authority['session_id']):
                self.gate.invalidate('UNAUTHORIZED_SESSION');self.event('REJECTED_SESSION');return
            self.latest=dict(rssi_dbm=t.rssi,snr_db=t.snr_quarters/4,rx_boot=t.rx_boot,
                tx_boot=f.boot,rx_firmware=t.firmware,tx_firmware=f.firmware,rx_config=t.config,
                timestamp=self.wall(),kind=Kind(f.kind).name)
            if self.rx_boot is not None and self.rx_boot!=t.rx_boot:
                self.safety.disarm('RECEIVER_REBOOT');self.link=False;self.phase='RECOVERING'
            if self.peer_boot is not None and self.peer_boot!=f.boot:
                self.safety.disarm('TRANSMITTER_REBOOT');self.link=False;self.phase='RECOVERING'
            identity_ok=(t.rx_node==self.q.rx_node and t.firmware==self.q.rx_firmware and
                f.node==self.q.tx_node and f.firmware==self.q.tx_firmware and f.peer_boot==t.rx_boot)
            if not identity_ok:
                self.gate.invalidate('UNQUALIFIED_IDENTITY');self.safety.disarm('UNQUALIFIED_IDENTITY');return
            self.rx_boot=t.rx_boot;self.peer_boot=f.boot
            if f.kind==Kind.STATUS and registers_match(t.config,t.registers):self.phase='RENDEZVOUS'
            if f.kind==Kind.ACK:self.phase='ACKNOWLEDGED'
            if f.kind==Kind.COMMIT:self.phase='SWITCHING'
            if f.kind==Kind.APPLIED and registers_match(t.config,t.registers):self.phase='APPLIED'
            if f.kind==Kind.LINK_OK and registers_match(t.config,t.registers) and f.config==t.config and f.transaction==self.transaction:
                self.applied=f.config;self.link=True;self.phase='LINK VERIFIED'
            result=self.gate.feed(t,self.ctx,str(f.session),self.wall(),self.requested)
            if result is not None:
                self.result=result
                if result['valid']:
                    evidence=result['evidence']
                    # WINDOW_START/DATA/SUMMARY prove applied PHY independently of recommendation.
                    self.learner.update(evidence);self.previous=evidence
                    self.applied=evidence['applied_config'];self.dwell+=1
                    self.ctx=context(evidence,self.scenario)
                    self.history.append(dict(domain=self.q.domain,pdr=result['verified_pdr'],config=self.applied,
                        time=self.wall(),cost=cost(self.applied,received_fraction=result['verified_pdr'],
                        control_airtime_ms=evidence['control_airtime_ms'])['value'] if result['verified_pdr'] else None,**self.latest))
                    self.event('LEARNING_UPDATE',experience_id=evidence['experience_id'],applied=self.applied)
                else:
                    self.invalid_windows+=1;self.safety.disarm('INVALID_MEASUREMENT');self.event('LEARNING_WITHHELD',reasons=result['reasons'])
                self.recommendation=self.recommend()

    def arm(self,mode,seconds=600,exploration=False):
        with self.lock:
            if not self.connected or self.transport is None:raise PermissionError('No explicitly authorized receiver connection')
            if self.rx_boot is None:raise PermissionError('Receiver telemetry identity not yet confirmed')
            if self.session is not None:raise PermissionError('RF session already started; no automatic restart')
            if exploration:self.safety.permits('explore')
            self.safety.arm(mode,seconds);self.exploration=exploration
            remaining=int(min(self.safety.armed_until,self.safety.authorized_until)-self.clock())-5
            if remaining<240:self.safety.disarm('INSUFFICIENT_SESSION_TIME');raise PermissionError('At least 240 seconds required for session/trial margins')
            self.session=self.safety.authority['session_id']
            duty=min(.08,self.q.max_duty_fraction);interval=max(10000,self.q.min_packet_interval_ms)
            if duty<.05 or interval>14000:self.safety.disarm('PROFILE_CANNOT_FIT');raise PermissionError('Current qualification bounds cannot fit this 180-second ten-packet profile')
            self.transport.send(f'ARM {self.session} {remaining} {int(duty*1000000)} {interval}')
            self.event('RF_SESSION_REQUESTED',mode=mode,seconds=remaining)

    def switch(self,supervised=False):
        with self.lock:
            if self.phase!='RENDEZVOUS' or self.peer_boot is None:raise PermissionError('Authenticated peer rendezvous required')
            self.recommendation=self.recommend();selected=self.recommendation['selected']
            if selected is None:raise PermissionError('No qualified fallback/candidate')
            transaction=self.transaction+1
            self.safety.proposal(selected,transaction,180000,supervised,
                self.recommendation['reason']=='OPERATOR_ALLOWED_BOUNDED_EXPLORATION')
            if selected!=self.applied:self.dwell=0
            self.transaction=transaction;self.requested=selected;self.result=None
            self.transport.send(f'SWITCH {selected} {transaction} 180000')
            self.phase='CONTROL PROPOSED';self.link=False;self.scheduled_at=None
            self.event('SWITCH_PROPOSED',config=selected,transaction=transaction)

    def poll(self):
        with self.lock:
            if not self.connected:return
            try:
                for raw in self.transport.read():self.ingest(raw)
                self.safety.view()
                if self.safety.mode==MODES[2] and self.phase=='RENDEZVOUS' and (self.transaction==0 or (self.scheduled_at is not None and self.clock()>=self.scheduled_at)):
                    self.switch()
            except Exception as error:
                self.gate.invalidate('CONNECTION_OR_CONTROL_STOP');self.safety.disarm(str(error));self.link=False
                self.transport.close();self.connected=False;self.phase='FAILED'
                self.event('STOPPED_NO_RETRY',reason=str(error))

    def stop(self):
        with self.lock:
            if self.connected and self.transport:
                try:self.transport.send('STOP')
                except Exception as error:self.event('LOCAL_STOP_NOT_SENT',reason=str(error))
                finally:self.transport.close();self.connected=False
            self.safety.disarm();self.link=False;self.phase='RECOVERING / REMOTE LEASE EXPIRY'
            self.gate.invalidate('OPERATOR_STOP')

    def snapshot(self):
        with self.lock:
            self.recommendation=self.recommend()
            return dict(version=VERSION,model=MODEL_VERSION,domain=self.q.domain,scenario=self.scenario,distance_m=self.distance,
                connected=self.connected,phase=self.phase,applied=self.applied,applied_provenance='Authenticated frame + RX register snapshot' if self.applied else 'UNKNOWN',
                link_verified=self.link,session=self.session,latest=self.latest,result=self.result,
                safety=self.safety.view(),recommendation=self.recommendation,updates=len(self.learner.records),
                valid_physical_experiences=len(self.learner.records) if self.q.domain==PHYSICAL else 0,
                invalid_windows=self.invalid_windows,history=self.history[-100:],events=self.events[-60:],
                verified_pdr=self.result.get('verified_pdr') if self.result else None,
                target=self.learner.p.target,cost_label='Theoretical airtime/delivery proxy; control overhead model; no measured joules',
                qualification_status='PHYSICAL RECEIPT LOADED' if self.q.domain==PHYSICAL and self.q.configurations else 'NOT PHYSICALLY QUALIFIED')

    def export(self):
        with self.lock:
            checkpoint=self.store.checkpoint(self.folder/'checkpoints')
            path=self.folder/f'export-{time.time_ns()}.json'
            with path.open('x',encoding='utf-8') as output:output.write(encoded(dict(state=self.snapshot(),checkpoint=checkpoint))+'\n')
            return str(path)

    def close(self):
        self.stop();self.raw.close();self.store.close()
