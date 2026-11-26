"""Read recorded P2 bytes into the production worker, stopping at hypothetical SET.

No real transport, invented replies, or post-switch counterfactual learning.
All replay state lives in a temporary SYNTHETIC store. Source files are read-only.
"""
import argparse,hashlib,json,tempfile,sqlite3
from pathlib import Path
from unittest.mock import patch
from datetime import datetime,timezone,timedelta
from types import MappingProxyType
from Application.Final.portable_live import Live,arguments
from Application.Final.portable import PortableEngine,parse
from Application.Final.profiles import DEMO8
from Application.Final.safety_supervisor import Scope

def replay(session):
    session=Path(session);source=session/'raw.jsonl'
    content=source.read_bytes();raw=[json.loads(x) for x in content.splitlines()]
    for row in raw:
        if hashlib.sha256(bytes.fromhex(row['raw_hex'])).hexdigest()!=row['sha256']:raise ValueError('Raw digest mismatch')
    result=json.loads((session/'result.json').read_text(encoding='utf-8'))
    original=result['switch']['requested_utc']
    # Only PASS evidence that existed before this session can qualify replay IDs.
    ledger=session.parents[2]/'commissioning/ledger.jsonl'
    passed=set()
    for line in ledger.read_text(encoding='utf-8').splitlines():
        record=json.loads(line);body=record['body']
        canonical=json.dumps(body,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
        if hashlib.sha256(canonical).hexdigest()!=record['sha256']:raise ValueError('Commissioning digest mismatch')
        if body['timestamp']<raw[0]['timestamp'] and body.get('result')=='PASS' and body.get('firmware_profile')==DEMO8:
            passed.add(body['config'])
    class Clock:
        elapsed=0.
        def time(self):return raw[0]['timestamp']+self.elapsed
        def monotonic(self):return 100+self.elapsed
    clock=Clock()
    class RecordedPort:
        def __init__(self):self.buffer=bytearray();self.index=0;self.commands=[];self.opens=self.closes=0
        def factory(self,**kwargs):return self
        def open(self):
            assert self.port=='RECORDED_BYTES_ONLY' and not self.dtr and not self.rts
            self.opens+=1
        def close(self):self.closes+=1
        @property
        def in_waiting(self):
            if not self.buffer:
                if self.index==len(raw):app.stop_event.set();return 0
                row=raw[self.index];self.index+=1
                clock.elapsed=row['timestamp']-raw[0]['timestamp']
                self.buffer.extend(bytes.fromhex(row['raw_hex']))
            return len(self.buffer)
        def read(self,n):
            data=bytes(self.buffer[:n]);del self.buffer[:n];return data
        def write(self,data):
            self.commands.append(data.decode().strip())
            if data.startswith(b'SET,'):app.stop_event.set() # never supply a hypothetical ACK or DATA
            return len(data)
    port=RecordedPort()
    with tempfile.TemporaryDirectory(prefix='DEMO8-REAL-WIRE-REPLAY-SYNTHETIC-') as folder:
        args=arguments(['--sample','--firmware-profile',DEMO8,'--rx','RECORDED_BYTES_ONLY','--seconds','3300','--max-switches','4','--output',folder])
        args.auto=args.explore=args.adaptive=True
        app=Live(args,serial_factory=port.factory);app.controls=True
        app.engine=PortableEngine(Path(folder),'UNLABELLED',sample=True,profile=DEMO8)
        # Restore only pre-session evidence into an isolated synthetic model.
        # Later outcomes must not leak into this historical decision.
        db=sqlite3.connect((session.parents[1]/'learner.sqlite3').resolve().as_uri()+'?mode=ro',uri=True)
        try:
            for body,sha in db.execute('SELECT body,sha FROM experiences ORDER BY rowid'):
                e=json.loads(body)
                if e['timestamp']>=raw[0]['timestamp']:continue
                if hashlib.sha256(body.encode()).hexdigest()!=sha:raise ValueError('Experience digest mismatch')
                e['domain']=app.engine.domain # copies only; never edit historical records
                app.engine.learner.update(e)
            prior_ids={e['experience_id'] for e in app.engine.learner.records}
            for body,sha in db.execute('SELECT body,sha FROM hybrid_context'):
                f=json.loads(body)
                if f['experience_id'] not in prior_ids:continue
                if hashlib.sha256(body.encode()).hexdigest()!=sha:raise ValueError('Feature digest mismatch')
                app.engine.learner.feature_records[f['experience_id']]=f['features']
        finally:db.close()
        app.engine.learner.phy_transfer=True
        app.engine.safety_history=tuple(MappingProxyType(dict(e)) for e in app.engine.learner.records)
        prior_updates=len(app.engine.learner.records)
        app.scope=Scope(version='REPLAY_FUNCTIONAL_ONLY',domain='SYNTHETIC',operator_allowed=args.allowed,
                        functionally_tested=tuple(sorted(passed)),firmware_profile=DEMO8)
        app.base_functional=app.scope.functionally_tested
        app.started=clock.monotonic()
        with (patch('serial.Serial',side_effect=AssertionError('No COM access')),
              patch('Application.Final.portable_live.time.time',clock.time),
              patch('Application.Final.portable_live.time.monotonic',clock.monotonic),
              patch.object(app.stop_event,'wait',return_value=False)):
            app.run();state=app.snapshot()
        requests=[e for e in app.engine.events if e['event']=='APPLIED_REQUEST']
        request=requests[0] if requests else None
        future=[]
        if request:
            for row in raw[port.index:]:
                t=parse(bytes.fromhex(row['raw_hex']),DEMO8)
                if t and t['type']=='DATA':future.append(row['timestamp'])
        report=dict(source_session=session.name,source_raw_sha256=hashlib.sha256(content).hexdigest(),
                    evidence='OFFLINE_REPLAY_OF_REAL_SOURCE_BYTES; decisions are hypothetical',
                    physical_operations=0,physical_switch_verified=False,invented_response_packets=0,
                    functional_ids_available=sorted(passed),original_request_utc=original,
                    hypothetical_request=request,seconds_earlier=original-request['timestamp'] if request else None,
                    hypothetical_request_ist=datetime.fromtimestamp(request['timestamp'],timezone(timedelta(hours=5,minutes=30))).isoformat() if request else None,
                    later_recorded_data_packets=len(future),next_recorded_data_after_seconds=future[0]-request['timestamp'] if future else None,
                    prior_updates_loaded_as_of_session_start=prior_updates,
                    replay_updates_before_hypothetical_switch=len(app.engine.learner.records)-prior_updates,
                    replay_actions_trained=sorted({r['applied_config'] for r in app.engine.learner.records[prior_updates:]}),
                    verification_events=sum(e['event']=='SWITCH_VERIFIED' for e in app.engine.events),
                    mock_commands=port.commands,error=app.error)
        assert source.read_bytes()==content
        return report,state

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--session',type=Path,required=True);parser.add_argument('--report',type=Path)
    opts=parser.parse_args();report,_=replay(opts.session)
    text=json.dumps(report,indent=2)
    if opts.report:
        with opts.report.open('x',encoding='utf-8') as f:f.write(text+'\n')
    print(text)
