import hashlib,json,tempfile,time,unittest,zlib,struct
from pathlib import Path
from Application.Final.portable import PortableEngine,parse,catalog,decode_frame,WIRE,registers_ok
from Application.Final.portable_live import Live,arguments,sample_line,run_sample
from Application.Final.learning import Learner,Parameters
from Application.Final.safety_supervisor import Scope
from Application.Final.store import ExperienceStore
from Application.Final import PORTABLE,PORTABLE_SAMPLE
from Application.Configuration_Control.catalog import by_id

class PortableTests(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.engines=[]
 def tearDown(self):
  for e in self.engines:
   if not e.closed:e.close()
  self.tmp.cleanup()
 def engine(self,**kw):
  e=PortableEngine(self.root,**kw);self.engines.append(e);return e
 def test_all_72_original_ids_registers_and_airtime(self):
  rows=catalog();self.assertEqual(len(rows),72);self.assertEqual(sum(r['software_eligible'] for r in rows),16)
  for id in range(1,73):
   c=by_id(id);self.assertEqual(id,1+12*(c.sf-7)+6*(c.bandwidth_khz==250)+3*(c.coding_rate_denominator==7)+(10,14,17).index(c.tx_power_dbm))
   t=parse(sample_line(id,1,id));self.assertTrue(t['phy_ok']);self.assertEqual(t['frame']['config'],id)
   self.assertGreater(rows[id-1]['airtime_60_bytes_ms'],0)
  self.assertTrue(rows[48]['ldro']);self.assertFalse(rows[54]['ldro']);self.assertTrue(rows[66]['ldro'])
 def test_crc_corruption_is_rejected(self):
  raw=bytearray(sample_line(1,1));raw[15]^=1
  with self.assertRaises(ValueError):parse(bytes(raw))
 def test_no_fix_not_fake_coordinates(self):
  f=parse(sample_line(1,1))['frame'];self.assertFalse(f['gps_valid']);self.assertIsNone(f['latitude'])
  f=parse(sample_line(2,2,gps=True))['frame'];self.assertTrue(f['gps_valid']);self.assertAlmostEqual(f['latitude'],12.345678)
 def test_blank_fragments_oversized_bounded_evidence(self):
  e=self.engine();line=sample_line(1,1);e.feed_chunk(b'\r\n\nUSB startup\n'+line[:20],1);e.feed_chunk(line[20:],2)
  self.assertEqual(e.received,1)
  raw=b'x'*700+b'\n'+sample_line(2,2);e.feed_chunk(raw,3)
  self.assertLessEqual(len(e.buffer),512);self.assertEqual(e.received,2)
  chunks=[json.loads(x) for x in (e.folder/'serial_chunks.jsonl').read_text().splitlines()];self.assertEqual(bytes.fromhex(chunks[-1]['raw_hex']),raw)
 def test_real_counter_gaps_closed_not_tail_losses(self):
  e=self.engine();s=0
  for c in range(1,12):
   if c==5:continue
   s+=1;e.feed(sample_line(s,c),100+c)
  self.assertEqual(len(e.windows),1);self.assertEqual(e.windows[0]['received'],9);self.assertEqual(e.windows[0]['attempts'],10)
  e.close();self.assertEqual(len(e.windows),1)
 def test_serial_gap_censors_denominator(self):
  e=self.engine()
  for c in range(1,12):e.feed(sample_line(c+(c>=6),c),100+c)
  self.assertEqual(len(e.windows),0);self.assertTrue(any(x['reason']=='RX_REBOOT_OR_SERIAL_GAP' for x in e.censored))
 def test_reboot_censors_and_duplicates_do_not_inflate(self):
  e=self.engine();e.feed(sample_line(1,1),1);e.feed(sample_line(2,1),2);self.assertEqual(e.duplicates,1)
  for c in range(2,7):e.feed(sample_line(c+1,c),c+1)
  e.feed(sample_line(8,1,boot=3),8);self.assertEqual(len(e.windows),0);self.assertTrue(e.censored)
 def test_phy_mismatch_withheld(self):
  raw=sample_line(1,1);body=raw.rsplit(b',',1)[0].replace(b'6c7ae1',b'6c7ae0');raw=body+f',{zlib.crc32(body):08x}\n'.encode()
  e=self.engine();e.feed(raw,1);self.assertFalse(e.latest['phy_ok']);self.assertIsNone(e.anchor)
  regs=bytearray.fromhex(parse(sample_line(1,1))['registers_hex']);regs[0]=0x80;self.assertFalse(registers_ok(1,regs))
 def test_control_scope_blocks_manual_write_without_authority(self):
  a=arguments(['--rx-only','--output',str(self.root)]);live=Live(a);live.engine=self.engine();live.engine.feed(sample_line(1,1),time.time())
  with self.assertRaises(ValueError):live.request_switch(25)
  with self.assertRaises(ValueError):live.write('SET,25,1')
  self.assertEqual(live.writes,0)
 def test_healthy_approved_control_bounded_arm_switch_disarm(self):
  a=arguments(['--rx-only','--seconds','600','--allowed','1,25','--output',str(self.root)])
  live=Live(a);live.engine=self.engine();live.engine.feed(sample_line(1,0,body='STATUS,PORTABLE_V2,RX,0,1'),time.time())
  class Fake:
   def __init__(self):self.commands=[]
   def write(self,data):self.commands.append(data);return len(data)
  fake=Fake();live.factory=Fake;live.serial=fake;live.controls=True;live.scope=Scope('TEST_ONLY','SYNTHETIC',(1,25),(1,25),(1,25),True,time.time()+1200,'In-memory mocked transport fixture only');live.phase='CONNECTED';live.started=time.monotonic()-61;live.tick()
  self.assertEqual(fake.commands,[b'ARM,P2,600\n'])
  live.engine.feed(sample_line(2,0,body='STATUS,PORTABLE_V2,RX,1,1'),time.time());
  for c in range(1,32):live.engine.feed(sample_line(c+2,c),time.time())
  live.tick()
  live.request_switch(25);self.assertTrue(fake.commands[-1].startswith(b'SET,25,'))
  with self.assertRaises(ValueError):live.request_switch(25)
  with self.assertRaises(ValueError):live.request_switch(2)
  self.assertEqual(len(fake.commands),2)
 def test_switch_needs_synced_three_distinct_target_packets(self):
  e=self.engine();e.feed(sample_line(1,1),1);e.begin_switch(25,99,2)
  e.feed(sample_line(2,1,25,2,99),3);self.assertEqual(e.switch['state'],'VERIFYING')
  e.feed(sample_line(3,0,body='EVENT,SYNCED,99,25'),4)
  for n in range(2,5):e.feed(sample_line(n+2,n,25,2,99),n+4)
  self.assertEqual(e.switch['state'],'VERIFIED_FROM_RX_WIRE_AND_REGISTERS');self.assertEqual(len(e.windows),0)
 def test_switch_reboot_never_verified(self):
  e=self.engine();e.feed(sample_line(1,1),1);e.begin_switch(25,99,2);e.feed(sample_line(2,0,body='EVENT,SYNCED,99,25'),3)
  e.feed(sample_line(3,1,25,2,99,boot=3),4);self.assertEqual(e.switch['state'],'FAILED_TX_REBOOT')
 def test_persistence_reload_all72_without_relaxing_confidence(self):
  e=self.engine()
  for c in range(1,62):e.feed(sample_line(c,c),1000+c)
  self.assertEqual(len(e.learner.records),6);e.close();f=self.engine();self.assertEqual(f.initial_updates,6)
  self.assertEqual(f.learner.p,Parameters());self.assertEqual(len(f.learner.actions),72)
  self.assertFalse(any(r['eligible'] for r in f.learner.candidates('UNLABELLED|START',1100,(1,))))
 def test_replay_restores_domain_without_duplicate_training(self):
  e=self.engine(sample=True)
  for c in range(1,12):e.feed(sample_line(c,c),c)
  e.close();checkpoint=next((e.folder/'checkpoints').glob('*.json'));s=ExperienceStore.restore(checkpoint,self.root/'restored.sqlite3')
  try:self.assertEqual(s.domain,PORTABLE_SAMPLE);self.assertEqual(len(s.experiences()),1);l=Learner(s,actions=range(1,73),payload_bytes=60);self.assertFalse(l.update(s.experiences()[0]))
  finally:s.close()
 def test_live_disconnect_one_open_no_writes_no_retry(self):
  class Fake:
   opens=closes=writes=0
   def __init__(self,**kw):self.kw=kw;self.step=0
   def open(self):Fake.opens+=1;assert self.dtr is False and self.rts is False
   def read(self,n):
    self.step+=1
    if self.step==1:return sample_line(1,1)
    raise IOError('simulated USB removal')
   def write(self,data):Fake.writes+=1;raise AssertionError('No write authority')
   def close(self):Fake.closes+=1
  a=arguments(['--rx-only','--rx','COM99','--output',str(self.root)]);live=Live(a,Fake);live.start();live.thread.join(3)
  self.assertFalse(live.thread.is_alive());self.assertEqual((Fake.opens,Fake.closes,Fake.writes),(1,1,0));self.assertEqual(live.snapshot()['phase'],'STOPPED_ON_ERROR')
  live.start(reconnect=True);live.thread.join(3);self.assertEqual(Fake.opens,2);self.assertFalse(live.controls)
 def test_switch_timeout_without_packets(self):
  a=arguments(['--rx-only','--output',str(self.root)]);live=Live(a);live.engine=self.engine();live.engine.feed(sample_line(1,1),1)
  live.engine.begin_switch(25,99,time.time()-151);live.tick();self.assertEqual(live.engine.switch['state'],'FAILED_DEADLINE');self.assertTrue(live.stop_event.is_set())
 def test_offline_sample_never_hardware_verified(self):
  e=run_sample(arguments(['--sample','--output',str(self.root)]));self.assertEqual(e.domain,PORTABLE_SAMPLE)
  self.assertEqual(e.switch['state'],'VERIFIED_SYNTHETIC_ONLY');self.assertGreaterEqual(len(e.learner.records),10)

if __name__=='__main__':unittest.main()
