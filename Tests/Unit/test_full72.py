"""FULL72 offline regressions. Every generated observation is SYNTHETIC."""
import dataclasses,json,struct,time,unittest,zlib,subprocess
from unittest.mock import patch
from pathlib import Path
from Application.Final.profiles import BASE,POWER,FULL,firmware_ids,PROFILES
from Application.Final.portable import PortableEngine,parse,catalog
from Application.Final.portable_live import arguments,sample_line,run_sample
from Application.Final.safety_supervisor import load_scope,evaluate
from Application.Final.hybrid_policy import cold_start
from Application.Final.commissioning import CommissioningRun,CommissioningLedger
from Application.Final.timing import *
from Tests.Unit import test_power_integration as power_fixtures

def line(seq,count=0,cfg=1,body=None,epoch=1,txn=0):
    if body is not None:return sample_line(seq,count,body=body.replace(BASE,FULL))
    raw=sample_line(seq,count,cfg,epoch,txn);parts=raw.decode().strip().split(',')
    frame=bytearray.fromhex(parts[4]);struct.pack_into('<I',frame,4,PROFILES[FULL][1]);struct.pack_into('<I',frame,56,zlib.crc32(frame[:56]));parts[4]=frame.hex()
    text=','.join(parts[:-1]).encode();return text+f',{zlib.crc32(text):08x}\n'.encode()

class Full72(unittest.TestCase):
 def setUp(self):
    self.p=power_fixtures.PowerIntegration();self.p.setUp();self.f=self.p.f;self.now=time.time()
 def tearDown(self):self.p.tearDown()
 def test_launcher_sample_honors_full72_profile_and_isolates_learning(self):
    a=arguments(['--rx-only','--firmware-profile',FULL,'--sample','--output',str(self.f.root/'launcher')])
    with patch('serial.Serial',side_effect=AssertionError('Offline sample must never open USB')):
        e=run_sample(a)
    self.assertEqual(e.profile,FULL);self.assertEqual(e.status['profile'],FULL)
    self.assertIn(FULL,e.folder.parts);self.assertTrue(e.sample)
    self.assertEqual(e.switch['state'],'VERIFIED_SYNTHETIC_ONLY')
    self.assertEqual(len(e.learner.records),10)
    self.assertFalse((a.output/'live').exists())
 def app(self,baseline=True):
    a=self.f.app();a.profile=FULL;a.envelope=firmware_ids(FULL);a.allowed=a.envelope
    a.base_functional=(1,25) if baseline else ()
    a.scope=dataclasses.replace(a.scope,firmware_profile=FULL,qualified=a.envelope,operator_allowed=a.envelope,
        commissioning_allowed=a.envelope,functionally_tested=a.base_functional)
    a.ledger=CommissioningLedger(self.f.root/'full-ledger.jsonl','SYNTHETIC','SYNTHETIC_FULL72_IDENTITY')
    a.engine=PortableEngine(self.f.root/'full72','corridor',sample=True,profile=FULL);self.f.engines.append(a.engine)
    a.commission=CommissioningRun(a.ledger,a.envelope)
    return a
 def feed_source(self,a,cfg=1):
    seq=1
    a.engine.feed(line(seq,body=f'STATUS,{BASE},RX,1,{cfg}'),self.now)
    for count in range(1,32):seq+=1;a.engine.feed(line(seq,count,cfg),self.now-372+count*12)
    seq+=1;a.engine.feed(line(seq,body=f'STATUS,{BASE},RX,1,{cfg}'),self.now)
    return seq
 def test_original_cartesian_72_ids_and_separate_profiles(self):
    from itertools import product
    rows=catalog(FULL)
    self.assertEqual({(r['sf'],r['bandwidth_khz'],r['coding_rate_denominator'],r['tx_power_dbm']) for r in rows},set(product(range(7,13),(125,250),(5,7),(10,14,17))))
    self.assertEqual(firmware_ids(FULL),tuple(range(1,73)))
    self.assertEqual(len(firmware_ids(BASE)),16);self.assertEqual(len(firmware_ids(POWER)),48)
    self.assertEqual(sum(r['software_eligible'] for r in rows),72)
    self.assertEqual(len({PROFILES[p][1] for p in (BASE,POWER,FULL)}),3)
    self.assertEqual(len({v[1] for v in PROFILES.values()}),len(PROFILES))
 def test_all_72_actual_parser_crc_registers_and_pair_separation(self):
    for i in range(1,73):
        t=parse(line(i,1,i),FULL);self.assertTrue(t['phy_ok'],i)
        for other in (BASE,POWER):
            with self.assertRaises(ValueError):parse(line(i,1,i),other)
    self.assertTrue(catalog(FULL)[60]['ldro']);self.assertTrue(catalog(FULL)[66]['ldro'])
    bad=bytearray(line(1,1,72));bad[-3]^=1
    with self.assertRaises(ValueError):parse(bytes(bad),FULL)
 def test_high_sf_reservation_is_feasible_with_matched_bounds(self):
    self.assertGreater(reserve_us(64)+2*reserve_us(25),3000000)
    for i in range(1,73):
        self.assertLessEqual(reserve_us(i)+2*reserve_us(25),5000000)
        self.assertGreaterEqual(interval_seconds(FULL,i)*50000,reserve_us(i)+2*reserve_us(25))
        self.assertGreater(recovery_seconds(FULL,i),3*interval_seconds(FULL,i))
        self.assertGreater(link_timeout_seconds(FULL,i),2*interval_seconds(FULL,i))
    self.assertEqual(interval_seconds(FULL,64),96)
    self.assertEqual(max_lease_seconds(BASE),1800);self.assertEqual(max_lease_seconds(FULL),3600)
 def test_real_scope_requires_each_power_reference_and_profile(self):
    p,d=self.p.scope_file();d.update(firmware_profile=FULL,qualified_ids=list(firmware_ids(FULL)),commissioning_ids=list(firmware_ids(FULL)))
    p.write_text(json.dumps(d));s=load_scope(p,firmware_ids(FULL),self.now,FULL)
    self.assertFalse(s.functionally_tested)
    for power in ('10','14','17'):
        copy=json.loads(json.dumps(d));del copy['power_erp_upper_dbm'][power];p.write_text(json.dumps(copy))
        with self.assertRaisesRegex(ValueError,'each enabled power'):load_scope(p,firmware_ids(FULL),self.now,FULL)
    p.write_text(json.dumps(d))
    with self.assertRaisesRegex(ValueError,'profile'):load_scope(p,(1,25),self.now,BASE)
 def test_undertrained_power_only_rule_can_propose_but_not_apply(self):
    f=dict(current=1,sample_count=8,pdr=.8,loss_burst=2,snr_margin_db=2,snr_trend_db=-1,rssi_dbm=-105)
    d=cold_start(f,(1,2,3));self.assertEqual(d.selected,2)
    a=self.app();self.feed_source(a);a.commission=None
    e=dataclasses.replace(a.safety_evidence(),pdr=.8,snr_margin=2)
    d=evaluate(2,'RL_EXPLORATION_PROPOSAL',e,a.scope,2)
    self.assertEqual(d.decision,'REJECT');self.assertIn('TARGET_NOT_FUNCTIONALLY_VERIFIED',d.reasons)
    self.assertEqual(a.serial.commands,[])
 def test_new_installation_baseline_observed_without_set_then_commissions(self):
    a=self.app(False);seq=1
    a.engine.feed(line(seq,body=f'STATUS,{BASE},RX,1,1'),self.now)
    seq+=1;a.engine.feed(line(seq,1),self.now);a.commission_tick()
    self.assertEqual(a.commission.pending['kind'],'BASELINE');self.assertEqual(a.serial.commands,[])
    for count in range(2,12):seq+=1;a.engine.feed(line(seq,count),self.now)
    seq+=1;a.engine.feed(line(seq,body=f'STATUS,{BASE},RX,1,1'),self.now);a.commission_tick()
    receipt=a.ledger.latest()[1]
    self.assertEqual(receipt['result'],'PASS');self.assertEqual(receipt['txn'],0)
    self.assertEqual(receipt['verification'],'VERIFIED_SYNTHETIC_ONLY')
    self.assertIn(1,a.selectable());self.assertEqual(a.serial.commands,[])
    for count in range(12,32):seq+=1;a.engine.feed(line(seq,count),self.now)
    seq+=1;a.engine.feed(line(seq,body=f'STATUS,{BASE},RX,1,1'),self.now);a.commission_tick()
    self.assertEqual(len(a.serial.commands),1);self.assertTrue(a.serial.commands[0].startswith(b'SET,2,'))
 def test_new_baseline_requires_explicit_commission_scope(self):
    a=self.app(False);a.scope=dataclasses.replace(a.scope,commissioning_allowed=(25,))
    self.feed_source(a);a.commission_tick()
    self.assertIsNone(a.commission.pending);self.assertEqual(a.serial.commands,[])
    self.assertFalse(a.selectable())
 def test_baseline_serial_fault_can_never_grant_functional_pass(self):
    a=self.app(False);a.engine.feed(line(1,body=f'STATUS,{BASE},RX,1,1'),self.now);a.engine.feed(line(2,1),self.now);a.commission_tick()
    a.engine.censor('MALFORMED_SERIAL:test');a.commission_tick()
    self.assertEqual(a.ledger.latest()[1]['result'],'FAIL');self.assertFalse(a.ledger.verified_ids())
 def test_slow_target_commissioning_deadline_and_no_counterfactual_learning(self):
    a=self.app();seq=self.feed_source(a)
    a.args.seconds=3300
    before=len(a.engine.learner.records)
    a.request_switch(64,commissioning=True);txn=a.engine.switch['txn']
    self.assertEqual(len(a.engine.learner.records),before)
    self.assertGreater(a.engine.switch['deadline']-self.now,500)
    self.assertGreater(a.commission.pending['deadline']-self.now,1600)
    # Time beyond old 60-second packet gap is expected at SF12, not a lost trial.
    a.engine.status_time=self.now+80
    with patch('Application.Final.portable_live.time.time',return_value=self.now+80):a.tick()
    self.assertFalse(a.stop_event.is_set());self.assertEqual(a.engine.switch['state'],'VERIFYING')
    self.assertEqual(a.engine.switch['txn'],txn);self.assertEqual(len(a.engine.learner.records),before)
 def test_short_lease_rejects_slow_commissioning_before_write(self):
    a=self.app();self.feed_source(a)
    with self.assertRaisesRegex(ValueError,'COMMISSIONING_NEEDS'):a.request_switch(64,commissioning=True)
    self.assertEqual(a.serial.commands,[])
 def test_unqualified_proposal_remains_unapplied_and_no_reward(self):
    a=self.app();self.feed_source(a);a.commission=None
    a.scope=dataclasses.replace(a.scope,rf_verified=False)
    before=len(a.engine.learner.records);p=a.decision_pipeline()
    self.assertEqual(len(p['rl']['ranking']),72);self.assertEqual(p['actual_config'],1)
    with self.assertRaises(ValueError):a.request_switch(72,automatic=True)
    self.assertEqual(len(a.engine.learner.records),before);self.assertEqual(a.serial.commands,[])
 def test_scope_gate_before_open_and_profile_specific_lease(self):
    with patch('serial.Serial',side_effect=AssertionError('No hardware')):
        with self.assertRaises(SystemExit):arguments(['--rx-only','--firmware-profile',FULL,'--field','--seconds','3300','--rf-scope','UNIT_TEST_ONLY'])
    self.assertEqual(arguments(['--rx-only','--firmware-profile',FULL,'--seconds','3300']).seconds,3300)
    with self.assertRaises(SystemExit):arguments(['--rx-only','--seconds','3300'])
 def test_full72_dashboard_renders_all_rows(self):
    a=self.app();self.feed_source(a);state=a.snapshot();root=Path(__file__).resolve().parents[2]
    self.assertEqual(state['operating']['envelope_count'],72);self.assertEqual(len(state['operating']['rows']),72)
    r=subprocess.run(['C:/Program Files/nodejs/node.exe',str(root/'Tests/Unit/portable_status_page.cjs'),str(root/'Application/Final/static/portable_live.html')],input=json.dumps(state),capture_output=True,text=True,encoding='utf-8',timeout=5)
    self.assertEqual(r.returncode,0,r.stderr);page=json.loads(r.stdout)
    self.assertEqual(str(page['firmware-count']),'72');self.assertIn('10/14/17',page['physical-dimensions'])
 def test_sf12_observed_updates_persist_only_under_actual_action(self):
    e=PortableEngine(self.f.root/'persist','corridor',sample=True,profile=FULL);self.f.engines.append(e)
    for i in range(1,12):e.feed(line(i,i,64),self.now+i*96)
    self.assertEqual(len(e.learner.records),1);self.assertEqual(e.learner.records[0]['applied_config'],64)
    e.close();again=PortableEngine(self.f.root/'persist','corridor',sample=True,profile=FULL);self.f.engines.append(again)
    self.assertEqual(len(again.learner.records),1);self.assertIn(FULL,str(again.folder))
    self.assertFalse(any(r['applied_config']!=64 for r in again.learner.records))

 def test_all_71_other_targets_pass_only_explicit_commission_gate(self):
    a=self.app();self.feed_source(a);a.args.seconds=3300;e=a.safety_evidence()
    for target in range(2,73):
        d=evaluate(target,'COMMISSIONING_TRIAL',e,a.scope)
        self.assertEqual(d.decision,'ACCEPT',(target,d.reasons))
        blocked=evaluate(target,'COMMISSIONING_TRIAL',e,dataclasses.replace(a.scope,commissioning_allowed=()))
        self.assertEqual(blocked.decision,'REJECT')
    self.assertEqual(a.serial.commands,[])
 def test_slow_target_complete_switch_receipt_and_actual_action_update(self):
    a=self.app();seq=self.feed_source(a);a.args.seconds=3300
    before=len(a.engine.learner.records);a.request_switch(64,commissioning=True);txn=a.engine.switch['txn']
    seq+=1;a.engine.feed(line(seq,body=f'EVENT,SYNCED,{txn},64'),self.now+100)
    for count in range(2,16):seq+=1;a.engine.feed(line(seq,count,64,epoch=2,txn=txn),self.now+96*count)
    seq+=1;a.engine.feed(line(seq,body=f'STATUS,{BASE},RX,1,64'),self.now+1440)
    result=a.commission.observe(a.engine,self.now+1440)
    self.assertEqual(result['result'],'PASS');self.assertEqual(result['verification'],'VERIFIED_SYNTHETIC_ONLY')
    self.assertEqual(result['received'],10);self.assertEqual(len(a.engine.learner.records),before+1)
    self.assertEqual(a.engine.learner.records[-1]['applied_config'],64)
    self.assertEqual(a.engine.switch['target'],64);self.assertEqual(len(a.serial.commands),1)
 def test_power_reduction_has_cost_hysteresis_and_independent_reliability(self):
    a=self.app();self.feed_source(a,3)
    a.scope=dataclasses.replace(a.scope,functionally_tested=a.envelope)
    e=dataclasses.replace(a.safety_evidence(),dwell=6,evidence_rows=((1,100,100,10,2,self.now),(3,100,100,10,2,self.now)))
    d=evaluate(1,'RL_EVIDENCE_BACKED_PROPOSAL',e,a.scope)
    self.assertEqual(d.decision,'ACCEPT',d.reasons)
    weak=dataclasses.replace(e,evidence_rows=((1,10,10,1,1,self.now),))
    self.assertIn('INDEPENDENT_RELIABILITY_GATE_FAILED',evaluate(1,'RL_EVIDENCE_BACKED_PROPOSAL',weak,a.scope).reasons)
    f=dict(current=3,sample_count=8,pdr=1.,loss_burst=0,snr_margin_db=20,snr_trend_db=0,rssi_dbm=-77)
    self.assertEqual(cold_start(f,(1,2,3)).selected,1)

 def test_automatic_accepted_proposal_switch_then_only_observed_target_trains(self):
    a=self.app();seq=self.feed_source(a);a.commission=None;a.args.auto=True;a.args.explore=True
    for count in range(32,62):seq+=1;a.engine.feed(line(seq,count),self.now)
    before=len(a.engine.learner.records)
    # Deliberate RL output fixture exercises the real supervisor and automatic executor.
    proposal=dict(selected=25,mode='RL_EXPLORATION_PROPOSAL',ranking=[])
    with patch.object(a.engine.learner,'propose',return_value=proposal):
        a.tick()
    self.assertEqual(a.hybrid['supervisor']['decision'],'ACCEPT')
    self.assertTrue(a.serial.commands[-1].startswith(b'SET,25,'))
    self.assertEqual(a.engine.switch['state'],'VERIFYING')
    self.assertEqual(len(a.engine.learner.records),before)
    txn=a.engine.switch['txn'];seq+=1;a.engine.feed(line(seq,body=f'EVENT,SYNCED,{txn},25'),self.now)
    for count in range(1,15):seq+=1;a.engine.feed(line(seq,count,25,epoch=2,txn=txn),self.now)
    self.assertEqual(a.engine.switch['state'],'VERIFIED_SYNTHETIC_ONLY')
    self.assertEqual(len(a.engine.learner.records),before+1)
    self.assertEqual(a.engine.learner.records[-1]['applied_config'],25)

 def test_automatic_weak_link_overrides_rl_with_tested_robust_target(self):
    a=self.app();seq=self.feed_source(a);a.commission=None;a.args.auto=True
    # A real feature calculation over deliberately weak synthetic received signals.
    for sample in a.engine.signal_history:
        sample['rssi_dbm']=-112;sample['snr_db']=-5
    before=len(a.engine.learner.records)
    proposal=dict(selected=7,mode='RL_EXPLORATION_PROPOSAL',ranking=[])
    with patch.object(a.engine.learner,'propose',return_value=proposal):
        a.tick()
    decision=a.hybrid['supervisor']
    self.assertEqual((decision['decision'],decision['proposal'],decision['target']),('OVERRIDE',7,25))
    self.assertIn('TARGET_NOT_FUNCTIONALLY_VERIFIED',decision['reasons'])
    self.assertEqual(a.hybrid['rule']['selected'],25)
    self.assertEqual(len(a.serial.commands),1);self.assertTrue(a.serial.commands[0].startswith(b'SET,25,'))
    self.assertEqual(len(a.engine.learner.records),before)
    self.assertEqual(a.engine.latest['frame']['config'],1)

 def test_automatic_rejection_has_no_write_or_counterfactual_update(self):
    a=self.app();self.feed_source(a);a.commission=None;a.args.auto=True
    before=len(a.engine.learner.records)
    proposal=dict(selected=72,mode='RL_EVIDENCE_BACKED_PROPOSAL',ranking=[])
    with patch.object(a.engine.learner,'propose',return_value=proposal):
        a.tick()
    self.assertEqual(a.hybrid['supervisor']['decision'],'REJECT')
    self.assertEqual(a.serial.commands,[]);self.assertIsNone(a.engine.switch)
    self.assertEqual(len(a.engine.learner.records),before)

if __name__=='__main__':unittest.main()
