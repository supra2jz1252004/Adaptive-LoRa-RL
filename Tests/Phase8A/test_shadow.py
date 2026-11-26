"""Acceptance tests for offline source separation, evidence, policies and playback."""
import ast
from copy import deepcopy
from dataclasses import asdict
from functools import lru_cache
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from Application.Shadow import MOCK,HISTORICAL,LABELS,Q_MODEL,DCTS_MODEL
from Application.Shadow import mock_source,historical_source
from Application.Shadow.integrity import ROOT,digest,json_bytes,load_config,preservation,source_hashes
from Application.Shadow.events import validate
from Application.Shadow.engine import Engine,create
from Application.Shadow.policy_adapters import Policies
from Application.Shadow.dashboard import Playback,make_server,console
from Application.Shadow.export import trace_files,save
from Application.Shadow.guards import offline_guard
from Application.Replay.archive import Phase2Archive
from Application.Environment.actions import action

@lru_cache(None)
def tape(mode): return (mock_source if mode==MOCK else historical_source).load()
def engine(mode=MOCK,events=None):
    e,m=tape(mode)
    return Engine(e if events is None else events,m,Policies())
def window(pdr=.8,identifier='fixture',observed=1,burst=0,**kw):
    return dict(window_id=identifier,attempts=10,received=round(pdr*10),complete=True,censored=False,
                verified_pdr=pdr,current_loss_burst=burst,observed_configuration=observed,**kw)

class Sources(unittest.TestCase):
    def test_mock_deterministic(self): self.assertEqual(mock_source.load(),mock_source.load())
    def test_mock_scenario_length_seed_schedule(self):
        e,m=tape(MOCK);self.assertEqual(len(e),150);self.assertEqual(m['seed'],8100)
        self.assertEqual([e[i]['regime'] for i in range(0,150,30)],['STRONG','MODERATE','WEAK','OUTAGE','RECOVERY'])
    def test_mock_losses_have_no_signal(self):
        self.assertTrue(all(e['rssi_dbm'] is None and e['snr_db'] is None for e in tape(MOCK)[0] if not e['received']))
    def test_mock_every_label(self): self.assertTrue(all(e['evidence_label']==LABELS[MOCK] for e in tape(MOCK)[0]))
    def test_mock_observed_is_constant(self): self.assertEqual({e['observed_configuration'] for e in tape(MOCK)[0]},{1})
    def test_historical_original_chronology(self):
        a=Phase2Archive(ROOT);self.assertEqual([e['source_record'] for e in tape(HISTORICAL)[0]],a.table('attempt_evidence','HISTORICAL'))
    def test_historical_boundaries(self):
        e=tape(HISTORICAL)[0];self.assertEqual(len({r['source_run_id'] for r in e}),44)
        self.assertEqual(sum(r['evidence_type']=='DISCONTINUITY' for r in e),89)
    def test_unknown_intervals_not_attempts(self):
        rows=[e for e in tape(HISTORICAL)[0] if e['evidence_type']=='UNKNOWN_CENSORED'];self.assertEqual(len(rows),89)
        self.assertTrue(all(not e['is_attempt'] and e['received'] is None and e['timestamp'] is None for e in rows))
    def test_quarantine_retained(self):
        e=[e for e in tape(HISTORICAL)[0] if e['is_attempt'] and e['quarantined']]
        self.assertEqual(len(e),20);self.assertEqual(len({r['source_run_id'] for r in e}),7)
        self.assertTrue(all(not r['window_admissible'] for r in e))
    def test_historical_unavailable_fields_null(self):
        self.assertTrue(all(e['boot_id'] is None and e['payload_bytes'] is None for e in tape(HISTORICAL)[0]))
    def test_historical_all_censored(self): self.assertTrue(all(e['censored'] and e['evidence_label']==LABELS[HISTORICAL] for e in tape(HISTORICAL)[0]))
    def test_historical_missing_signals_preserved(self):
        for e in tape(HISTORICAL)[0]:
            self.assertEqual(e['rssi_dbm'],e['source_record']['rssi_dbm']);self.assertEqual(e['snr_db'],e['source_record']['snr_db'])
    def test_catalog_validation(self):
        for value in [0,73,True,'1']:
            with self.subTest(value=value):
                e=deepcopy(tape(MOCK)[0][0]);e['observed_configuration']=value
                with self.assertRaises(ValueError):validate(e)
    def test_signal_validation(self):
        for key,value in [('rssi_dbm',float('nan')),('rssi_dbm',92),('snr_db',32),('snr_db',True)]:
            with self.subTest(key=key,value=value):
                e=deepcopy(tape(MOCK)[0][0]);e[key]=value
                with self.assertRaises(ValueError):validate(e)
    def test_loss_signal_rejected(self):
        e=deepcopy(next(r for r in tape(MOCK)[0] if not r['received']));e['snr_db']=0
        with self.assertRaises(ValueError):validate(e)
    def test_invalid_schema_and_types(self):
        for key,value in [('event_schema','wrong'),('is_attempt',1),('received',1),('packet_id',True),('source_run_id',None),('logical_time_s',-1),('configuration',{})]:
            with self.subTest(key=key):
                e=deepcopy(tape(MOCK)[0][0]);e[key]=value
                with self.assertRaises(ValueError):validate(e)
    def test_outcome_contradiction_rejected(self):
        e=deepcopy(tape(MOCK)[0][0]);e['received']=False;e['rssi_dbm']=e['snr_db']=None
        with self.assertRaises(ValueError):validate(e)
    def test_mixed_modes_rejected(self):
        with self.assertRaises(ValueError):Engine(tape(HISTORICAL)[0],tape(MOCK)[1],Policies())
    def test_duplicate_evidence_rejected(self):
        e=deepcopy(tape(MOCK)[0][:2]);e[1]['record_id']=e[0]['record_id']
        with self.assertRaises(ValueError):engine(events=e)
    def test_nonchronological_indices_rejected(self):
        e=deepcopy(tape(MOCK)[0][:2]);e.reverse()
        with self.assertRaises(ValueError):engine(events=e)
    def test_invalid_closure_rejected(self):
        e=deepcopy(tape(MOCK)[0][9]);e['closed_window']['complete']=1
        with self.assertRaises(ValueError):validate(e)

class Metrics(unittest.TestCase):
    def test_mock_accounting(self):
        e=engine();s=e.run();self.assertEqual((s['attempts'],s['received'],s['explicit_synthetic_losses']),(150,92,58))
    def test_outage_windows(self):
        e=engine();e.run()
        for w in e.windows[9:12]:
            self.assertEqual(w['verified_pdr'],0);self.assertEqual(w['received'],0)
            self.assertIsNone(w['rssi']['mean']);self.assertIsNone(w['snr']['mean'])
        self.assertEqual(e.windows[11]['current_loss_burst'],36)
    def test_partial_mock_window_fails_closed(self):
        e=engine(events=tape(MOCK)[0][:3]);e.run();self.assertFalse(e.windows[0]['complete'])
        self.assertEqual([r['reason'] for r in e.recommendations[1:]],['INSUFFICIENT EVIDENCE']*3)
    def test_received_only_means(self):
        e=engine();e.run();w=e.windows[4];rows=tape(MOCK)[0][40:50];rx=[r for r in rows if r['received']]
        self.assertAlmostEqual(w['rssi']['mean'],sum(r['rssi_dbm'] for r in rx)/len(rx))
        self.assertEqual(w['snr']['count'],len(rx))
    def test_past_only_inference(self):
        e=engine()
        for _ in range(9):e.step()
        self.assertEqual(e.windows,[]);self.assertEqual(e.recommendations,[])
        self.assertTrue(e.view()['open_window']);self.assertEqual(e.view()['window']['attempts'],9)
        e.step();self.assertEqual(len(e.recommendations),4)
    def test_future_tape_change_cannot_change_first_decision(self):
        other=deepcopy(tape(MOCK)[0]);other[100]['rssi_dbm']=None
        a=engine();b=engine(events=other)
        for _ in range(10):a.step();b.step()
        self.assertEqual(a.events,b.events)
    def test_replay_reset_restores_trace(self):
        e=engine();e.run();before=deepcopy(e.events);e.reset();e.run();self.assertEqual(e.events,before)
    def test_end_is_idempotent(self):
        e=engine(events=tape(MOCK)[0][:1]);e.run();before=deepcopy(e.events)
        self.assertFalse(e.step());e.finish();self.assertEqual(e.events,before)
    def test_historical_window_membership_matches_archive(self):
        e=engine(HISTORICAL);e.run();old=Phase2Archive(ROOT).windows(10)
        self.assertEqual([(w['window_id'],w['attempt_ids'],w['complete']) for w in e.windows],[(w['window_id'],w['attempt_ids'],w['complete']) for w in old])
    def test_historical_denominator_never_verified(self):
        e=engine(HISTORICAL);s=e.run();self.assertEqual((s['attempts'],s['received'],s['legacy_inferred_losses']),(1752,872,880))
        self.assertIsNone(s['verified_pdr']);self.assertIsNone(s['unknown_attempt_count'])
        self.assertTrue(all(w['verified_pdr'] is None and w['target_met'] is None for w in e.windows))
    def test_historical_window_counts_conserved(self):
        e=engine(HISTORICAL);e.run();self.assertEqual(len(e.windows),194);self.assertEqual(sum(w['complete'] for w in e.windows),160)
        self.assertEqual(sum(w['attempts'] for w in e.windows),1732)
    def test_unknown_boundary_invalidates_current_view(self):
        e=engine(HISTORICAL)
        while not e.windows:e.step()
        while e.last_event['is_attempt']:e.step()
        self.assertIsNone(e.observed);self.assertIsNone(e.view()['window'])
        self.assertTrue(all(r['recommended_configuration'] is None for r in e.current_recommendations[1:]))
    def test_source_not_affected_by_recommendations(self):
        a=engine();b=engine();original=b.policies.recommend
        def different(*args):
            rows=original(*args)
            for r in rows:r['recommended_configuration']=72;r['configuration']=action(72)
            return rows
        b.policies.recommend=different;a.run();b.run()
        self.assertEqual([r['data'] for r in a.events if r['kind']=='PACKET'],[r['data'] for r in b.events if r['kind']=='PACKET'])
        self.assertEqual(a.windows,b.windows);self.assertEqual(b.observed,1)
    def test_view_mutation_does_not_change_engine(self):
        e=engine();e.step();v=e.view();v['last_event']['received']=False;self.assertTrue(e.last_event['received'])

class PolicyTests(unittest.TestCase):
    def setUp(self): self.p=Policies()
    def test_fixed_exact_27(self):
        r=self.p.recommend(None,MOCK,None)[0];self.assertEqual(r['configuration'],action(27))
        self.assertEqual((r['configuration']['sf'],r['configuration']['bandwidth_khz'],r['configuration']['coding_rate'],r['configuration']['tx_power_dbm']),(9,125,'4/5',17))
    def test_rule_escalation_does_not_advance_applied_action(self):
        rows=[self.p.recommend(window(.8,str(i)),MOCK,1)[1] for i in range(4)]
        self.assertEqual([r['recommended_configuration'] for r in rows],[1,27,27,27]);self.assertEqual(self.p.rule.action_id,1)
        self.assertEqual(self.p.rule.dwell,4)
    def test_rule_outage_fallback(self):
        r=self.p.recommend(window(0),MOCK,1)[1];self.assertEqual((r['recommended_configuration'],r['reason']),(63,'FALLBACK'))
        self.assertEqual(self.p.rule.action_id,1)
    def test_rule_downshift_observational_only(self):
        rows=[self.p.recommend(window(1,str(i),27),MOCK,27)[1] for i in range(4)]
        self.assertEqual([r['recommended_configuration'] for r in rows],[27,27,1,1]);self.assertEqual(self.p.rule.action_id,27)
    def test_actual_observed_change_resets_rule(self):
        self.p.recommend(window(.8,'1'),MOCK,1);r=self.p.recommend(window(.8,'2',27),MOCK,27)[1]
        self.assertEqual(r['reason'],'DWELL');self.assertEqual(self.p.rule.dwell,1)
    def test_censored_window_does_not_increment_bad_streak(self):
        self.p.recommend(window(.8,'1'),MOCK,1);r=self.p.recommend(window(0,'2'),HISTORICAL,1)
        self.assertIsNone(self.p.rule);self.assertTrue(all(x['reason']=='INSUFFICIENT EVIDENCE' for x in r[1:]))
    def test_incompatible_observed_q_and_rule(self):
        r=self.p.recommend(window(.8,observed=4),MOCK,4)
        self.assertEqual(r[1]['reason'],'INCOMPATIBLE OBSERVED CONFIGURATION');self.assertEqual(r[2]['reason'],'INCOMPATIBLE OBSERVED CONFIGURATION')
        self.assertIsNotNone(r[3]['recommended_configuration'])
    def test_q_exact_frozen_choice(self):
        r=self.p.recommend(window(1),MOCK,1)[2];self.assertEqual(r['recommended_configuration'],self.p.q.choose(r['state']))
        self.assertEqual(r['recommended_configuration'],33)
    def test_inconsistent_context_rejected_before_rule_state(self):
        w=window(.8);w['received']=9
        with self.assertRaises(ValueError):self.p.recommend(w,MOCK,1)
        self.assertIsNone(self.p.rule)
    def test_q_unchanged(self):
        before=asdict(self.p.q)
        for i in range(10):self.p.recommend(window(i/10,str(i)),MOCK,1)
        self.assertEqual(before,asdict(self.p.q));self.p.verify_unchanged()
    def test_dcts_unchanged(self):
        before=asdict(self.p.dcts)
        for i in range(10):self.p.recommend(window(i/10,str(i)),MOCK,1)
        self.assertEqual(before,asdict(self.p.dcts));self.p.verify_unchanged()
    def test_dcts_exact_frozen_decision(self):
        r=self.p.recommend(window(1),MOCK,1)[3];self.assertEqual(r['recommended_configuration'],self.p.dcts.decision(r['context'])['action_id'])
        self.assertEqual(r['feasible_count'],0);self.assertIn('NO FEASIBLE ARM',r['reason'])
    def test_dcts_unseen_context_warning(self):
        row=next((p,b) for p in [.1,.6,.9,1] for b in [0,1,3] if self.p.recommend(window(p,str((p,b)),burst=b),MOCK,1)[3]['reason'].startswith('INSUFFICIENT LEARNED'))
        self.assertIsNotNone(row)
    def test_historical_no_counterfactual_score(self):
        e=engine(HISTORICAL);e.run()
        self.assertTrue(all(r['counterfactual']=='UNSUPPORTED_COUNTERFACTUAL' and r['hypothetical_policy_pdr'] is None for r in e.recommendations))
        self.assertTrue(all(r['recommended_configuration'] is None for r in e.recommendations if r['policy']!='Fixed #27'))
    def test_no_recommendation_claims_applied(self):
        e=engine();e.run();self.assertTrue(all(not r['applied'] and not r['radio_command_sent'] for r in e.recommendations))
    def test_invalid_q_schema_rejected(self):
        from Application.Learning.q_persistence import load_model
        doc=json.loads((ROOT/f'Learned_Models/Phase6/{Q_MODEL}.json').read_text());doc['payload']['state_definition']={}
        doc['payload_sha256']=digest(doc['payload']);doc['model_id']=digest(doc['payload'])[:24]
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'bad.json';path.write_bytes(json_bytes(doc))
            with self.assertRaises(ValueError):load_model(path)
    def test_invalid_dcts_identity_rejected(self):
        from Application.Bandits.persistence import load_model
        doc=json.loads((ROOT/f'Learned_Models/Phase6B/{DCTS_MODEL}.json').read_text());doc['model_id']='bad'
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'bad.json';path.write_bytes(json_bytes(doc))
            with self.assertRaises(ValueError):load_model(path)
    def test_wrong_primary_model_rejected(self):
        from Application.Shadow import policy_adapters
        original=policy_adapters.load_q
        def substitute(path):
            m,d=original(path);d['model_id']='substitution';return m,d
        with patch.object(policy_adapters,'load_q',substitute):
            with self.assertRaises(ValueError):Policies()

class PlaybackTests(unittest.TestCase):
    def setUp(self):
        self.now=0.;self.p=Playback(clock=lambda:self.now,factory=lambda mode:engine(mode))
    def test_ready_never_advances(self): self.now=100;self.assertEqual(self.p.state()['summary']['consumed_events'],0)
    def test_start_pause_resume(self):
        self.p.command('start');self.now=12.1;self.assertEqual(self.p.state()['summary']['consumed_events'],10)
        self.p.command('pause');self.now=24.2;self.assertEqual(self.p.state()['summary']['consumed_events'],10)
        self.p.command('resume');self.now=36.3;self.assertEqual(self.p.state()['summary']['consumed_events'],20)
    def test_speed_affects_playback_only(self):
        self.p.command('speed',2);self.p.command('start');self.now=6.1;self.assertEqual(self.p.state()['summary']['consumed_events'],10)
    def test_reset_all_ephemeral_state(self):
        self.p.command('window');self.p.command('reset');s=self.p.state()
        self.assertEqual(s['summary']['consumed_events'],0);self.assertEqual(s['playback_status'],'READY')
        self.assertIsNone(self.p.engine.policies.rule);self.assertEqual(s['summary']['received'],0)
    def test_mode_switch(self):
        self.p.command('window');s=self.p.command('mode',HISTORICAL)
        self.assertEqual(s['summary']['source_mode'],HISTORICAL);self.assertEqual(s['summary']['consumed_events'],0)
        self.assertIn('VERIFIED PDR: UNKNOWN',s['summary']['evidence_label'])
    def test_next_event_and_window(self):
        self.p.command('step');self.assertEqual(self.p.engine.cursor,1)
        self.p.command('window');self.assertEqual(self.p.engine.cursor,10)
    def test_end_of_demo(self):
        self.p.command('start');self.now=181;s=self.p.state()
        self.assertEqual(s['playback_status'],'ENDED');self.assertEqual(s['summary']['consumed_events'],150)
    def test_bad_commands_rejected(self):
        for command,value in [('speed',float('nan')),('speed',True),('mode','LIVE'),('radio',27)]:
            with self.subTest(command=command,value=value):
                with self.assertRaises(ValueError):self.p.command(command,value)
    def test_local_only_bind(self):
        for host in ['0.0.0.0','::','192.168.1.1']:
            with self.assertRaises(ValueError):make_server(self.p,host,0)
    def test_http_ui_and_controls(self):
        server=make_server(self.p,port=0);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            c.request('GET','/');r=c.getresponse();self.assertEqual(r.status,200);self.assertIn(b'NO RADIO CONTROL',r.read())
            for command in ['start','pause','resume','reset','window']:
                c.request('POST','/api/control',json.dumps(dict(command=command)),{'Content-Type':'application/json'})
                r=c.getresponse();self.assertEqual(r.status,200);state=json.loads(r.read())
            self.assertEqual(state['summary']['consumed_events'],10)
            c.request('GET','/../../Learned_Models');r=c.getresponse();self.assertEqual(r.status,404);r.read()
            c.request('POST','/api/control','{}',{'Content-Type':'application/json','Origin':'http://external.example'})
            r=c.getresponse();self.assertEqual(r.status,403);r.read();c.close()
        finally:server.shutdown();server.server_close();thread.join()
    def test_console_real_mock(self):
        import io
        with patch('sys.stdout',io.StringIO()) as out:summary=console(limit=1)
        self.assertIn('NO RADIO CONTROL',out.getvalue());self.assertEqual(summary['attempts'],10)
    def test_browser_startup_fallback(self):
        from Application.Shadow import dashboard
        with patch('sys.argv',['dashboard']),patch.object(dashboard,'make_server',side_effect=OSError('in use')),patch.object(dashboard,'console',return_value='fallback') as fallback,patch('builtins.print'):
            self.assertEqual(dashboard.main(),'fallback');fallback.assert_called_once()

class ExportsAndSafety(unittest.TestCase):
    def test_trace_complete_and_reproducible(self):
        e=engine();e.run();a=trace_files(e);e.reset();e.run();self.assertEqual(a,trace_files(e))
        self.assertEqual(set(a),{'shadow_events.jsonl','window_metrics.csv','policy_recommendations.csv','demo_summary.json','provenance.json'})
    def test_export_contains_all_provenance(self):
        e=engine();e.run();f=trace_files(e)
        rows=[json.loads(r) for r in f['shadow_events.jsonl'].splitlines()]
        self.assertTrue(all(r['evidence_label']==LABELS[MOCK] and not r['radio_command_sent'] for r in rows))
        p=json.loads(f['provenance.json']);self.assertEqual(p['q_model_id'],Q_MODEL);self.assertEqual(p['dcts_model_id'],DCTS_MODEL)
    def test_partial_export_contains_no_future(self):
        e=engine();e.step();files=trace_files(e);s=json.loads(files['demo_summary.json'])
        self.assertEqual(s['consumed_events'],1);self.assertFalse(s['ended'])
        self.assertTrue(json.loads(files['provenance.json'])['partial_playback'])
        self.assertEqual(sum(json.loads(r)['kind']=='PACKET' for r in files['shadow_events.jsonl'].splitlines()),1)
        import csv,io
        rows=list(csv.DictReader(io.StringIO(files['window_metrics.csv'].decode())))
        self.assertEqual(len(rows),1);self.assertEqual(rows[0]['playback_window_status'],'OPEN_INCOMPLETE')
        self.assertEqual(rows[0]['attempts'],'1');self.assertEqual(rows[0]['complete'],'false')
    def test_historical_export_reproducible(self):
        e=engine(HISTORICAL);e.run();a=trace_files(e);e.reset();e.run();self.assertEqual(a,trace_files(e))
    def test_publication_rejects_failed_tests(self):
        from Application.Shadow.publication import publish
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'report.json';p.write_text(json.dumps(dict(success=False)))
            with self.assertRaises(ValueError):publish(ROOT,p)
    def test_publication_rejects_stale_sources(self):
        from Application.Shadow.publication import publish
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'report.json';p.write_text(json.dumps(dict(success=True,source_sha256={})))
            with self.assertRaises(ValueError):publish(ROOT,p)
    def test_immutable_file_rejects_overwrite(self):
        from Application.Comparison.publication import atomic
        with tempfile.TemporaryDirectory() as td:
            p=Path(td).resolve()/'artifact';atomic(p,b'first');atomic(p,b'first')
            with self.assertRaises(ValueError):atomic(p,b'changed')
            self.assertEqual(p.read_bytes(),b'first')
    def test_all_sources_under_negative_hardware_and_training_guards(self):
        with offline_guard() as attempted:
            a=engine();a.run();b=engine(HISTORICAL);b.run();trace_files(a);trace_files(b)
        self.assertEqual(attempted,[])
    def test_guard_blocks_device_discovery(self): self.check_guard('serial.tools.list_ports.comports')
    def test_guard_blocks_device_open(self): self.check_guard('serial.Serial.open')
    def test_guard_blocks_device_write(self): self.check_guard('serial.Serial.write')
    def test_guard_blocks_flashing_subprocess(self): self.check_guard('subprocess.Popen')
    def test_guard_blocks_q_update(self): self.check_guard('Application.Learning.q_learning.QLearner.update')
    def test_guard_blocks_posterior_update(self): self.check_guard('Application.Bandits.discounted_beta.DiscountedBeta.update')
    def test_guard_blocks_thompson_sampling(self): self.check_guard('random.Random.betavariate')
    def check_guard(self,name):
        from pkgutil import resolve_name
        with self.assertRaises(AssertionError):
            with offline_guard():resolve_name(name)()
    def test_no_control_imports_or_training_invocations(self):
        prohibited=('serial','Application.Transport','Application.Hardware','Application.Serial','Application.Firmware')
        for p in (ROOT/'Application/Shadow').glob('*.py'):
            tree=ast.parse(p.read_text(encoding='utf-8'))
            for node in ast.walk(tree):
                if isinstance(node,ast.ImportFrom):self.assertFalse((node.module or '').startswith(prohibited),str(p))
                if isinstance(node,ast.Import):self.assertTrue(all(not n.name.startswith(prohibited) for n in node.names),str(p))
                if isinstance(node,ast.Call):
                    name=node.func.id if isinstance(node.func,ast.Name) else node.func.attr if isinstance(node.func,ast.Attribute) else ''
                    self.assertNotIn(name,('train','train_run','QLearner','DiscountedBeta','betavariate','comports','Serial','Popen'))
    def test_preservation(self): self.assertEqual(preservation()['protected_files'],1948)
    def test_config_disallows_control(self):
        c=load_config();self.assertEqual(c['bind'],'127.0.0.1');self.assertFalse(c['radio_control']);self.assertFalse(c['training'])
    def test_static_ui_has_no_external_resources(self):
        html=(ROOT/'Application/Shadow/static/index.html').read_text(encoding='utf-8')
        self.assertNotIn('https://',html);self.assertNotIn('http://',html)
        self.assertIn('OBSERVED CONFIGURATION',html);self.assertIn('RECOMMENDED CONFIGURATION',html)

if __name__=='__main__':unittest.main()
