"""New firmware evidence gate; legacy captures continue through the unchanged parser."""
from dataclasses import dataclass,asdict
import hashlib,re,zlib
from . import SYNTHETIC,PHYSICAL
from .protocol import Frame,Kind,MASK10
from .store import digest

@dataclass(frozen=True)
class Telemetry:
    sequence:int
    rx_node:int
    rx_boot:int
    uptime_ms:int
    config:int
    flags:int
    rssi:int
    snr_quarters:int
    firmware:int
    registers:bytes
    frame:Frame
    raw_sha256:str

def parse_line(raw,key):
    if not isinstance(raw,bytes) or len(raw)>1024:raise ValueError('Bounded byte telemetry required')
    line=raw.rstrip(b'\r\n');parts=line.split(b',')
    if len(parts)!=13 or parts[0]!=b'F1':raise ValueError('Unsupported final telemetry; retain raw line separately')
    body,checksum=line.rsplit(b',',1)
    if not re.fullmatch(b'[0-9a-fA-F]{8}',checksum) or int(checksum,16)!=zlib.crc32(body):raise ValueError('Telemetry CRC mismatch')
    try:
        decimal=[int(parts[i]) for i in (1,4,5,6,7,8)];seq,uptime,config,flags,rssi,snr=decimal
        node,boot,firmware=[int(parts[i],16) for i in (2,3,9)];regs=bytes.fromhex(parts[10].decode());wire=bytes.fromhex(parts[11].decode())
    except (ValueError,UnicodeError):raise ValueError('Invalid telemetry encoding')
    if not 1<=seq<2**32 or not 0<=uptime<2**32 or not 0<node<2**64 or not 0<boot<2**64 or not 0<=firmware<2**32:raise ValueError('Invalid telemetry identity/counter')
    if config not in (1,25) or not 0<=flags<=15 or not -164<=rssi<=91 or not -128<=snr<=127 or len(regs)!=9:raise ValueError('Invalid signal/register data')
    return Telemetry(seq,node,boot,uptime,config,flags,rssi,snr,firmware,regs,Frame.decode(wire,key),hashlib.sha256(raw).hexdigest())

def encode_line(t,key):
    values=['F1',str(t.sequence),format(t.rx_node,'x'),format(t.rx_boot,'x'),str(t.uptime_ms),str(t.config),str(t.flags),str(t.rssi),str(t.snr_quarters),format(t.firmware,'x'),t.registers.hex(),t.frame.encode(key).hex()]
    raw=','.join(values).encode();return raw+f',{zlib.crc32(raw):08x}\n'.encode()

def registers_match(config,regs):
    # register order: OpMode, ModemConfig1/2/3, PaConfig, PaDac, FRF_MSB/MID.
    if len(regs)!=9:return False
    sf=7 if config==1 else 9
    return regs[0]&0x87==0x85 and regs[1]==0x72 and regs[2]&0xf4==(sf<<4)|4 and regs[3]&8==0 and regs[4]==0x88 and regs[5]&7==4 and regs[6:]==bytes.fromhex('6c7ae1')

class MeasurementGate:
    """A complete drained RAM window is usable; unfinished/reset windows stay unknown."""
    def __init__(self,qualification,domain=PHYSICAL):
        if domain not in (PHYSICAL,SYNTHETIC) or qualification.domain!=domain:raise ValueError('Evidence domain/qualification mismatch')
        self.q=qualification;self.domain=domain;self.last=None;self.window=None;self.rejected=[];self.completed=set();self.burst=0;self.approved={}
    def invalidate(self,reason):
        if self.window:self.window['reasons'].append(reason)
        self.rejected.append(reason);self.burst=0
    def feed(self,t,ctx,session_id,now,recommended=None):
        f=t.frame
        if self.last:
            if (t.rx_node,t.rx_boot)!=(self.last.rx_node,self.last.rx_boot):self.invalidate('RECEIVER_RESTART');self.window=None
            elif t.sequence!=self.last.sequence+1 or t.uptime_ms<self.last.uptime_ms:self.invalidate('SERIAL_SEQUENCE_GAP_OR_CLOCK_ROLLOVER')
        self.last=t
        reasons=[]
        if t.rx_node!=self.q.rx_node or t.firmware!=self.q.rx_firmware or f.node!=self.q.tx_node or f.firmware!=self.q.tx_firmware:reasons.append('UNQUALIFIED_NODE_FIRMWARE')
        if f.peer_boot!=t.rx_boot:reasons.append('RX_BOOT_NOT_BOUND_IN_TX_EVIDENCE')
        if t.config not in self.q.configurations or f.config!=t.config or not registers_match(t.config,t.registers) or t.flags&7!=7:reasons.append('RX_PHY_OR_COVERAGE_INVALID')
        if self.domain==PHYSICAL and now>=self.q.expires_utc:reasons.append('QUALIFICATION_EXPIRED')
        if f.kind==Kind.WINDOW_START:
            if self.window and self.window['key']==(f.session,f.node,f.boot,f.transaction,f.attempt):
                self.window['reasons'].extend(reasons);return None
            # Every trial has an unmeasured control/recovery gap; never bridge it.
            self.burst=0
            # Flags 1 and 2 certify local RX-ready after WINDOW_READY TxDone and no overrun.
            if self.window:self.invalidate('UNSEALED_WINDOW_REPLACED')
            self.window=dict(key=(f.session,f.node,f.boot,f.transaction,f.attempt),first=f.attempt,
                config=f.config,rx_boot=t.rx_boot,count=f.count,reasons=reasons,seen={},hashes=[t.raw_sha256],context=ctx,
                session_id=session_id,recommended_config=recommended,start_uptime=t.uptime_ms,sequence=t.sequence)
            if f.count!=10:self.invalidate('WINDOW_SIZE_UNSUPPORTED')
            return None
        w=self.window
        if not w:return None
        w['hashes'].append(t.raw_sha256);w['reasons'].extend(reasons)
        if (f.session,f.node,f.boot,f.transaction)!=w['key'][:4] or t.rx_boot!=w['rx_boot'] or f.config!=w['config']:
            self.invalidate('BOOT_SESSION_TRANSACTION_CONFIG_CHANGED')
            if f.kind!=Kind.SUMMARY:return None
        if f.kind==Kind.DATA:
            index=f.attempt-w['first']
            if not 0<=index<10:self.invalidate('UNMATCHED_DATA_ATTEMPT')
            elif index in w['seen'] and w['seen'][index]!=f:self.invalidate('CONFLICTING_DUPLICATE_PAYLOAD')
            else:w['seen'][index]=f
        if f.kind!=Kind.SUMMARY:return None
        identity=digest(w['key'])
        if identity in self.completed:self.window=None;return None
        if f.attempt!=w['first'] or f.count!=10 or f.started!=MASK10 or f.completed!=MASK10 or f.flags&1!=1:self.invalidate('INCOMPLETE_TX_START_COMPLETION_SUMMARY')
        # This minimal qualified profile deliberately withholds failed/uncertain radio-start windows.
        # Failures stay in raw evidence; they are not discarded from a published denominator.
        self.window=None
        if w['reasons']:
            self.rejected.extend(w['reasons']);return dict(valid=False,verified_pdr=None,reasons=sorted(set(w['reasons'])),source_sha256=digest(w['hashes']))
        for i in range(10):self.burst=0 if i in w['seen'] else self.burst+1
        receipt=dict(qualification=self.q.evidence_sha256,key=w['key'],rx_boot=w['rx_boot'],config=w['config'],
            start_sequence=w['sequence'],end_sequence=t.sequence,start_uptime=w['start_uptime'],end_uptime=t.uptime_ms,
            assumption='Separately qualified guarded measurement interval; no RX control transmissions during data; complete drained TX RAM summary',raw_hashes=w['hashes'])
        evidence=dict(experience_id=identity,domain=self.domain,session_id=w['session_id'],context=w['context'],applied_config=w['config'],
            recommended_config=w['recommended_config'],attempts=10,received=len(w['seen']),trailing_loss_burst=self.burst,timestamp=now,
            complete=True,censored=False,qualified=True,source_sha256=digest(w['hashes']),coverage_receipt=receipt,
            control_airtime_ms=control_overhead(w['config']),listening_ms=t.uptime_ms-w['start_uptime'])
        self.completed.add(identity);self.approved[identity]=digest(evidence)
        return dict(valid=True,verified_pdr=len(w['seen'])/10,evidence=evidence,
            label='SYNTHETIC' if self.domain==SYNTHETIC else 'QUALIFIED_LOCAL_START_DELIVERY_FRACTION')
    def authentic(self,e):return self.approved.get(e.get('experience_id'))==digest(e)

def control_overhead(config):
    # Successful fixed protocol: four rendezvous handshakes + seven trial controls,
    # plus SESSION_START/STATUS amortized conservatively once per window.
    # Theoretical charge, not measured RF energy. Failed trials remain separate audit costs.
    from .learning import cost
    return (6*cost(25)['packet_airtime_ms']+7*cost(config)['packet_airtime_ms'])/10
