import dataclasses,hashlib,json,tempfile,time,unittest
from pathlib import Path
from types import SimpleNamespace
from Application.Final.safety_supervisor import Scope,Evidence,evaluate,load_scope,FIRMWARE_IDS,lower_wilson
from Application.Final.hybrid_policy import cold_start,features
from Application.Final.hybrid_demo import demonstrate,synthetic_evidence
from Application.Final.portable import PortableEngine,catalog
from Application.Final.portable_live import Live,arguments,sample_line
from Application.Final.learning import Parameters,context
from Application.Final.store import ExperienceStore

class SupervisorTests(unittest.TestCase):
 def setUp(self):
  self.scope=Scope('TEST_ONLY','SYNTHETIC',(1,25),(1,25),(1,25),True,2000,'Synthetic in-memory equipment fixture; not a CLI permission')
  self.e=Evidence(1000,999,999,1,1,1,'rx','rx','tx',True,True,True,True,True,True,600,120,'NONE',0,2,999,6,1.,0,15.,0.,-70.,(1.,1.),2217.,3000.,((25,100,100,10,2,999),),True)
 def decide(self,target=25,mode='RL_EVIDENCE_BACKED_PROPOSAL',rule=1,**kw):return evaluate(target,mode,dataclasses.replace(self.e,**kw),self.scope,rule)
 def test_qualified_evidence_accept(self):self.assertEqual(self.decide().decision,'ACCEPT')
 def test_all_72_firmware_mask_preserved(self):
  rows=catalog();self.assertEqual(len(rows),72);self.assertEqual(tuple(r['config'] for r in rows if r['software_eligible']),FIRMWARE_IDS);self.assertEqual(len(FIRMWARE_IDS),16)
 def test_unqualified_power_rejected(self):self.assertEqual(self.decide(2).decision,'REJECT')
 def test_invalid_ids_strict(self):
  for target in (None,0,73,True,1.0,'25'):self.assertEqual(self.decide(target).decision,'REJECT')
 def test_rf_qualification_missing_holds_even_with_model_confidence(self):
  d=evaluate(25,'RL_EVIDENCE_BACKED_PROPOSAL',self.e,Scope(operator_allowed=(1,25)),25)
  self.assertEqual(d.decision,'HOLD');self.assertIn('RF_QUALIFICATION_MISSING_OR_EXPIRED',d.reasons)
 def test_freshness_boot_status_phy_guards(self):
  for patch in [dict(timestamp=960),dict(status_timestamp=980),dict(status_boot='other'),dict(status_config=25),dict(phy_ok=False),dict(stable=False),dict(continuity_ok=False),dict(connected=False),dict(armed=False)]:
   with self.subTest(patch=patch):self.assertEqual(self.decide(**patch).decision,'HOLD')
 def test_authority_budget_lease_dwell_failure_guards(self):
  for patch in [dict(controls=False),dict(lease_remaining=154),dict(session_elapsed=59),dict(since_switch=89),dict(switches=2),dict(switch_state='FAILED_TIMEOUT'),dict(switch_state='VERIFYING'),dict(control_airtime_ms=3001)]:
   with self.subTest(patch=patch):self.assertEqual(self.decide(**patch).decision,'HOLD')
  self.assertEqual(self.decide(dwell=2).decision,'REJECT')
 def test_independent_confidence_not_trusted(self):
  for rows in [(),((25,40,40,4,2,999),),((25,100,100,10,1,999),),((25,100,80,10,2,999),)]:self.assertEqual(self.decide(evidence_rows=rows).decision,'REJECT')
 def test_bounded_exploration_distinct_from_qualified(self):
  self.assertEqual(self.decide(mode='RL_EXPLORATION_PROPOSAL',evidence_rows=()).decision,'ACCEPT')
  self.assertEqual(self.decide(mode='RL_EXPLORATION_PROPOSAL',exploration=False).decision,'REJECT')
  self.assertEqual(self.decide(mode='RL_EXPLORATION_PROPOSAL',dwell=5).decision,'REJECT')
 def test_rule_override_same_gates(self):
  d=self.decide(2,rule=25,pdr=.8,snr_margin=1,snr_trend=-4);self.assertEqual((d.decision,d.target),('OVERRIDE',25))
  self.assertEqual(self.decide(2,rule=2).decision,'REJECT')
  self.assertEqual(self.decide(2,rule=25,dwell=2).decision,'REJECT')
 def test_rule_can_override_rl_stay_without_bypassing_candidate_gates(self):
  d=self.decide(1,rule=25,pdr=.8,snr_margin=1,snr_trend=-4)
  self.assertEqual((d.decision,d.target),('OVERRIDE',25))
  self.assertEqual(self.decide(1,rule=25,dwell=2).decision,'HOLD')
  self.assertEqual(self.decide(1,rule=2).decision,'HOLD')
  self.assertEqual(self.decide(1,rule=25,controls=False).decision,'HOLD')
  self.assertEqual(self.decide(1,rule=25,pdr=.4).decision,'HOLD')
 def test_reduction_blocked_when_degrading(self):
  d=self.decide(1,current=25,rx_config=25,status_config=25,pdr=.8,snr_margin=1,snr_trend=-4)
  self.assertEqual(d.decision,'REJECT');self.assertIn('NO_ROBUSTNESS_REDUCTION_ON_DEGRADING_LINK',d.reasons)
 def test_suspected_collapse_holds_not_blind_switch(self):self.assertEqual(self.decide(pdr=.4).decision,'HOLD')
 def test_missing_gps_does_not_enter_safety_loss_logic(self):self.assertNotIn('gps_valid',Evidence.__dataclass_fields__)
 def test_immutable_inputs(self):
  with self.assertRaises(dataclasses.FrozenInstanceError):self.e.current=25
 def test_tunable_rules_strong_and_weak(self):
  f=dict(current=1,sample_count=8,pdr=.8,loss_burst=2,snr_margin_db=1,snr_trend_db=-4,rssi_dbm=-100)
  self.assertEqual(cold_start(f).selected,25)
  self.assertEqual(cold_start(dict(f,current=25,pdr=1.,loss_burst=0,snr_margin_db=15,snr_trend_db=0,rssi_dbm=-70)).selected,1)
  self.assertEqual(cold_start(dict(f,pdr=None)).mode,'HOLD')
 def test_ewma_uses_actual_samples_no_fix_not_loss(self):
  s=[dict(timestamp=i,rssi_dbm=-80,snr_db=5-i,gps_valid=False) for i in range(8)]
  f=features(s,dict(received=10,attempts=10,trailing_loss_burst=0),1,'indoor')
  self.assertFalse(f['gps_valid']);self.assertEqual(f['pdr'],1);self.assertLess(f['snr_trend_db'],0)
 def test_rf_scope_missing_fails_before_any_port(self):
  with self.assertRaises(SystemExit):arguments(['--controls-approved','--seconds','600'])
 def test_synthetic_file_cannot_authorize_real_hardware(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)/'scope.json';p.write_text(json.dumps(dataclasses.asdict(self.scope)))
   with self.assertRaises(ValueError):load_scope(p,(1,25),1000)

 def test_ten_percent_cost_hysteresis_independent_of_rl_claim(self):
  d=self.decide(evidence_rows=((1,100,100,10,2,999),(25,100,100,10,2,999)))
  self.assertEqual(d.decision,'REJECT');self.assertIn('TEN_PERCENT_COST_HYSTERESIS',d.reasons)
 def test_recent_target_deterioration_is_rejected(self):
  d=self.decide(evidence_rows=((25,100,95,10,2,999,True),))
  self.assertEqual(d.decision,'REJECT');self.assertIn('TARGET_RECENT_DETERIORATION',d.reasons)

class HybridIntegrationTests(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.engines=[]
 def tearDown(self):
  for e in self.engines:
   if not e.closed:e.close()
  self.tmp.cleanup()
 def engine(self):
  e=PortableEngine(self.root,'indoor',sample=True);self.engines.append(e);return e
 def test_full72_rank_and_persistent_learning(self):
  e=self.engine()
  for c in range(1,62):e.feed(sample_line(c,c),1000+c)
  p=e.learner.propose(context(e.previous,'indoor'),e.last_utc,1,e.features(),(1,25))
  self.assertEqual(len(p['ranking']),72);self.assertEqual({r['config'] for r in p['ranking']},set(range(1,73)))
  self.assertEqual(p['selected'],25);self.assertEqual(e.learner.p,Parameters())
  e.close();other=self.engine();self.assertEqual(len(other.learner.records),6)
 def test_pre_action_feature_timestamp_not_outcome_timestamp(self):
  e=self.engine()
  for c in range(1,22):e.feed(sample_line(c,c),c)
  rows=[json.loads(x[0]) for x in e.store.db.execute('select body from hybrid_context')]
  self.assertEqual([r['features']['timestamp'] for r in rows],[1,11])
  self.assertEqual([x['timestamp'] for x in e.windows],[11,21])
 def test_rejected_proposal_does_not_train_or_write(self):
  e=self.engine()
  for c in range(1,32):e.feed(sample_line(c,c),time.time())
  app=Live(arguments(['--sample','--output',str(self.root)]));app.engine=e;app.started=time.monotonic()-100;app.phase='CONNECTED'
  before=len(e.learner.records);h=app.decision_pipeline(log=True)
  self.assertEqual(h['supervisor']['decision'],'HOLD');self.assertEqual(len(e.learner.records),before);self.assertEqual(app.writes,0)
 def test_replay_checkpoints_preserve_existing_format(self):
  e=self.engine()
  for c in range(1,12):e.feed(sample_line(c,c),c)
  e.close();s=ExperienceStore.restore(next((e.folder/'checkpoints').glob('*.json')),self.root/'restored.sqlite3')
  try:s.verify();self.assertEqual(len(s.experiences()),1)
  finally:s.close()
 def test_deterministic_complete_offline_demonstrator(self):
  report,e=demonstrate(self.root/'demo');self.assertEqual(report['updates'],22);self.assertEqual(report['hardware_operations'],0)
  decisions=[s['decision']['decision'] for s in report['steps'] if 'decision' in s];self.assertEqual(decisions,['REJECT','OVERRIDE','ACCEPT'])
  self.assertEqual(report['steps'][-1]['after'],1);self.assertEqual(e.switch,None)

 def test_learner_cannot_manufacture_supervisor_evidence(self):
  e=self.engine()
  for c in range(1,32):e.feed(sample_line(c,c),time.time())
  app=Live(arguments(['--sample','--output',str(self.root)]));app.engine=e;app.started=time.monotonic()-100
  before=app.safety_evidence().evidence_rows
  e.learner.records.extend([dict(e.windows[-1],applied_config=25,session_id='invented'+str(i)) for i in range(20)])
  self.assertEqual(before,app.safety_evidence().evidence_rows)
  with self.assertRaises(TypeError):e.safety_history[0]['received']=0
 def test_control_missing_scope_stops_before_transport(self):
  app=Live(arguments(['--rx-only','--output',str(self.root)]));app.controls=True
  with self.assertRaises(ValueError):app.start()
  self.assertEqual(app.start_count,0);self.assertIsNone(app.serial)
 def test_explicit_exploration_can_propose_unseen_action_after_training(self):
  e=self.engine()
  for c in range(1,62):e.feed(sample_line(c,c),1000+c)
  p=e.learner.propose(context(e.previous,'indoor'),e.last_utc,1,e.features(),(1,25),exploration_due=True)
  self.assertEqual(p['mode'],'RL_EXPLORATION_PROPOSAL');self.assertEqual(p['selected'],25)
 def test_scope_expiry_emits_no_set_and_requests_shutdown(self):
  app=Live(arguments(['--sample','--output',str(self.root)]));app.engine=self.engine();app.controls=True
  app.tick();self.assertTrue(app.stop_event.is_set());self.assertEqual(app.writes,0)

if __name__=='__main__':unittest.main()
