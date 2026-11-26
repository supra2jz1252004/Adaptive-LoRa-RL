"""DEMO8 acceptance with the production learner, supervisor and serial worker."""
import dataclasses,json,subprocess,tempfile,unittest,zlib
from pathlib import Path
from unittest.mock import patch
from Application.Final import DEMO8_LIVE,DEMO8_SAMPLE,PORTABLE
from Application.Final.portable import PortableEngine,parse,catalog
from Application.Final.portable_live import Live,arguments,sample_line
from Application.Final.profiles import BASE,FULL,DEMO8,catalog_ids,config_by_id
from Application.Final.safety_supervisor import Scope,load_scope
from Application.Final.learning import reward_value
from Application.Final.store import ExperienceStore
from Application.Final.timing import interval_seconds
from Application.Final.commissioning import CommissioningRun
from Tests.Unit.test_portable_autonomous import Clock

ROOT=Path(__file__).resolve().parents[2]

class DemoRadio:
    def __init__(self,clock,fault=None):
        self.clock=clock;self.fault=fault;self.buffer=bytearray();self.commands=[];self.decisions=[]
        self.opens=self.closes=self.seq=self.count=self.txn=0
        self.config=self.epoch=1;self.armed=self.pending=False;self.next_data=24;self.app=None;self.stop_at=None;self.weak_link=True
        self.weak_period=(1700,2700);self.strong_snr=28
    def factory(self,**kwargs):
        assert kwargs['baudrate']==115200 and kwargs['port'] is None
        return self
    def open(self):
        assert self.port=='MOCK_DEMO8' and not self.dtr and not self.rts
        self.opens+=1;assert self.opens==1
    def close(self):self.closes+=1
    def emit(self,body=None):
        self.seq+=1
        cfg=1 if self.txn and self.fault=='wrong_config' else self.config
        raw=sample_line(self.seq,self.count,cfg,self.epoch,self.txn,body=body,gps=True,profile=DEMO8)
        if body is None:
            fields=raw.decode().strip().split(',')[:-1]
            fields[-2:]=['-115','-20'] if self.weak_link and self.weak_period[0]<=self.clock.elapsed<self.weak_period[1] else ['-77',str(self.strong_snr)]
            if self.txn and self.fault=='bad_registers':fields[-3]='81'+fields[-3][2:]
            data=','.join(fields).encode();crc=zlib.crc32(data)
            if self.txn and self.fault=='corrupt_packet':crc^=1
            raw=data+f',{crc:08x}\n'.encode()
        self.buffer.extend(raw)
    @property
    def in_waiting(self):
        e=self.app.engine
        if e.switch and e.switch['state']=='VERIFYING':
            assert e.verified_config==self.decisions[-1]['source'], 'Target applied before verification'
        if not self.buffer:
            self.clock.elapsed+=6
            if self.stop_at and self.clock.elapsed>=self.stop_at:self.app.stop_event.set()
            if self.app.commission and not self.app.adaptive and len(self.app.ledger.verified_ids())>=2:self.app.stop_event.set()
            if self.pending:
                if self.fault!='missing_sync':self.emit(f'EVENT,SYNCED,{self.txn},{self.config}')
                self.pending=False
            self.emit(f'STATUS,{DEMO8},RX,{int(self.armed)},{self.config}')
            # Portable TX is independently locally activated; disarmed RX still
            # receives its packets for the production pre-ARM register check.
            if self.clock.elapsed>=self.next_data and self.fault!='no_data':
                self.next_data=self.clock.elapsed+interval_seconds(DEMO8,self.config)
                self.count+=1
                if not (self.txn and self.fault=='link_loss'):self.emit()
        return min(97,len(self.buffer))
    def read(self,n):
        assert 0<n<=512
        data=bytes(self.buffer[:n]);del self.buffer[:n];return data
    def write(self,data):
        command=data.decode().strip();self.commands.append(command)
        if command.startswith('ARM,P2,'):assert not self.armed;self.armed=True
        elif command.startswith('SET,'):
            _,target,txn=command.split(',');target=int(target);txn=int(txn)
            decision=next(e['safety'] for e in reversed(self.app.engine.events) if e['event']=='APPLIED_REQUEST')
            assert target in catalog_ids(DEMO8) and decision['target']==target
            assert decision['decision'] in ('ACCEPT','OVERRIDE')
            self.decisions.append(dict(time=self.clock.elapsed,source=self.config,target=target,
                rl=self.app.hybrid['rl']['selected'],decision=decision,updates=len(self.app.engine.learner.records)))
            self.config,self.txn=target,txn;self.count=0;self.epoch+=1;self.pending=True
            self.next_data=self.clock.elapsed+interval_seconds(DEMO8,target)
            if self.fault=='short_write':return len(data)-1
        elif command=='DISARM':self.armed=False
        else:raise AssertionError(command)
        return len(data)

class Demo8Acceptance(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='demo8-synthetic-');self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
    def run_worker(self,fault=None,valid=True,commission=False,stop_at=None,weak_period=None,strong_snr=28):
        clock=Clock();radio=DemoRadio(clock,fault)
        if weak_period is not None:radio.weak_period=weak_period
        radio.strong_snr=strong_snr
        args=arguments(['--sample','--firmware-profile',DEMO8,'--rx','MOCK_DEMO8',
            '--seconds','3600','--max-switches','4','--output',str(self.root)])
        args.auto=args.explore=not commission
        app=Live(args,serial_factory=radio.factory)
        app.engine=PortableEngine(self.root,'synthetic_walk',sample=True,profile=DEMO8)
        self.addCleanup(app.engine.close);app.engine.learner.phy_transfer=True
        app.controls=True;app.base_functional=catalog_ids(DEMO8)
        app.scope=Scope(domain='SYNTHETIC',qualified=app.allowed,operator_allowed=app.allowed,
            functionally_tested=app.allowed,rf_verified=valid,expires=clock.time()+10000,
            reference='SYNTHETIC_FIXTURE_NOT_RF_AUTHORITY',firmware_profile=DEMO8)
        if commission:
            app.base_functional=()
            app.scope=dataclasses.replace(app.scope,functionally_tested=(),commissioning_allowed=app.allowed,
                commissioning_reference='SYNTHETIC_COMMISSION_ONLY')
            app.commission=CommissioningRun(app.ledger,app.allowed)
        radio.stop_at=stop_at
        radio.app=app;app.started=clock.monotonic()
        with patch('serial.Serial',side_effect=AssertionError('No USB access')), \
             patch('Application.Final.portable_live.time.time',clock.time), \
             patch('Application.Final.portable_live.time.monotonic',clock.monotonic), \
             patch('Application.Final.portable_live.secrets.randbelow',side_effect=range(100,104)):
            app.run();snapshot=app.snapshot()
        self.assertEqual((radio.opens,radio.closes),(1,1))
        self.assertEqual(app.engine.domain,DEMO8_SAMPLE)
        self.assertEqual(len(snapshot['hybrid']['rl']['ranking']),8)
        self.assertFalse(list(self.root.rglob('live')))
        return app,radio,snapshot
    def test_a_b_c_d_f_automatic_walk_and_persistent_multi_action_learning(self):
        # The old long weak segment exhausts all four switches with the already
        # implemented protective path. Return earlier to exercise recovery
        # within the unchanged cap; supply sufficient headroom for direct #1.
        app,radio,state=self.run_worker(weak_period=(1900,2150),strong_snr=44)
        self.assertIsNone(app.error)
        receipts=[e for e in app.engine.events if e['event']=='SWITCH_VERIFIED']
        requests=[e for e in app.engine.events if e['event']=='APPLIED_REQUEST']
        self.assertGreaterEqual(len(receipts),3)
        self.assertEqual(len(receipts),len(radio.decisions))
        self.assertTrue(all(e['automatic'] for e in requests))
        self.assertTrue(all(e['evidence']['state']=='VERIFIED_SYNTHETIC_ONLY' for e in receipts))
        self.assertTrue(all(len(e['evidence']['packets'])==3 for e in receipts))
        # A: startup is already efficient; do not force a switch just for show.
        self.assertGreaterEqual(radio.decisions[0]['time'],6*10*interval_seconds(DEMO8,1))
        weak=[d for d in radio.decisions if 1900<=d['time']<2150]
        self.assertTrue(weak)
        for d in weak:
            a,b=config_by_id(d['source'],DEMO8),config_by_id(d['target'],DEMO8)
            self.assertGreaterEqual(b.sf,a.sf);self.assertGreaterEqual(b.tx_power_dbm,a.tx_power_dbm)
        recovered=[d for d in radio.decisions if d['time']>=2150]
        self.assertTrue(recovered)
        self.assertEqual(recovered[-1]['target'],1)
        self.assertEqual(recovered[-1]['decision']['mode'],'EFFICIENCY_LINK_RECOVERY')
        self.assertLessEqual(len(radio.decisions),4)
        self.assertIn('ACCEPT',{d['decision']['decision'] for d in radio.decisions})
        self.assertIn('OVERRIDE',{d['decision']['decision'] for d in radio.decisions})
        records=app.engine.learner.records
        self.assertGreaterEqual(len({r['applied_config'] for r in records}),3)
        for request,receipt in zip(requests,receipts):
            events=app.engine.events
            self.assertFalse(any(e['event']=='LEARNING_UPDATE' for e in events[events.index(request):events.index(receipt)+1]))
        self.assertTrue(all(r['recommended_config'] is None and r['domain']==DEMO8_SAMPLE for r in records))
        reloaded=PortableEngine(self.root,'synthetic_walk',sample=True,profile=DEMO8)
        try:self.assertEqual(list(reloaded.learner.records),list(records))
        finally:reloaded.close()
        self.assertEqual(state['set_commands_sent'],len(receipts))
        node=subprocess.run(['C:/Program Files/nodejs/node.exe',str(ROOT/'Tests/Unit/portable_status_page.cjs'),
            str(ROOT/'Application/Final/static/portable_live.html')],input=json.dumps(state),text=True,capture_output=True,timeout=10)
        self.assertEqual(node.returncode,0,node.stderr)
        page=json.loads(node.stdout);self.assertFalse(page['feedback'].startswith('Dashboard error'),page['feedback'])
        self.assertEqual(page['catalog-count'],'8' if isinstance(page['catalog-count'],str) else 8)
        self.assertIn('DEMO8',page['catalog-title'])
        print('\nDEMO8 SYNTHETIC PROOF '+json.dumps(dict(path=[1]+[d['target'] for d in radio.decisions],
            decisions=[d['decision']['decision'] for d in radio.decisions],verified_mock_switches=len(receipts),
            persisted_updates=len(records),physical_operations=0)))
    def test_e_failure_never_learns_unverified_target_or_retries(self):
        for fault in ('missing_sync','wrong_config','bad_registers','corrupt_packet','link_loss','short_write'):
            with self.subTest(fault=fault):
                # Separate evidence stores for each independent synthetic fault.
                old=self.root;self.root=old/fault
                try:app,radio,state=self.run_worker(fault=fault)
                finally:self.root=old
                self.assertEqual(app.phase,'STOPPED_ON_ERROR')
                self.assertEqual(len(radio.decisions),1)
                self.assertFalse(any(e['event']=='SWITCH_VERIFIED' for e in app.engine.events))
                self.assertEqual(len(app.engine.learner.records),radio.decisions[0]['updates'])
                self.assertEqual({r['applied_config'] for r in app.engine.learner.records},{1})
                self.assertEqual(state['verified_applied_config'],1)
                self.assertEqual(state['set_commands_sent'],0 if fault=='short_write' else 1)
    def test_eight_mappings_crc_registers_and_full72_separation(self):
        self.assertEqual([(c['sf'],c['tx_power_dbm'],c['bandwidth_khz'],c['coding_rate_denominator']) for c in catalog(DEMO8)],
            [(sf,p,125,5) for sf in range(7,11) for p in (2,6)])
        for i in catalog_ids(DEMO8):
            raw=sample_line(i,1,i,profile=DEMO8)
            self.assertTrue(parse(raw,DEMO8)['phy_ok'])
            with self.assertRaises(ValueError):parse(raw,FULL)
        with self.assertRaises(ValueError):parse(sample_line(1,1,profile=FULL),DEMO8)
        self.assertEqual(config_by_id(1,FULL).tx_power_dbm,10)
        self.assertEqual(len(catalog(FULL)),72)
        self.assertGreater(reward_value(1,.9,1,profile=DEMO8),reward_value(1,.9,2,profile=DEMO8))
        self.assertGreater(reward_value(1,.9,1,profile=DEMO8),reward_value(.8,.9,1,profile=DEMO8))
    def test_automatic_commissioning_uses_actual_saved_passes(self):
        app,radio,state=self.run_worker(commission=True)
        self.assertIsNone(app.error)
        self.assertEqual(app.base_functional,())
        self.assertEqual(app.ledger.verified_ids(),(1,2))
        self.assertEqual(len(radio.decisions),1)
        self.assertEqual(radio.decisions[0]['target'],2)
        self.assertTrue(all(r['domain']=='SYNTHETIC' for r in app.ledger.rows))
        self.assertEqual(state['operating']['selectable'],[1,2])
    def test_stop_ends_worker_without_followup_set(self):
        app,radio,state=self.run_worker(stop_at=300)
        self.assertIsNone(app.error)
        self.assertEqual(radio.commands,['ARM,P2,3600','DISARM'])
        self.assertEqual(state['set_commands_sent'],0)
    def test_windows_launcher_offline_sample_uses_demo8_only(self):
        launcher=ROOT/'Start_Adaptive_LoRa_DEMO8.bat'
        command=f'cmd.exe /d /s /c ""{launcher}" --sample --exit-after-sample --output "{self.root}""'
        result=subprocess.run(command,text=True,capture_output=True,timeout=30,cwd=ROOT)
        self.assertEqual(result.returncode,0,result.stderr)
        reports=list((self.root/DEMO8/'samples/sessions').glob('*/result.json'))
        self.assertEqual(len(reports),1)
        state=json.loads(reports[0].read_text())
        self.assertEqual(state['profile'],DEMO8);self.assertTrue(state['synthetic'])
        self.assertEqual(len(state['catalog']),8)
        self.assertFalse(list(self.root.rglob('live')))
    def test_demo8_does_not_call_qualification_gate_and_preserves_domains(self):
        with patch.object(Scope,'valid',side_effect=AssertionError('DEMO8 must not inspect RF paperwork')):
            app,radio,state=self.run_worker(valid=False)
        self.assertIsNone(app.error)
        self.assertTrue(radio.decisions)
        self.assertGreater(state['updates'],0)
        db=ExperienceStore(self.root/'cross-domain.sqlite3',PORTABLE);db.close()
        with self.assertRaisesRegex(ValueError,'incompatible'):ExperienceStore(self.root/'cross-domain.sqlite3',DEMO8_LIVE)

if __name__=='__main__':unittest.main(verbosity=2)
