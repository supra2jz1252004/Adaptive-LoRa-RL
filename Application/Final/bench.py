"""Explicitly authorized, bounded pre-qualification trial. Never trains a learner.

This is a hardware command when invoked with an approved receipt, not a demo.
Without --execute it only validates and prints the exact proposed procedure.
"""
from pathlib import Path
import argparse,hashlib,json,math,re,time
from .evidence import parse_line
from .protocol import Kind
from .store import encoded
from .transport import ReceiverSerial

ROOT=Path(__file__).resolve().parents[2]

class BenchAuthority:
    def __init__(self,receipt,manifest,clock=time.monotonic,wall=time.time):
        self.clock=clock;self.wall=wall;self.authority=receipt
        required={'schema','approval_id','board','port','session_id','expires_utc','max_seconds','tx_rf_authorized','rx_rf_authorized','antenna_power_regulatory_confirmed','manifest_sha256','configurations','operator_reviewed'}
        if set(receipt)!=required or receipt['schema']!='final-bench-1' or receipt['board']!='RX' or receipt['operator_reviewed'] is not True:raise PermissionError('Specific reviewed bench approval required')
        if not re.fullmatch(r'COM[1-9][0-9]{0,2}',receipt['port']) or not re.fullmatch(r'[A-Za-z0-9_-]{8,80}',receipt['approval_id']):raise PermissionError('Exact RX port/approval identity required')
        if not all(receipt[k] is True for k in ('tx_rf_authorized','rx_rf_authorized','antenna_power_regulatory_confirmed')):raise PermissionError('Both-node RF and regulatory checks required')
        if receipt['manifest_sha256']!=hashlib.sha256(Path(manifest).read_bytes()).hexdigest():raise PermissionError('Build manifest changed')
        if receipt['configurations']!=[25,1] or type(receipt['session_id']) is not int or not 0<receipt['session_id']<2**64:raise PermissionError('Exact two-trial session required')
        if not math.isfinite(receipt['expires_utc']) or receipt['expires_utc']<=wall()+600 or receipt['max_seconds']!=600:raise PermissionError('Fresh bounded 600-second bench receipt required')
        self.authorized_until=clock()+600;self.consumed=False
    def consume(self,folder):
        folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
        with (folder/(self.authority['approval_id']+'.json')).open('x') as f:json.dump(self.authority,f)
        self.consumed=True;self.authorized_until=self.clock()+600
    def permits(self,action):
        if not self.consumed or action not in {'open','read','write','rf'} or self.clock()>=self.authorized_until or self.wall()>=self.authority['expires_utc']:raise PermissionError('Bench authority absent/expired')


def execute(authority,folder,key,tags,factory=None):
    """One RX serial open, one RF ARM, two ordered trials at most, no retries."""
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=False)
    authority.consume(ROOT/'Runtime/Final/consumed_approvals')
    transport=ReceiverSerial(authority,factory);start=time.monotonic();commands=[];observed=[]
    phase='IDENTIFY';boot=None;tx_boot=None;trial=0;pending_at=None;last_telemetry=None
    verified_link=False;complete_summary=False;last_sequence=None
    error=None
    raw=(folder/'raw.jsonl').open('x',encoding='utf-8')
    def send(command):
        transport.send(command);commands.append(dict(elapsed=time.monotonic()-start,command=command))
    try:
        transport.open()
        send('READ')
        while time.monotonic()-start<595:
            for line in transport.read():
                raw.write(encoded(dict(host_utc=time.time(),elapsed=time.monotonic()-start,raw_hex=line.hex()))+'\n');raw.flush()
                if line.startswith(b'E1,'):raise RuntimeError('Firmware error: '+line.decode(errors='replace').strip())
                if line.startswith(b'B1,'):
                    parts=line.strip().split(b',')
                    if len(parts)!=8 or parts[1]!=b'RX' or int(parts[2],16)!=2 or int(parts[4],16)!=tags['RX']:raise RuntimeError('Receiver identity mismatch')
                    if phase!='IDENTIFY':
                        if int(parts[3],16)==boot:continue  # startup banner plus explicit READ response
                        raise RuntimeError('Receiver restarted; no re-arm')
                    boot=int(parts[3],16)
                    if boot<=0:raise RuntimeError('Invalid RX boot')
                    seconds=min(560,int(authority.authorized_until-time.monotonic())-20)
                    send(f"ARM {authority.authority['session_id']} {seconds} 80000 10000");phase='WAIT_PEER'
                elif line.startswith(b'F1,'):
                    t=parse_line(line,key);f=t.frame
                    if t.rx_boot!=boot or t.firmware!=tags['RX'] or f.firmware!=tags['TX'] or f.node!=1 or f.peer_boot!=boot or f.session!=authority.authority['session_id']:raise RuntimeError('Telemetry identity mismatch')
                    if tx_boot is not None and f.boot!=tx_boot:raise RuntimeError('TX reboot; no automatic restart')
                    if last_sequence is not None and t.sequence!=last_sequence+1:raise RuntimeError('Serial telemetry sequence gap')
                    last_sequence=t.sequence
                    tx_boot=f.boot;last_telemetry=time.monotonic()
                    observed.append(dict(kind=Kind(f.kind).name,config=t.config,rx_registers=t.registers.hex(),flags=t.flags,attempt=f.attempt,transaction=f.transaction))
                    if phase=='WAIT_PEER' and f.kind==Kind.STATUS:
                        send('SWITCH 25 1 180000');trial=1;phase='TRIAL'
                    if f.kind==Kind.LINK_OK and f.transaction==trial:verified_link=True
                    if f.kind==Kind.SUMMARY and f.transaction==trial and f.started==f.completed==1023 and f.flags&1 and t.flags&7==7:complete_summary=True
                elif line.startswith(b'S1,'):
                    parts=line.strip().split(b',')
                    if len(parts)==5 and int(parts[2])==0 and phase=='TRIAL':
                        if not verified_link or not complete_summary:raise RuntimeError('Trial ended without valid link/summary evidence; no next switch')
                        if trial==1:pending_at=time.monotonic()+10;phase='RENDEZVOUS_GUARD'
                        elif trial==2:phase='DONE'
            if phase=='RENDEZVOUS_GUARD' and time.monotonic()>=pending_at:
                send('SWITCH 1 2 180000');trial=2;phase='TRIAL';verified_link=complete_summary=False
            if phase=='DONE':break
            if phase in ('IDENTIFY','WAIT_PEER') and time.monotonic()-start>30:raise TimeoutError('No matching boot/peer status; no retry')
        if phase!='DONE':raise TimeoutError('Bench bounded deadline reached')
    except Exception as exc:error=str(exc)
    finally:
        try:
            if transport.serial is not None:send('STOP')
        except Exception as exc:error=error or str(exc)
        transport.close();raw.close()
        report=dict(status='CAPTURED_FOR_REVIEW' if error is None else 'STOPPED',error=error,phase=phase,
            duration_seconds=time.monotonic()-start,serial_opens=transport.opens,serial_closes=transport.closes,commands=commands,observations=observed,
            physical_qualification=False,learner_updates=0,verified_pdr=None,
            note='Experimental RF procedure only. Independent coverage/recovery/regulatory review required before qualification.')
        (folder/'report.json').write_text(json.dumps(report,indent=2))
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--approval',required=True);p.add_argument('--execute',action='store_true');args=p.parse_args()
    manifest=ROOT/'Firmware/Final_Demo_1_0_1/manifest.json';receipt=json.loads(Path(args.approval).read_text())
    authority=BenchAuthority(receipt,manifest)
    plan=dict(port=receipt['port'],baud=115200,format='8N1',serial_opens=1,retries=0,max_seconds=600,
        commands=['READ',f"ARM {receipt['session_id']} <at-most-560-seconds-within-approval> 80000 10000",'SWITCH 25 1 180000','SWITCH 1 2 180000','STOP'],
        rf_on_both_nodes=True,flash=False,automatic_learning=False)
    print(json.dumps(plan,indent=2))
    if args.execute:
        key=bytes.fromhex((ROOT/'Configuration/Final_Private/pair-key.hex').read_text().strip())
        report=execute(authority,ROOT/'Results/Final/Hardware'/receipt['approval_id'],key,json.loads(manifest.read_text())['tags'])
        print(json.dumps(report,indent=2))
        if report['error']:raise SystemExit(1)
if __name__=='__main__':main()
