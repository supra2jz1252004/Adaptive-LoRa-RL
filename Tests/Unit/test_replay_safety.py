"""Regression for the exact saved #25 -> proposed #1 physical replay."""
import contextlib,hashlib,io,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from Application.Final.hybrid_demo import replay_hardware
from Application.Final.portable_live import arguments

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'Runtime/LegacyLive/portable-v2/live/sessions/20261019T132741-b76f75f295'
PRIOR=ROOT/'Runtime/LegacyLive/portable-v2/recorded-replays/replay-20261019T171848-7af82e/replay_report.json'

class RecordedProposalSafetyTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();cls.before={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in SOURCE.rglob('*') if p.is_file()}
  cls.prior=json.loads(PRIOR.read_text());out=io.StringIO()
  args=arguments(['--rx-only','--hybrid-replay',str(SOURCE),'--output',cls.tmp.name])
  with patch('serial.Serial',side_effect=AssertionError('No real serial permitted')),patch('Application.Final.portable_live.Live.start',side_effect=AssertionError('Replay must not start a session')),patch('Application.Final.portable_live.Live.write',side_effect=AssertionError('Replay must not send a command')),contextlib.redirect_stdout(out):
   replay_hardware(args)
  cls.report=json.loads(next(Path(cls.tmp.name).glob('recorded-replays/*/replay_report.json')).read_text())
  cls.console=json.loads(out.getvalue())
 @classmethod
 def tearDownClass(cls):cls.tmp.cleanup()
 def test_exact_original_proposal_and_historical_switch_preserved(self):
  r=self.report;legacy=json.loads(json.dumps(r['proposal']))
  for field in ('latitude','longitude'):
   self.assertIsNone(legacy['features'].pop(field))
  self.assertEqual(legacy,self.prior['proposal'])
  self.assertEqual((r['records'],r['accepted_attempts'],r['received'],r['updates_reconstructed']),(42,30,30,3))
  self.assertEqual(r['recorded_switch'],self.prior['recorded_switch'])
  for p,h in self.before.items():self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),h)
 def test_independent_rule_and_exact_fail_closed_reasons(self):
  e=self.report['safety_evaluation'];d=e['supervisor']
  self.assertEqual((e['current_recorded_config'],e['hypothetical_proposed_config']),(25,1))
  self.assertEqual(e['cold_start'],dict(selected=25,mode='HOLD',reason='HEURISTIC_HYSTERESIS'))
  self.assertEqual((d['proposal'],d['decision'],d['target']),(1,'HOLD',25))
  self.assertEqual(d['reasons'],['READ_ONLY_NO_CONTROL_AUTHORITY','RF_QUALIFICATION_MISSING_OR_EXPIRED','RADIO_NOT_CONNECTED_AND_ARMED','LEASE_TOO_SHORT','SWITCH_LIMIT_REACHED','SOURCE_NOT_QUALIFIED'])
  self.assertEqual(e['evidence']['snr_trend'],-1.25)
 def test_replay_never_manufactures_scope_or_hypothetical_outcomes(self):
  e=self.report['safety_evaluation'];self.assertFalse(e['scope']['rf_verified']);self.assertEqual(e['scope']['qualified'],[])
  self.assertFalse(e['physical_set_permitted']);self.assertFalse(e['physical_set_sent']);self.assertFalse(e['proposal_physically_applied'])
  self.assertEqual(e['actual_historical_applied_config'],25);self.assertEqual(e['hypothetical_learning_updates'],0)
  self.assertFalse(e['evidence']['connected']);self.assertFalse(e['evidence']['controls']);self.assertEqual(e['evidence']['lease_remaining'],0.)
  self.assertTrue(e['evidence']['armed']) # historical STATUS retained; not live authority
  self.assertEqual(e['evidence']['now'],e['evaluation_timestamp'])
  self.assertEqual(self.console['safety_evaluation'],e)

if __name__=='__main__':unittest.main()
