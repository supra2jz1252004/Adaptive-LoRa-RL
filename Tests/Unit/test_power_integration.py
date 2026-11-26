import dataclasses,json,struct,tempfile,time,unittest,zlib
from pathlib import Path
from unittest.mock import patch
from Application.Final.profiles import BASE,POWER,firmware_ids,PROFILES
from Application.Final.portable import PortableEngine,parse,catalog
from Application.Final.portable_live import Live,arguments,sample_line
from Application.Final.safety_supervisor import load_scope,Scope,evaluate
from Application.Final.commissioning import plan,CommissioningRun
from Tests.Unit import test_portable16 as fixtures

def line(seq,count=0,cfg=1,body=None,epoch=1,txn=0):
    if body is not None:return sample_line(seq,count,body=body.replace(BASE,POWER))
    raw=sample_line(seq,count,cfg,epoch,txn);parts=raw.decode().strip().split(',')
    frame=bytearray.fromhex(parts[4]);struct.pack_into('<I',frame,4,PROFILES[POWER][1]);struct.pack_into('<I',frame,56,zlib.crc32(frame[:56]));parts[4]=frame.hex()
    text=','.join(parts[:-1]).encode();return text+f',{zlib.crc32(text):08x}\n'.encode()

class PowerIntegration(unittest.TestCase):
 def setUp(self):
    self.f=fixtures.Portable16Tests();self.f.setUp();self.now=time.time()
 def tearDown(self):self.f.tearDown()
 def scope_file(self):
    d=dict(version='RF_SCOPE_1',domain='LIVE',verified=True,frequency_hz=433920000,erp_upper_dbm=9,duty_cycle_upper_fraction=.05,expires_utc=self.now+3000,antenna_check_utc=self.now,equipment_reference='UNIT_TEST_ONLY',antenna_feed_reference='UNIT_TEST_ONLY',qualification_reference='UNIT_TEST_ONLY',firmware_reference='UNIT_TEST_BINARY',firmware_profile=POWER,qualified_ids=list(firmware_ids(POWER)),functionally_tested_ids=[],commissioning_ids=list(firmware_ids(POWER)),commissioning_reference='UNIT_TEST_ONLY',power_erp_upper_dbm={'10':2,'14':6,'17':9})
    p=self.f.root/'unit-scope.json';p.write_text(json.dumps(d));return p,d
 def test_profile_preserves_base_16_and_power_has_48_original_ids(self):
    self.assertEqual(len(firmware_ids()),16);self.assertEqual(firmware_ids(POWER),tuple(range(1,49)))
    self.assertEqual(sum(r['software_eligible'] for r in catalog(POWER)),48)
    self.assertEqual(sum(r['software_eligible'] for r in catalog()),16)
 def test_crc_valid_mixed_profile_status_and_rf_frames_rejected(self):
    raw=line(1,body='STATUS,PORTABLE_V2,RX,0,1');self.assertEqual(parse(raw,POWER)['profile'],POWER)
    with self.assertRaises(ValueError):parse(raw)
    with self.assertRaises(ValueError):parse(sample_line(1,0,body='STATUS,PORTABLE_V2,RX,0,1'),POWER)
    for cfg in range(1,49):
        raw=line(cfg,1,cfg);self.assertTrue(parse(raw,POWER)['phy_ok'])
        with self.assertRaises(ValueError):parse(raw)
    with self.assertRaises(ValueError):parse(sample_line(1,1),POWER)
 def test_power_scope_needs_each_setting_bound_and_correct_firmware(self):
    p,d=self.scope_file();s=load_scope(p,firmware_ids(POWER),self.now,POWER);self.assertEqual(s.functionally_tested,())
    with self.assertRaisesRegex(ValueError,'profile'):load_scope(p,(1,25),self.now)
    for bad in ({'10':2,'14':6},{'10':2,'14':6,'17':11},{'10':2,'14':6,'17':True}):
        d['power_erp_upper_dbm']=bad;p.write_text(json.dumps(d))
        with self.assertRaisesRegex(ValueError,'each enabled power'):load_scope(p,firmware_ids(POWER),self.now,POWER)
 def test_unqualified_candidate_never_borrows_historical_base_passes(self):
    a=Live(arguments(['--rx-only','--firmware-profile',POWER,'--output',str(self.f.root)]))
    self.assertEqual(a.selectable(),());self.assertEqual(a.scope.functionally_tested,());self.assertEqual(len(a.envelope),48)
 def test_power_counts_persist_in_separate_store(self):
    e=PortableEngine(self.f.root,'bench',sample=True,profile=POWER);self.f.engines.append(e)
    for i in range(1,12):e.feed(line(i,i,2),self.now+i)
    self.assertEqual(len(e.learner.records),1);self.assertEqual(e.learner.records[0]['applied_config'],2)
    self.assertIn(POWER,str(e.folder));e.close()
    again=PortableEngine(self.f.root,'bench',sample=True,profile=POWER);self.f.engines.append(again)
    self.assertEqual(len(again.learner.records),1)
    base=PortableEngine(self.f.root,'bench',sample=True);self.f.engines.append(base);self.assertEqual(base.learner.records,[])
 def test_power_reduction_gets_independent_degrading_link_rejection(self):
    a=self.f.app();scope=dataclasses.replace(a.scope,firmware_profile=POWER,qualified=firmware_ids(POWER),operator_allowed=firmware_ids(POWER),functionally_tested=firmware_ids(POWER))
    e=dataclasses.replace(a.safety_evidence(),current=3,rx_config=3,status_config=3,pdr=.8,snr_margin=2,dwell=6,exploration=True)
    d=evaluate(1,'RL_EXPLORATION_PROPOSAL',e,scope)
    self.assertEqual(d.decision,'REJECT');self.assertIn('NO_ROBUSTNESS_REDUCTION_ON_DEGRADING_LINK',d.reasons)
 def test_real_host_power_commission_path_isolated_synthetic(self):
    a=self.f.app();a.profile=POWER;a.envelope=firmware_ids(POWER);a.allowed=a.envelope
    a.scope=dataclasses.replace(a.scope,firmware_profile=POWER,qualified=a.envelope,operator_allowed=a.envelope,commissioning_allowed=a.envelope)
    a.engine=PortableEngine(self.f.root/'candidate','corridor',sample=True,profile=POWER);self.f.engines.append(a.engine)
    a.commission=CommissioningRun(a.ledger,a.envelope);seq=1
    a.engine.feed(line(seq,body='STATUS,PORTABLE_V2,RX,1,1'),self.now)
    for count in range(1,32):seq+=1;a.engine.feed(line(seq,count),self.now-372+count*12)
    seq+=1;a.engine.feed(line(seq,body='STATUS,PORTABLE_V2,RX,1,1'),self.now)
    a.commission_tick();self.assertEqual(a.engine.switch['target'],2);self.assertTrue(a.serial.commands[0].startswith(b'SET,2,'))
    txn=a.engine.switch['txn'];seq+=1;a.engine.feed(line(seq,body=f'EVENT,SYNCED,{txn},2'),self.now)
    for count in range(1,15):seq+=1;a.engine.feed(line(seq,count,2,epoch=2,txn=txn),self.now)
    seq+=1;a.engine.feed(line(seq,body='STATUS,PORTABLE_V2,RX,1,2'),self.now);a.commission_tick()
    self.assertEqual(a.ledger.latest()[2]['result'],'PASS');self.assertEqual(a.ledger.latest()[2]['firmware_profile'],POWER)
    self.assertIn(2,a.selectable());self.assertEqual(a.snapshot()['operating']['envelope_count'],48)
    a.commission=None;a.args.explore=True;a.engine=PortableEngine(self.f.root/'candidate-next','corridor',sample=True,profile=POWER);self.f.engines.append(a.engine)
    seq=1;a.engine.feed(line(seq,body='STATUS,PORTABLE_V2,RX,1,1'),self.now)
    for count in range(1,62):seq+=1;a.engine.feed(line(seq,count),self.now)
    seq+=1;a.engine.feed(line(seq,body='STATUS,PORTABLE_V2,RX,1,1'),self.now)
    a.allowed=(1,2);a.scope=dataclasses.replace(a.scope,operator_allowed=(1,2))
    proposal=a.decision_pipeline();self.assertEqual(proposal['rl']['selected'],2);self.assertEqual(proposal['supervisor']['decision'],'ACCEPT')
    a.request_switch(2,automatic=True);self.assertTrue(a.serial.commands[-1].startswith(b'SET,2,'))

 def test_competing_manual_switch_never_replaces_commissioning(self):
    a=self.f.app();a.commission_tick();txn=a.engine.switch['txn']
    with self.assertRaisesRegex(ValueError,'Commissioning owns'):a.request_switch(25)
    self.assertEqual(a.engine.switch['txn'],txn);self.assertEqual(len(a.serial.commands),1)
 def test_replaced_transaction_can_never_pass(self):
    a=self.f.app();a.commission_tick();a.engine.switch['txn']+=1;a.commission_tick()
    self.assertEqual(a.ledger.latest()[4]['result'],'FAIL');self.assertEqual(a.ledger.latest()[4]['reason'],'COMMISSIONING_TRANSACTION_REPLACED')
 def test_older_consumed_retry_reference_cannot_be_recycled(self):
    a=self.f.app()
    for ref in ('review-001','review-002'):a.ledger.append(config=4,result='FAIL',retry_reference=ref)
    a.scope=dataclasses.replace(a.scope,commissioning_retry=(4,),retry_reference='review-001')
    self.assertFalse(next(r for r in plan(a.scope,a.ledger,a.allowed,self.now) if r['config']==4)['eligible'])
 def test_missing_receiver_identity_stops_without_any_write(self):
    a=self.f.app();a.engine.status=None;a.controls=False;a.tick()
    self.assertTrue(a.stop_event.is_set());self.assertIn('12 seconds',a.error);self.assertEqual(a.serial.commands,[])
 def test_stop_prevents_late_http_switch(self):
    a=self.f.app();a.commission=None;a.stop_event.set()
    with self.assertRaisesRegex(ValueError,'stopping'):a.request_switch(25)
    self.assertEqual(a.serial.commands,[])
 def test_scope_command_profile_mismatch_is_before_serial(self):
    p,d=self.scope_file()
    with patch('serial.Serial',side_effect=AssertionError('no ports')):
        with self.assertRaises(SystemExit):arguments(['--rx-only','--field','--seconds','1500','--rf-scope','UNIT_TEST_ONLY','--qualification-file',str(p)])

 def test_silent_receiver_closes_and_reports_error_with_zero_writes(self):
    a=self.f.app();a.engine.status=None;a.controls=False;a.commission=None;a.started=time.monotonic()-13
    class Silent:
        def __init__(self,**kw):self.closes=0
        def open(self):pass
        def read(self,n):return b''
        def write(self,data):raise AssertionError('No write')
        def close(self):self.closes+=1
    port=Silent();a.factory=lambda **kw:port;a.run()
    self.assertEqual(a.phase,'STOPPED_ON_ERROR');self.assertEqual(a.writes,0);self.assertEqual(port.closes,1)
 def test_synthetic_dashboard_labels_time_and_candidate_dimensions(self):
    import subprocess
    a=self.f.app();a.profile=POWER;a.envelope=firmware_ids(POWER);a.allowed=a.envelope
    state=a.snapshot()
    root=Path(__file__).resolve().parents[2]
    r=subprocess.run(['C:/Program Files/nodejs/node.exe',str(root/'Tests/Unit/portable_status_page.cjs'),str(root/'Application/Final/static/portable_live.html')],input=json.dumps(state),capture_output=True,text=True,encoding='utf-8',timeout=5)
    self.assertEqual(r.returncode,0,r.stderr);page=json.loads(r.stdout)
    self.assertEqual(str(page['firmware-count']),'48');self.assertIn('10/14/17',page['physical-dimensions']);self.assertIn('Offline packet timestamps',page['feedback'])

if __name__=='__main__':unittest.main()
