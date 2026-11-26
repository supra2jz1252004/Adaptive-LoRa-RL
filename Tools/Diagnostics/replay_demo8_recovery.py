"""Read-only decision replay from the real journal/packet database, not raw serial.

This session has empty raw captures. Recorded supervisor decisions attest the
STATUS/source gates; their exact STATUS frames/timestamps cannot be replayed.
Use the oldest permitted STATUS timestamp for those attested snapshots, and
label this reconstruction explicitly. All writes target an in-memory mock;
stop at the first hypothetical SET, with no ACK or post-switch observations.
"""
import argparse,copy,hashlib,json,sqlite3,tempfile
from pathlib import Path
from types import MappingProxyType
from unittest.mock import patch
from datetime import datetime,timezone,timedelta
from Application.Final.portable_live import Live,arguments
from Application.Final.portable import PortableEngine,decode_frame
from Application.Final.portable_serial import StartupRecovery
from Application.Final.profiles import DEMO8
from Application.Final.safety_supervisor import Scope

def replay(session):
    session=Path(session);dbpath=session.parents[1]/'learner.sqlite3'
    db=sqlite3.connect(dbpath.resolve().as_uri()+'?mode=ro',uri=True)
    db.execute('PRAGMA query_only=ON');db.execute('BEGIN')
    def checked(sql,args=()):
        rows=[]
        for body,sha in db.execute(sql,args):
            if hashlib.sha256(body.encode()).hexdigest()!=sha:raise ValueError('Historical digest mismatch')
            rows.append(json.loads(body))
        return rows
    try:
        events=checked("SELECT body,sha FROM audit WHERE json_extract(body,'$.session_id')=? ORDER BY sequence",(session.name,))
        packets=checked('SELECT body,sha FROM portable_packets WHERE session=? ORDER BY id',(session.name,))
        experiences=checked('SELECT body,sha FROM experiences ORDER BY rowid')
        features=checked('SELECT body,sha FROM hybrid_context ORDER BY rowid')
    finally:db.close()
    checkpoint=next(e for e in events if e['event']=='SWITCH_VERIFIED' and e['evidence']['target']==8)
    original=next(e for e in events if e['event']=='APPLIED_REQUEST' and e['timestamp']>checkpoint['timestamp'])
    start=next(e for e in events if e['event']=='STARTUP_STATUS_VERIFIED')['timestamp']
    source_by_time={p['timestamp']:p for p in packets}
    existing={e['experience_id']:e for e in experiences}
    historical_decisions={e['timestamp']:e['decision'] for e in events if e['event']=='SAFETY_DECISION'}
    passed=set()
    ledger=session.parents[2]/'commissioning/ledger.jsonl'
    for line in ledger.read_text(encoding='utf-8').splitlines():
        r=json.loads(line);body=r['body']
        if hashlib.sha256(json.dumps(body,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()!=r['sha256']:raise ValueError('Ledger digest mismatch')
        if body['timestamp']<start and body.get('result')=='PASS' and body.get('firmware_profile')==DEMO8:passed.add(body['config'])
    now=checkpoint['timestamp'];commands=[]
    class Port:
        def write(self,data):
            commands.append(data.decode().strip())
            if not data.startswith(b'SET,'):raise AssertionError('Only one hypothetical SET expected')
            app.stop_event.set();return len(data)
    with tempfile.TemporaryDirectory(prefix='DEMO8-RECOVERY-JOURNAL-REPLAY-SYNTHETIC-') as folder:
        args=arguments(['--sample','--firmware-profile',DEMO8,'--rx','NO_HARDWARE_JOURNAL_REPLAY','--scenario','corridor','--seconds','3300','--max-switches','4','--output',folder])
        args.auto=args.explore=True
        app=Live(args,serial_factory=lambda **kw:(_ for _ in ()).throw(AssertionError('No transport open')))
        app.engine=PortableEngine(Path(folder),'corridor',sample=True,profile=DEMO8);engine=app.engine
        for e in experiences:
            if e['timestamp']>=checkpoint['timestamp']:continue
            item=dict(e,domain=engine.domain);engine.learner.update(item)
            if e['session_id']==session.name:engine.windows.append(item)
        ids={e['experience_id'] for e in engine.learner.records}
        for f in features:
            if f['experience_id'] in ids:engine.learner.feature_records[f['experience_id']]=f['features']
        engine.learner.phy_transfer=True
        engine.safety_history=tuple(MappingProxyType(dict(e)) for e in engine.learner.records)
        initial_updates=len(engine.learner.records)
        engine.initial_updates=initial_updates
        engine.switch=copy.deepcopy(checkpoint['evidence']);engine.switches=3;engine.verified_config=8
        app.scope=Scope(domain='SYNTHETIC',operator_allowed=args.allowed,functionally_tested=tuple(sorted(passed)),firmware_profile=DEMO8)
        app.base_functional=app.scope.functionally_tested
        app.controls=app.armed_sent=True;app.serial=Port();app.phase='CONNECTED';app.started=start;app.startup_verified_at=start
        app.startup=StartupRecovery(DEMO8,start);app.startup.verified=True
        seen=set();state=None
        try:
            with (patch('serial.Serial',side_effect=AssertionError('No COM access')),
                  patch('Application.Final.portable_live.time.time',lambda:now),
                  patch('Application.Final.portable_live.time.monotonic',lambda:now)):
                for event in events:
                    if not checkpoint['timestamp']<event['timestamp']<=original['timestamp']:continue
                    now=event['timestamp']
                    if event['event']=='LEARNING_UPDATE':
                        e=dict(existing[event['experience_id']],domain=engine.domain)
                        engine.learner.update(e);engine.windows.append(e);engine.previous=e;engine.dwell+=1
                        engine.safety_history+=(MappingProxyType(dict(e)),)
                        for f in features:
                            if f['experience_id']==e['experience_id']:engine.learner.feature_records[e['experience_id']]=f['features']
                        continue
                    if event['event']!='RL_PROPOSAL':continue
                    stamp=event['proposal']['features']['timestamp']
                    if stamp is None or stamp in seen or stamp!=now:continue
                    seen.add(stamp);p=source_by_time[stamp]
                    f=decode_frame(bytes.fromhex(p['raw_payload_hex']),DEMO8)
                    if not p['phy_ok'] or not p['stable'] or f['config']!=8:raise ValueError('Unverified replay source')
                    if (f['count'],f['seq'],f['boot'],f['epoch'])!=(p['attempt_counter'],p['packet_seq'],p['tx_boot'],p['epoch']):raise ValueError('Payload/observation mismatch')
                    # STATUS is not fabricated as a serial frame. Reconstruct
                    # only the gate state attested by the contemporaneous journal.
                    old=historical_decisions[stamp]
                    if any(r in old['reasons'] for r in ('STALE_RX_STATUS','SOURCE_CONFIG_NOT_CONFIRMED','BOOT_ID_MISMATCH','RADIO_NOT_CONNECTED_AND_ARMED')):
                        raise ValueError('Historical source/status gates not satisfied')
                    engine.latest=dict(timestamp=stamp,frame=f,rx_boot=p['rx_boot'],rx_config=p['config'],phy_ok=p['phy_ok'])
                    engine.status=dict(profile=DEMO8,armed=True,config=p['config'],rx_boot=p['rx_boot'])
                    engine.status_time=now-12 # oldest gate-compatible timestamp; not a captured STATUS
                    engine.last_unique=(f['boot'],f['epoch'],f['config'],f['count']);engine.last_utc=stamp
                    engine.signal_history.append(dict(timestamp=stamp,config=f['config'],boot=f['boot'],epoch=f['epoch'],counter=f['count'],
                        rssi_dbm=p['rssi_dbm'],snr_db=p['snr_db'],gps_valid=f['gps_valid'],latitude=f['latitude'],longitude=f['longitude']))
                    engine.continuity_ok=len(engine.signal_history)>1
                    app.tick()
                    if commands:break
                state=app.snapshot()
                request=next((e for e in engine.events if e['event']=='APPLIED_REQUEST'),None)
                report=dict(source_session=session.name,evidence='OFFLINE_JOURNAL_AND_MEASUREMENT_RECONSTRUCTION',
                    raw_serial_available=False,status_context='Historical supervisor gate attestation; oldest permitted timestamp substituted, not captured STATUS/CRC replay',
                    physical_operations=0,physical_switch_verified=False,invented_response_packets=0,
                    prior_physical_switches_restored=3,functional_ids_available=sorted(passed),
                    original_request_utc=original['timestamp'],hypothetical_request=request,
                    hypothetical_request_ist=datetime.fromtimestamp(request['timestamp'],timezone(timedelta(hours=5,minutes=30))).isoformat() if request else None,
                    seconds_earlier=original['timestamp']-request['timestamp'] if request else None,
                    mock_commands=commands,new_verification_events=sum(e['event']=='SWITCH_VERIFIED' for e in engine.events),
                    prior_updates_loaded=initial_updates,reconstructed_updates_before_request=len(engine.learner.records)-initial_updates,
                    new_update_actions=sorted({r['applied_config'] for r in engine.learner.records[initial_updates:]}),
                    error=app.error,source_observations_sha256=hashlib.sha256((session/'observations.csv').read_bytes()).hexdigest())
        finally:engine.close()
    return report,state

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--session',type=Path,required=True);parser.add_argument('--report',type=Path)
    args=parser.parse_args();report,_=replay(args.session);text=json.dumps(report,indent=2)
    if args.report:
        with args.report.open('x',encoding='utf-8') as out:out.write(text+'\n')
    print(text)
