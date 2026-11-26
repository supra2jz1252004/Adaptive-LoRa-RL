"""Replay actual STATUS bytes through the production worker, snapshot and page script."""
import json, shutil, subprocess, tempfile, time, unittest, zlib
from pathlib import Path
from Application.Final.portable import PortableEngine, parse
from Application.Final.portable_live import Live, arguments, sample_line

ROOT=Path(__file__).resolve().parents[2]
STATUS_LINES=(
 b'P2,48,746ccfcd2733057a,STATUS,PORTABLE_V2,RX,0,1,66e48d9a\r\n',
 b'P2,49,746ccfcd2733057a,STATUS,PORTABLE_V2,RX,0,1,4cccb5f8\r\n',
 b'P2,50,746ccfcd2733057a,STATUS,PORTABLE_V2,RX,0,1,4f426087\r\n',
)

class PortableStatusTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
  self.engine=PortableEngine(self.root,'offline-status-regression',sample=True)
  self.app=Live(arguments(['--rx-only','--rx','COM3','--output',str(self.root)]))
  self.app.engine=self.engine;self.app.phase='CONNECTED';self.app.started=time.monotonic()
 def tearDown(self):
  if not self.engine.closed:self.engine.close()
  self.tmp.cleanup()
 def feed_status(self):
  raw=b''.join(STATUS_LINES)
  for i in range(0,len(raw),7):self.engine.feed_chunk(raw[i:i+7],time.time())
 def page(self,state=None):
  node=shutil.which('node')
  if not node:
   candidate=Path(r'C:\Program Files\nodejs\node.exe')
   if candidate.exists():node=str(candidate)
  if not node:self.skipTest('Node.js required to execute the actual dashboard script')
  result=subprocess.run([node,str(ROOT/'Tests/Unit/portable_status_page.cjs'),str(ROOT/'Application/Final/static/portable_live.html')],input=json.dumps(state or self.app.snapshot()),text=True,capture_output=True,timeout=10)
  self.assertEqual(result.returncode,0,result.stderr)
  page=json.loads(result.stdout);self.assertNotIn('Dashboard error:',page['feedback']);self.assertEqual(page['requests'],['/state']);return page
 def test_actual_status_crc_framing_and_snapshot(self):
  for line in STATUS_LINES:
   body,crc=line.rstrip(b'\r\n').rsplit(b',',1)
   self.assertEqual(f'{zlib.crc32(body):08x}',crc.decode())
   for ending in (b'\n',b'\r\n'):self.assertFalse(parse(line.rstrip(b'\r\n')+ending)['armed'])
  self.feed_status();s=self.app.snapshot()
  self.assertEqual((s['status']['serial_seq'],s['status']['config'],s['status']['rx_boot']),(50,1,'746ccfcd2733057a'))
  self.assertIsNone(s['latest']);self.assertIsNone(s['pdr']);self.assertEqual((s['received_records'],s['inferred_attempts'],s['updates'],s['serial_writes']),(0,0,0,0))
 def test_corrupt_status_cannot_display_received(self):
  bad=STATUS_LINES[0].replace(b'66e48d9a',b'66e48d9b')
  with self.assertRaisesRegex(ValueError,'checksum'):parse(bad)
  self.engine.feed_chunk(bad,time.time());page=self.page()
  self.assertIsNone(self.engine.status);self.assertIn('Waiting for PORTABLE_V2 RX status',page['feedback']);self.assertEqual(page['config'],'Unknown')
 def test_status_only_page_reports_receiver_without_claiming_rf(self):
  self.feed_status();page=self.page()
  self.assertIn('RX STATUS received: DISARMED',page['feedback']);self.assertIn('config #1',page['feedback'])
  self.assertNotIn('Waiting for PORTABLE_V2 RX status',page['feedback']);self.assertIn('Waiting for DATA',page['feedback'])
  self.assertIn('#1',page['config']);self.assertIn('RX STATUS only',page['config'])
  self.assertIn('No verified PHY report',page['sync']);self.assertEqual(page['packet'],'No DATA received')
  self.assertEqual(page['actual-applied'],'Unknown');self.assertEqual(page['writes'],'Serial writes: 0')
 def test_no_status_page_still_waits(self):
  page=self.page();self.assertIn('Waiting for PORTABLE_V2 RX status',page['feedback']);self.assertEqual(page['config'],'Unknown')
 def test_data_branch_keeps_packet_config_and_signal(self):
  self.feed_status();self.engine.feed_chunk(sample_line(51,1,rxboot=int('746ccfcd2733057a',16)),time.time())
  page=self.page();self.assertIn('Offline packet timestamps',page['feedback']);self.assertNotIn('RX STATUS only',page['config'])
  self.assertIn('Register readback matches',page['sync']);self.assertIn('-77 dBm',page['signal'])
 def test_closed_session_and_errors_are_not_hidden(self):
  self.feed_status();self.app.phase='CLOSED';self.engine.close();page=self.page()
  self.assertEqual(page['phase'],'CLOSED');self.assertIn('RX STATUS received',page['feedback'])
  self.app.error='USB disconnected';self.assertEqual(self.page()['feedback'],'USB disconnected')
 def test_real_worker_fragmented_status_has_one_mock_open_and_zero_writes(self):
  chunks=[b''.join(STATUS_LINES)[i:i+7] for i in range(0,sum(map(len,STATUS_LINES)),7)]
  class Fake:
   opens=closes=writes=0
   def __init__(self,**kw):self.kw=kw
   def open(self):Fake.opens+=1
   def read(self,n):
    if chunks:return chunks.pop(0)
    app.stop_event.set();return b''
   def write(self,data):Fake.writes+=1;raise AssertionError('Read-only means zero writes')
   def close(self):Fake.closes+=1
  app=Live(arguments(['--rx-only','--rx','COM3','--output',str(self.root/'worker')]),Fake)
  app.start();app.thread.join(5)
  self.assertFalse(app.thread.is_alive());s=app.snapshot()
  self.assertEqual((Fake.opens,Fake.closes,Fake.writes),(1,1,0));self.assertIsNone(s['error'])
  self.assertEqual(s['status']['serial_seq'],50);self.assertEqual(s['updates'],0)
  self.assertIn('RX STATUS received: DISARMED',self.page(s)['feedback'])
 def test_six_packets_show_open_progress_without_inventing_updates(self):
  for count in range(1,7):self.engine.feed(sample_line(count,count),time.time())
  s=self.app.snapshot();p=s['learning_progress']
  self.assertEqual((p['counter_steps'],p['counter_steps_to_close'],p['closing_counter']),(5,5,11))
  self.assertEqual((s['updates'],s['inferred_attempts']),(0,0));self.assertIsNone(s['pdr'])
  self.assertIn('5/10 counter steps; awaiting closing counter 11',self.page(s)['learning'])
  for count in range(7,12):self.engine.feed(sample_line(count,count),time.time())
  s=self.app.snapshot();self.assertEqual((s['updates'],s['inferred_attempts']),(1,10))
  self.assertEqual(s['learning_progress']['counter_steps'],0)
  self.engine.close();self.assertIsNone(self.app.snapshot()['learning_progress'])
 def test_open_progress_resets_after_a_serial_gap(self):
  for count in range(1,7):self.engine.feed(sample_line(count,count),time.time())
  self.engine.feed(sample_line(9,7),time.time())
  s=self.app.snapshot();self.assertEqual(s['updates'],0)
  self.assertEqual(s['learning_progress']['counter_steps'],0)
  self.assertEqual(s['learning_progress']['closing_counter'],17)
 def test_waiting_label_uses_selected_firmware_profile(self):
  s=self.app.snapshot();s['profile']='PORTABLE_V2_FULL72'
  self.assertIn('Waiting for PORTABLE_V2_FULL72 RX status',self.page(s)['feedback'])
 def test_observed_e0_flood_stops_with_one_open_no_writes_or_retry(self):
  # Exact repeated bytes observed on COM8 on 20 October; no synthetic packet outcomes.
  class Fake:
   opens=closes=reads=writes=0
   def __init__(self,**kw):pass
   def open(self):Fake.opens+=1
   def read(self,n):Fake.reads+=1;return b'e0\r\n'*1024
   def write(self,data):Fake.writes+=1;raise AssertionError('No writes permitted')
   def close(self):Fake.closes+=1
  app=Live(arguments(['--rx-only','--rx','COM8','--output',str(self.root/'flood')]),Fake)
  app.start();app.thread.join(8)
  self.assertFalse(app.thread.is_alive());s=app.snapshot()
  self.assertEqual((Fake.opens,Fake.closes,Fake.writes,Fake.reads),(1,1,0,17))
  self.assertIn('64 KiB without valid RX STATUS',s['error'])
  self.assertIsNone(s['status']);self.assertEqual((s['updates'],s['received_records']),(0,0))

if __name__=='__main__':unittest.main()
