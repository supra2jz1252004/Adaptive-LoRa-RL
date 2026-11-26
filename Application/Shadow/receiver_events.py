"""Versioned RX-only extension of the Phase8A nullable observation contract."""
from copy import deepcopy
from .events import FIELDS
from .receiver_parser import ReceiverTelemetryParser
from .recorded_capture import RECORDED, RECORDED_LABEL
from Application.Environment.actions import action

LIVE = 'LIVE_RECEIVER'
MOCK_LABEL = 'MOCK SERIAL TEST — NOT PHYSICAL MEASUREMENT'
REAL_LABEL = 'LIVE RECEIVER OBSERVATION'


class ReceiverEventAdapter:
    """Host record IDs never stand in for firmware packet or boot IDs."""
    def convert(self, record, index, session, segment, elapsed, origin, timestamp=None):
        # Reparse retained bytes so a caller cannot inject made-up measurements.
        if record != ReceiverTelemetryParser().parse(record['raw'].encode('ascii')):
            raise ValueError('Telemetry record differs from its wire evidence')
        if type(index) is not int or index<1 or not isinstance(session,str) or not session.startswith('host:'):
            raise ValueError('Explicit host-session namespace and monotonic index required')
        if type(segment) is not int or segment<0 or origin not in {'MOCK_SERIAL','REAL_SERIAL',RECORDED}:
            raise ValueError('Invalid receiver provenance')
        import math
        if type(elapsed) not in (float,int) or not math.isfinite(elapsed) or elapsed<0:
            raise ValueError('Finite elapsed host/fixture clock required')
        if timestamp is not None and not isinstance(timestamp,str): raise ValueError('Nullable timestamp required')
        rx=record['kind'] in {'RX','DATA'};cfg=record['config_id']
        e=dict(event_schema='8B.1' if record['kind']=='DATA' or origin==RECORDED else '8B.0',
            source_mode=RECORDED if origin==RECORDED else LIVE,
            evidence_label=RECORDED_LABEL if origin==RECORDED else MOCK_LABEL if origin=='MOCK_SERIAL' else REAL_LABEL,
            event_index=index,record_id=f'{session}:record:{index}',source_session_id=session,
            source_run_id=f'{session}:receiver-segment:{segment}',segment_id=f'host-segment:{segment}',
            boot_id=record['boot_id'],timestamp=timestamp,logical_time_s=elapsed,packet_id=record['packet_id'],
            payload_bytes=record['payload_bytes'],observed_configuration=cfg,configuration=action(cfg) if cfg else None,
            is_attempt=False,received=True if rx else None,evidence_type='RECEIVER_OBSERVATION' if rx else 'RECEIVER_DIAGNOSTIC',
            denominator_status='UNKNOWN_TX_DENOMINATOR',rssi_dbm=record['rssi_dbm'],snr_db=record['snr_db'],
            quarantined=False,window_admissible=False,censored=True,quality=dict(missing_packet_id=record['packet_id'] is None,
            reason='Receiver observation is not a complete TX attempt ledger',missing_configuration=cfg is None),
            regime=None,source_record=deepcopy(record),closed_window=None)
        assert set(e)==FIELDS
        return e


def validate_receiver_event(event):
    if not isinstance(event,dict) or set(event)!=FIELDS: raise ValueError('Receiver event fields differ')
    origin={'MOCK SERIAL TEST — NOT PHYSICAL MEASUREMENT':'MOCK_SERIAL',
            'LIVE RECEIVER OBSERVATION':'REAL_SERIAL',RECORDED_LABEL:RECORDED}.get(event['evidence_label'])
    try: segment=int(event['segment_id'].removeprefix('host-segment:'))
    except (ValueError,AttributeError): raise ValueError('Invalid host segment') from None
    expected=ReceiverEventAdapter().convert(event['source_record'],event['event_index'],event['source_session_id'],
        segment,event['logical_time_s'],origin,event['timestamp'])
    if expected!=event: raise ValueError('Receiver event contradicts wire evidence/unknown denominator')
    return deepcopy(event)
