import contextlib,dataclasses,io,json,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
from Application.Final.portable_live import Live,arguments,sample_line,main
from Application.Final.portable import PortableEngine
from Application.Final.safety_supervisor import Scope,FIRMWARE_IDS,evaluate,load_scope
from Application.Final.commissioning import CommissioningLedger,CommissioningRun,plan
from Application.Final.learning import context

class Portable16Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.engines=[];self.seq=0;self.now=time.time()
 def tearDown(self):
  for e in self.engines:
   if not e.closed:e.close()
  self.tmp.cleanup()
 def engine(self,folder='engine'):
  e=PortableEngine(self.root/folder,'corridor',sample=True);self.engines.append(e);return e
 def scope(self):
  return Scope('MOCK_ONLY','SYNTHETIC',FIRMWARE_IDS,FIRMWARE_IDS,(1,25),True,self.now+2500,'SYNTHETIC qualification fixture',FIRMWARE_IDS,(),'MOCK_EQUIPMENT','MOCK_BINARY')
 def feed(self,e,count=0,cfg=1,epoch=1,txn=0,body=None,boot=1,stamp=None):
  self.seq+=1;e.feed(sample_line(self.seq,count,cfg,epoch,txn,body=body,boot=boot),self.now if stamp is None else stamp)
 def app(self):
  args=arguments(['--rx-only','--sample','--seconds','1500','--max-switches','2','--output',str(self.root)])
  class Fake:
   def __init__(self):self.commands=[]
   def write(self,data):self.commands.append(data);return len(data)
  app=Live(args,Fake);app.engine=self.engine('app-'+str(len(self.engines)));app.engine.learner.phy_transfer=True;app.scope=self.scope();app.controls=True
  app.started=time.monotonic()-400;app.phase='CONNECTED';app.serial=Fake();app.armed_sent=True
  self.feed(app.engine,body='STATUS,PORTABLE_V2,RX,1,1')
  for c in range(1,32):self.feed(app.engine,c,stamp=self.now-372+c*12)
  self.feed(app.engine,body='STATUS,PORTABLE_V2,RX,1,1')
  app.commission=CommissioningRun(app.ledger,FIRMWARE_IDS)
  return app
 def complete_target(self,app,target):
  e=app.engine;txn=e.switch['txn'];epoch=e.switch['source_epoch']+1
  self.feed(e,body=f'EVENT,SYNCED,{txn},{target}')
  for count in range(1,15):self.feed(e,count,target,epoch,txn)
  self.feed(e,body=f'STATUS,PORTABLE_V2,RX,1,{target}')
  app.commission_tick()
 def test_original_nonconsecutive_16_ids_and_default_not_two_actions(self):
  self.assertEqual(FIRMWARE_IDS,(1,4,7,10,13,16,19,22,25,28,31,34,37,40,43,46))
  self.assertEqual(arguments(['--rx-only']).allowed,FIRMWARE_IDS)
 def test_every_action_can_reach_rl_proposal_without_qualification_claim(self):
  e=self.engine();e.learner.phy_transfer=True
  for cfg in FIRMWARE_IDS:
   p=e.learner.propose('corridor|START',self.now,1,e.features(),(cfg,))
   self.assertEqual(p['selected'],cfg);self.assertEqual(len(p['ranking']),72)
   self.assertFalse(next(r for r in p['ranking'] if r['config']==cfg)['statistically_supported'])
 def test_cross_config_phy_prediction_does_not_add_measured_trials(self):
  e=self.engine();e.learner.phy_transfer=True
  for c in range(1,32):self.feed(e,c)
  p=e.learner.propose(context(e.previous,'corridor'),self.now,1,e.features(),FIRMWARE_IDS)
  r=next(r for r in p['ranking'] if r['config']==7)
  self.assertIsNotNone(r['phy_transfer']['predicted_pdr']);self.assertLessEqual(r['phy_transfer']['pseudo_strength'],2)
  self.assertEqual(r['attempts'],0);self.assertFalse(r['statistically_supported']);self.assertEqual(r['phy_transfer']['confidence_trials_added'],0)
 def test_model_and_prior_features_persist_and_closed_snapshot_works(self):
  e=self.engine('persist');e.learner.phy_transfer=True
  for c in range(1,32):self.feed(e,c)
  e.close();restored=self.engine('persist');restored.learner.phy_transfer=True
  self.assertEqual(len(restored.learner.records),3);self.assertEqual(len(restored.learner.feature_records),3)
  restored.close();p=restored.learner.propose('corridor|P3B0',self.now,1,restored.features(),FIRMWARE_IDS);self.assertEqual(len(p['ranking']),72)
 def test_commission_plan_without_scope_skips_all_without_any_port(self):
  out=io.StringIO()
  with patch('serial.Serial',side_effect=AssertionError('No hardware')),contextlib.redirect_stdout(out):
   self.assertEqual(main(['--rx-only','--commission-plan','--output',str(self.root)]),0)
  r=json.loads(out.getvalue());self.assertEqual(len(r['rows']),16);self.assertFalse(any(x['eligible'] for x in r['rows']));self.assertEqual(r['selectable'],[])
 def test_commissioning_unknown_target_requires_explicit_scope(self):
  a=self.app();e=a.safety_evidence()
  self.assertEqual(evaluate(4,'RL_EXPLORATION_PROPOSAL',e,a.scope).decision,'REJECT')
  self.assertEqual(evaluate(4,'COMMISSIONING_TRIAL',e,a.scope).decision,'ACCEPT')
  self.assertEqual(evaluate(4,'COMMISSIONING_TRIAL',e,dataclasses.replace(a.scope,commissioning_allowed=())).decision,'REJECT')
  self.assertEqual(evaluate(4,'COMMISSIONING_TRIAL',e,dataclasses.replace(a.scope,qualified=(1,25))).decision,'REJECT')
 def test_automatic_commission_switch_receipt_dynamic_selection_and_resume(self):
  a=self.app();a.commission_tick();self.assertEqual(a.engine.switch['target'],4)
  self.assertEqual(len(a.serial.commands),1);self.assertTrue(a.serial.commands[0].startswith(b'SET,4,'))
  self.assertNotIn(4,a.selectable());self.complete_target(a,4)
  self.assertIn(4,a.selectable());self.assertEqual(a.ledger.latest()[4]['result'],'PASS')
  self.assertEqual(a.ledger.latest()[4]['received'],10);self.assertEqual(a.ledger.latest()[4]['observation_domain'],'OFFLINE_SAMPLE_PORTABLE_V2')
  loaded=CommissioningLedger(a.ledger.path,'SYNTHETIC',a.ledger.identity)
  self.assertIn(4,loaded.verified_ids());self.assertIn('ALREADY_PASSED',next(r for r in plan(a.scope,loaded,FIRMWARE_IDS,self.now) if r['config']==4)['reasons'])
  self.assertNotIn(4,CommissioningLedger(a.ledger.path,'SYNTHETIC','DIFFERENT_EQUIPMENT').verified_ids())
  self.assertEqual(a.snapshot()['operating']['envelope_count'],16)
 def test_synthetic_ledger_cannot_qualify_live_hardware(self):
  a=self.app();a.commission_tick();self.complete_target(a,4)
  with self.assertRaisesRegex(ValueError,'domain'):CommissioningLedger(a.ledger.path,'LIVE',a.ledger.identity)
 def test_hash_tampering_revokes_dynamic_eligibility(self):
  a=self.app();a.commission_tick();self.complete_target(a,4)
  raw=a.engine.folder/'raw.jsonl';a.engine.raw.flush();raw.write_bytes(b'CORRUPT'+raw.read_bytes()[7:])
  self.assertNotIn(4,a.ledger.verified_ids())
 def test_failure_is_recorded_and_not_automatically_retried(self):
  a=self.app();a.commission_tick();a.engine.switch['state']='FAILED_NO_READY';a.commission_tick()
  self.assertTrue(a.stop_event.is_set());self.assertEqual(a.ledger.latest()[4]['result'],'FAIL')
  row=next(r for r in plan(a.scope,a.ledger,FIRMWARE_IDS,self.now) if r['config']==4)
  self.assertFalse(row['eligible']);self.assertIn('PRIOR_ATTEMPT_REQUIRES_REVIEW_NO_AUTO_RETRY',row['reasons'])
  self.assertEqual(len(a.serial.commands),1)
 def test_partial_started_and_timeout_resume_as_incomplete_not_pass(self):
  a=self.app();a.commission_tick()
  loaded=CommissioningLedger(a.ledger.path,'SYNTHETIC',a.ledger.identity)
  self.assertEqual(loaded.verified_ids(),());self.assertFalse(next(r for r in plan(a.scope,loaded,FIRMWARE_IDS,self.now) if r['config']==4)['eligible'])
  a.commission.observe(a.engine,self.now+500);self.assertEqual(a.ledger.latest()[4]['result'],'INCOMPLETE')
 def test_reboot_mid_commission_stops_and_does_not_mark_pass(self):
  a=self.app();a.commission_tick();self.feed(a.engine,1,boot=77);a.commission_tick()
  self.assertTrue(a.stop_event.is_set());self.assertEqual(a.ledger.latest()[4]['result'],'FAIL');self.assertNotIn(4,a.selectable())
 def test_insufficient_lease_or_weak_link_never_sends_set(self):
  a=self.app();a.started=time.monotonic()-1100;a.commission_tick();self.assertEqual(a.serial.commands,[])
  e=dataclasses.replace(a.safety_evidence(),lease_remaining=900,pdr=.8,snr_margin=2)
  self.assertEqual(evaluate(4,'COMMISSIONING_TRIAL',e,a.scope).decision,'REJECT')
 def test_independent_exploration_blocked_during_degradation(self):
  a=self.app();e=dataclasses.replace(a.safety_evidence(),exploration=True,dwell=6,pdr=.8)
  d=evaluate(25,'RL_EXPLORATION_PROPOSAL',e,a.scope);self.assertEqual(d.decision,'REJECT');self.assertIn('EXPLORATION_NEEDS_STRONG_STABLE_LINK',d.reasons)
 def test_no_rf_scope_blocks_field_before_serial(self):
  with patch('serial.Serial',side_effect=AssertionError('No hardware')):
   with self.assertRaises(SystemExit):arguments(['--rx-only','--field','--seconds','1500','--rf-scope','Missing equipment scope'])
 def test_default_normal_selection_is_intersection_not_all_uncommissioned(self):
  a=self.app();a.commission=None
  self.assertEqual(a.selectable(),(1,25));p=a.decision_pipeline();self.assertIn(p['rl']['selected'],(1,25))
  self.assertEqual(len(p['rl']['ranking']),72);self.assertEqual(len(a.snapshot()['operating']['rows']),16)
 def test_pass_cannot_be_fabricated_before_handshake_and_windows(self):
  a=self.app();a.commission_tick()
  with self.assertRaisesRegex(ValueError,'PASS'):a.commission.finish(a.engine,'PASS','FAKE')
  self.assertEqual(a.ledger.verified_ids(),())

 def test_start_intent_is_saved_before_set_and_disk_failure_sends_nothing(self):
  a=self.app();original=a.serial.write
  def write(data):
   self.assertEqual(a.ledger.latest()[4]['result'],'STARTED')
   return original(data)
  a.serial.write=write;a.commission_tick();self.assertEqual(len(a.serial.commands),1)
  b=self.app()
  with patch.object(b.ledger,'append',side_effect=OSError('disk full')):
   with self.assertRaisesRegex(OSError,'disk full'):b.request_switch(7,commissioning=True)
  self.assertEqual(b.serial.commands,[]);self.assertTrue(b.stop_event.is_set())
 def test_same_retry_review_reference_cannot_repeat_an_attempt(self):
  a=self.app();a.commission_tick();a.commission.finish(a.engine,'FAIL','TEST_ONLY')
  a.scope=dataclasses.replace(a.scope,commissioning_retry=(4,),retry_reference='review-specific-001')
  self.assertTrue(next(r for r in plan(a.scope,a.ledger,FIRMWARE_IDS,self.now) if r['config']==4)['eligible'])
  a.ledger.append(config=4,result='STARTED',retry_reference=a.scope.retry_reference)
  self.assertFalse(next(r for r in plan(a.scope,a.ledger,FIRMWARE_IDS,self.now) if r['config']==4)['eligible'])
  a.scope=dataclasses.replace(a.scope,retry_reference='review-specific-002')
  self.assertTrue(next(r for r in plan(a.scope,a.ledger,FIRMWARE_IDS,self.now) if r['config']==4)['eligible'])
 def test_tampered_pass_revokes_application_selection_before_control(self):
  a=self.app();a.commission_tick();self.complete_target(a,4)
  self.assertIn(4,a.selectable());a.engine.raw.flush()
  raw=a.engine.folder/'raw.jsonl';raw.write_bytes(b'BROKEN!'+raw.read_bytes()[7:])
  self.assertNotIn(4,a.selectable());self.assertNotIn(4,a.scope.functionally_tested)
 def test_commissioned_nonlegacy_id_reaches_normal_automatic_executor(self):
  a=self.app();a.commission_tick();self.complete_target(a,4);a.commission=None
  # Next normal-policy session at #1; PASS remains in the same equipment ledger.
  a.engine=self.engine('second');a.args.explore=True;a.last_decision_key=None
  self.feed(a.engine,body='STATUS,PORTABLE_V2,RX,1,1')
  for c in range(1,62):self.feed(a.engine,c)
  self.feed(a.engine,body='STATUS,PORTABLE_V2,RX,1,1')
  a.scope=dataclasses.replace(a.scope,operator_allowed=(1,4));a.allowed=(1,4)
  p=a.decision_pipeline();self.assertEqual(p['rl']['selected'],4)
  self.assertEqual(p['supervisor']['decision'],'ACCEPT')
  a.request_switch(4,automatic=True);self.assertTrue(a.serial.commands[-1].startswith(b'SET,4,'))

if __name__=='__main__':unittest.main()
