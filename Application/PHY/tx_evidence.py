"""Offline contract checker only. Does not promote records into Phase 2 attempts.

Durable software TX-done evidence is not proof of receiver delivery. Even valid
records require reviewed firmware/durability/RX-coverage validation for admission.
"""
from dataclasses import dataclass,asdict
import re
from Application.Configuration_Control.catalog import by_id

@dataclass(frozen=True)
class TxAttempt:
    schema_version:str
    evidence_domain:str
    device_id:str
    boot_id:str
    attempt_id:int
    config_id:int
    config_revision:int
    payload_sha256:str
    payload_bytes:int
    tx_command_us:int
    tx_done_us:int|None
    send_status:str
    persistence:str
    record_sequence:int
    gap_before:bool

    def __post_init__(self):
        if self.schema_version!='tx-attempt-0.1':raise ValueError('Unsupported TX evidence schema')
        if self.evidence_domain not in {'SIMULATED','LIVE_EXPLORATORY'}:raise ValueError('Evidence domain required')
        if not re.fullmatch(r'[0-9a-f]{12}',self.device_id) or not re.fullmatch(r'[0-9a-f]{32}',self.boot_id):raise ValueError('Device/boot identity required')
        if not re.fullmatch(r'[0-9a-f]{64}',self.payload_sha256):raise ValueError('Payload hash required')
        for k in ('attempt_id','config_revision','record_sequence'):
            v=getattr(self,k)
            if type(v) is not int or not 1<=v<2**64:raise ValueError('Invalid '+k)
        by_id(self.config_id)
        if type(self.payload_bytes) is not int or not 1<=self.payload_bytes<=255:raise ValueError('Payload length invalid')
        if type(self.tx_command_us) is not int or not 0<=self.tx_command_us<2**63:raise ValueError('Invalid boot-monotonic clock')
        if self.tx_done_us is not None and (type(self.tx_done_us) is not int or not self.tx_command_us<=self.tx_done_us<2**63):raise ValueError('TX end precedes start')
        if self.send_status not in {'INTENT_ONLY','TX_COMMAND_ISSUED','RADIO_TX_DONE','TIMEOUT','ABORTED'}:raise ValueError('Unknown send status')
        if (self.send_status=='RADIO_TX_DONE') != (self.tx_done_us is not None):raise ValueError('TX_DONE requires a completion timestamp only')
        if self.persistence not in {'RAM_ONLY','BATCH_COMMITTED','UNKNOWN'} or type(self.gap_before) is not bool:raise ValueError('Persistence/gap evidence required')

    @property
    def key(self):return self.device_id,self.boot_id,self.attempt_id

def inspect_records(records,rx_keys=()):
    """Return review candidates/unknowns; never invent a missing TX or RX event."""
    seen=set();last={};received=set(rx_keys);result=[]
    for r in records:
        if not isinstance(r,TxAttempt):raise TypeError('Validated TxAttempt required')
        if r.key in seen:raise ValueError('Duplicate TX key; resolve source conflict before admission')
        seen.add(r.key);scope=(r.device_id,r.boot_id);prior=last.get(scope)
        if prior and prior.evidence_domain!=r.evidence_domain:raise ValueError('Mixed evidence domains in one boot')
        gap=r.gap_before or prior is not None and (r.attempt_id!=prior.attempt_id+1 or r.record_sequence!=prior.record_sequence+1)
        if prior and (r.attempt_id<=prior.attempt_id or r.record_sequence<=prior.record_sequence or r.tx_command_us<prior.tx_command_us):raise ValueError('Nonmonotonic record in same boot')
        if prior and r.config_revision<prior.config_revision:raise ValueError('Configuration revision moved backwards')
        if prior and r.config_id!=prior.config_id and r.config_revision==prior.config_revision:raise ValueError('Tuple changed without revision')
        durable_done=r.persistence=='BATCH_COMMITTED' and r.send_status=='RADIO_TX_DONE'
        result.append(dict(key=list(r.key),source_record_sequence=r.record_sequence,evidence_domain=r.evidence_domain,
                           tx_software_completion_recorded=r.send_status=='RADIO_TX_DONE',durable_completion_candidate=durable_done,
                           gap_before=gap,receiver_key_match=r.key in received,
                           phase2_admission=False,classification='UNKNOWN_CENSORED',
                           reason='Contract validation only; payload/config match, RX coverage, source hashes and physical durability validation are required before a future adapter can admit evidence.'))
        last[scope]=r
    return result
