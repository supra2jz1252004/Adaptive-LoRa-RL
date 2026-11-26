"""Deterministic SYNTHETIC demonstration and isolated recorded-hardware replay."""
from dataclasses import asdict,replace
from pathlib import Path
import hashlib,json,time,uuid
from .portable import PortableEngine
from .portable_live import Live,sample_line,serve,arguments
from .learning import context
from .safety_supervisor import Scope,Evidence,evaluate
from .hybrid_policy import cold_start
from .store import encoded

def synthetic_evidence(engine):
    f=engine.features();t=engine.latest;frame=t['frame'];now=engine.last_utc
    rows=[];ctx=context(engine.previous,engine.scenario)
    for i in range(1,73):
        r=[x for x in engine.learner.records if x['context']==ctx and x['applied_config']==i and 0<=now-x['timestamp']<=3600][-30:]
        if r:rows.append((i,sum(x['attempts'] for x in r),sum(x['received'] for x in r),len(r),len({x['session_id'] for x in r}),max(x['timestamp'] for x in r)))
    return Evidence(now,now,now,frame['config'],frame['config'],frame['config'],t['rx_boot'],t['rx_boot'],frame['boot'],True,True,True,True,True,True,
        900,120,'NONE',0,2,1000,engine.dwell,f['pdr'],f['loss_burst'],f['snr_margin_db'],f['snr_trend_db'],f['rssi_dbm'],(1.,1.),2217.984,3000,tuple(rows),True)

def demonstrate(root):
    """No serial transport is constructed; all packets and scopes are synthetic."""
    root=Path(root);t=1800000000.;seq=0
    a=PortableEngine(root,'DEMO',sample=True,session_id='synthetic-hybrid-session-a')
    for c in range(1,62):seq+=1;a.feed(sample_line(seq,c),t+c*12)
    before=a.learner.propose(context(a.previous,'DEMO'),a.last_utc,1,a.features(),(1,25))
    scope=Scope('SYNTHETIC_FIXTURE','SYNTHETIC',(1,25),(1,25),(1,25),True,t+10000,'OFFLINE fixture; never physical authorization')
    evidence=synthetic_evidence(a);steps=[];updates=len(a.learner.records)
    rejected=evaluate(2,'RL_EXPLORATION_PROPOSAL',evidence,scope,1)
    assert rejected.decision=='REJECT' and len(a.learner.records)==updates
    steps.append(dict(step='Unsafe catalog proposal rejected',source='ADVERSARIAL_SYNTHETIC_PROPOSAL_FIXTURE_NOT_MODEL_OUTPUT',decision=asdict(rejected),updates_before=updates,updates_after=len(a.learner.records)))
    degraded=replace(evidence,pdr=.8,loss_burst=2,snr_margin=1.,snr_trend=-4.)
    rule=cold_start(dict(a.features(),pdr=.8,loss_burst=2,snr_margin_db=1.,snr_trend_db=-4.),(1,25))
    override=evaluate(2,'RL_EXPLORATION_PROPOSAL',degraded,scope,rule.selected)
    assert override.decision=='OVERRIDE' and override.target==25
    steps.append(dict(step='Degraded-link synthetic safety override',decision=asdict(override),not_training=True))
    accepted=evaluate(before['selected'],before['mode'],evidence,scope,1)
    assert before['selected']==25 and accepted.decision=='ACCEPT'
    steps.append(dict(step='Actual bandit-generated exploratory proposal accepted in simulation',proposal={k:v for k,v in before.items() if k!='ranking'},decision=asdict(accepted)))
    a.begin_switch(accepted.target,99,a.last_utc+1);seq+=1;a.feed(sample_line(seq,0,body='EVENT,SYNCED,99,25'),a.last_utc+2)
    start=a.last_utc
    for c in range(1,47):seq+=1;a.feed(sample_line(seq,c,25,2,99,gps=True),start+12*c)
    assert a.switch['state']=='VERIFIED_SYNTHETIC_ONLY'
    steps.append(dict(step='Mock handshake and subsequent target windows',verification=a.switch['state'],total_updates=len(a.learner.records)))
    a.close();last=a.last_utc
    for name,cfg in [('b',25),('c',1)]:
        b=PortableEngine(root,'DEMO',sample=True,session_id='synthetic-hybrid-session-'+name)
        for c in range(1,62):b.feed(sample_line(c,c,cfg,boot=2 if name=='b' else 3),last+12*c)
        last=b.last_utc;b.close()
    final=b.learner.propose(context(b.windows[-1],'DEMO'),last,1,b.features(),(1,25))
    # close() censors live context; use the final accepted window's context for the model comparison.
    final=b.learner.propose(b.windows[-1]['context'],last,1,dict(b.features(),current=1),(1,25))
    assert final['selected']==1 and final['mode']=='RL_EVIDENCE_BACKED_PROPOSAL'
    restored=PortableEngine(root,'DEMO',sample=True,session_id='synthetic-hybrid-reload');n=len(restored.learner.records);restored.close()
    assert n==22
    steps.append(dict(step='Learning changed scoped proposal after repeated-session evidence',before=25,after=1,mode=final['mode'],persisted_updates=n))
    report=dict(domain='SYNTHETIC_ONLY',hardware_operations=0,serial_writes=0,updates=n,steps=steps,catalog_ranking=final['ranking'],scope=asdict(scope))
    (root/'demo_report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    return report,b

def run_demo(args):
    root=args.output/'hybrid-demos'/('run-'+time.strftime('%Y%m%dT%H%M%S',time.gmtime())+'-'+uuid.uuid4().hex[:6])
    report,engine=demonstrate(root)
    print(encoded(dict(report=str(root/'demo_report.json'),domain=report['domain'],updates=report['updates'],hardware_operations=0)),flush=True)
    if not args.exit_after_sample:
        app=Live(args);app.engine=engine;app.phase='SYNTHETIC_HYBRID_DEMO';app.started=time.monotonic();app.demo_report=report
        serve(app,args)
    return 0

def evaluate_replay_proposal(engine,proposal,first_timestamp):
    """Recorded-clock policy evaluation; no current port, control lease or RF authority."""
    app=Live(arguments(['--rx-only']))
    app.engine=engine;app.phase='OFFLINE_RECORDED_REPLAY';app.started=time.monotonic()
    # Reuse the actual application's immutable measurement extraction. Freeze the
    # measurement clock, but never promote recorded ARM/status to a live connection.
    evidence=replace(app.safety_evidence(now=engine.last_utc),
        session_elapsed=max(0.,engine.last_utc-first_timestamp),
        lease_remaining=0.,max_switches=0,connected=False,controls=False,exploration=False)
    rule=cold_start(engine.features(),app.scope.functionally_tested)
    decision=evaluate(proposal['selected'],proposal['mode'],evidence,app.scope,rule.selected)
    return dict(mode='OFFLINE_RECORDED_PROPOSAL_EVALUATION',
        time_basis='Recorded final timestamp; freshness is evaluated inside the recording, not as current live telemetry',
        evaluation_timestamp=engine.last_utc,current_recorded_config=evidence.current,
        hypothetical_proposed_config=proposal['selected'],cold_start=asdict(rule),
        supervisor=asdict(decision),scope=asdict(app.scope),evidence=asdict(evidence),
        physical_set_permitted=False,physical_set_sent=False,proposal_physically_applied=False,
        actual_historical_applied_config=evidence.current,
        historical_switch_verification=engine.switch['state'] if engine.switch else 'NO_SWITCH',
        authority_note='Replay grants zero physical switch allowance or lease. Historical armed status is retained as recorded only; no RF qualification is invented.',
        decision_note='Supervisor returns at failed authority/source gates; later target/exploration checks are not reached. HOLD is not target reliability approval.',
        hypothetical_learning_updates=0)


def replay_hardware(args):
    source=args.hybrid_replay.resolve();metadata=json.loads((source/'metadata.json').read_text());original=json.loads((source/'result.json').read_text())
    if metadata.get('synthetic') or metadata.get('domain')!='PORTABLE_RX_COUNTER_OBSERVATION_V2':raise ValueError('Recorded physical PORTABLE session required; synthetic input cannot become physical')
    raw=source/'raw.jsonl';sha=hashlib.sha256(raw.read_bytes()).hexdigest()
    root=args.output/'recorded-replays'/('replay-'+time.strftime('%Y%m%dT%H%M%S',time.gmtime())+'-'+uuid.uuid4().hex[:6])
    e=PortableEngine(root,metadata['scenario'],session_id=metadata['session_id'])
    switch=original.get('switch');injected=False;first_timestamp=None
    for line in raw.read_text(encoding='utf-8').splitlines():
        row=json.loads(line);data=bytes.fromhex(row['raw_hex'])
        if first_timestamp is None:first_timestamp=row['timestamp']
        if hashlib.sha256(data).hexdigest()!=row['sha256']:raise ValueError('Saved raw digest mismatch; stop replay')
        if switch and not injected and row['timestamp']>=switch['requested_utc']:
            e.begin_switch(switch['target'],switch['txn'],switch['requested_utc']);injected=True
        if row.get('framing_error'):e.censor('OVERSIZED_SERIAL_LINE')
        else:e.feed(data,row['timestamp'])
    proposal=e.learner.propose(context(e.previous,e.scenario),e.last_utc,e.latest['frame']['config'] if e.latest else 1,e.features(),(1,25))
    evaluation=evaluate_replay_proposal(e,proposal,first_timestamp if first_timestamp is not None else e.last_utc)
    snap=e.snapshot();e.close()
    assert sha==hashlib.sha256(raw.read_bytes()).hexdigest()
    for key in ['received_records','inferred_attempts','matched_in_closed_windows','updates']:
        if snap[key]!=original[key]:raise ValueError('Replay differs from preserved result: '+key)
    report=dict(origin='RECORDED_PHYSICAL_REPLAY_NOT_A_NEW_EXPERIMENT',source=str(source),source_raw_sha256=sha,new_hardware_operations=0,
        original_session_id=e.session_id,duplicate_experience_ids_preserved=True,records=snap['received_records'],accepted_attempts=snap['inferred_attempts'],received=snap['matched_in_closed_windows'],updates_reconstructed=snap['updates'],recorded_switch=snap['switch'],proposal={k:v for k,v in proposal.items() if k!='ranking'},rf_qualified_ids=[],safety_evaluation=evaluation)
    (root/'replay_report.json').write_text(json.dumps(report,indent=2)+'\n')
    meta=json.loads((e.folder/'metadata.json').read_text());meta.update(observation_origin=report['origin'],source=str(source),source_raw_sha256=sha);(e.folder/'metadata.json').write_text(encoded(meta)+'\n')
    print(encoded(dict(report=str(root/'replay_report.json'),origin=report['origin'],records=report['records'],updates_reconstructed=report['updates_reconstructed'],new_hardware_operations=0,safety_evaluation=evaluation)),flush=True)
    return 0
