"""Regression against genuine saved bytes; all execution is software-only."""
from collections import Counter
import copy
import importlib.util
import io
import json
from pathlib import Path
import random
import shutil
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.request import Request, urlopen

from Application.Shadow import MOCK, HISTORICAL
from Application.Shadow.guards import offline_guard
from Application.Shadow.integrity import ROOT, digest, model_hashes
from Application.Shadow.receiver_parser import ReceiverTelemetryParser, LineFramer, TelemetryError
from Application.Shadow.receiver_events import LIVE, ReceiverEventAdapter, validate_receiver_event
from Application.Shadow.receiver_transport import ReadResult
from Application.Shadow.receiver_session import LiveShadowSession
from Application.Shadow.receiver_dashboard import ReceiverPlayback, make_server, index_html, recorded_console
from Application.Shadow.recorded_capture import RECORDED, RECORDED_LABEL, RECORDED_NOTICE, CAPTURE_SHA256, FIXTURE, SESSION_ID, RecordedSerialTransport, load_capture
from Application.Shadow.recorded_export import documents, save
from Application.Shadow.receiver_fixtures import rx, state, boot

LINE=b'DATA,1283,7,125,5,10,0,NA,NA,0,-50,9.50'


def changed(index,value):
    parts=LINE.split(b',');parts[index]=value;return b','.join(parts)


def decoded(chunks):
    parser=ReceiverTelemetryParser();framer=LineFramer();accepted=[];frames=[]
    for chunk in chunks: frames.extend(framer.feed(chunk))
    frames.extend(framer.flush())
    for frame in frames:
        if not frame.error:
            try: accepted.append(parser.parse(frame.data))
            except TelemetryError: pass
    return accepted,frames


def replay(root=ROOT):
    session=LiveShadowSession(root,session_id=SESSION_ID);session.start_recorded(root);session.run();return session


class Guarded(unittest.TestCase):
    def setUp(self):
        self.guard=offline_guard();self.blocked=self.guard.__enter__()
        self.addCleanup(self.guard.__exit__,None,None,None)


class LegacyParserTests(Guarded):
    def test_exact_twelve_fields(self):
        r=ReceiverTelemetryParser().parse(LINE)
        self.assertEqual(r['kind'],'DATA');self.assertEqual(r['protocol'],'legacy-data-12')
        self.assertEqual((r['packet_id'],r['rssi_dbm'],r['snr_db']),(1283,-50,9.5))
        self.assertEqual(r['payload_reported_tx'],dict(sf=7,bandwidth_khz=125,coding_rate_denominator=5,tx_power_dbm=10))
    def test_payload_fields_not_register_verified(self):
        r=ReceiverTelemetryParser().parse(LINE)
        self.assertFalse(r['transmitter_parameters_independently_verified']);self.assertFalse(r['receiver_phy_verified'])
        for key in ['config_id','boot_id','device_id','receiver_uptime_us','payload_bytes','payload_hex']:
            self.assertIsNone(r[key])
    def test_gps_no_fix(self):
        self.assertEqual(ReceiverTelemetryParser().parse(LINE)['gps'],dict(fix=False,latitude=None,longitude=None,satellites=0))
    def test_gps_fix_and_independent_satellite_validity(self):
        line=LINE.replace(b',0,NA,NA,0,',b',1,16.493990,80.501100,0,')
        self.assertEqual(ReceiverTelemetryParser().parse(line)['gps'],dict(fix=True,latitude=16.493990,longitude=80.501100,satellites=0))
        self.assertEqual(ReceiverTelemetryParser().parse(changed(9,b'8'))['gps']['satellites'],8)
    def test_all_seventy_two_reported_tuples(self):
        from Application.Environment.actions import action
        for i in range(1,73):
            c=action(i);parts=LINE.split(b',');parts[2:6]=[str(c[k]).encode() for k in ['sf','bandwidth_khz','coding_rate_denominator','tx_power_dbm']]
            r=ReceiverTelemetryParser().parse(b','.join(parts));self.assertIsNone(r['config_id'])
    def test_field_count_and_missing_values(self):
        cases=[LINE+b',extra',b','.join(LINE.split(b',')[:-1])]+[changed(i,b'') for i in range(1,12)]
        for raw in cases:
            with self.subTest(raw=raw),self.assertRaises(TelemetryError): ReceiverTelemetryParser().parse(raw)
    def test_invalid_integer_types_and_ranges(self):
        cases={1:[b'-1',b'4294967296',b'1.0',b'NaN',b'+1',b' 1'],2:[b'6',b'13'],3:[b'126',b'500'],4:[b'6',b'8'],5:[b'11',b'20'],6:[b'2',b'true'],9:[b'-1',b'2147483648',b'1.5']}
        for index,values in cases.items():
            for value in values:
                with self.subTest(index=index,value=value),self.assertRaises(TelemetryError):ReceiverTelemetryParser().parse(changed(index,value))
    def test_uint32_boundaries_and_no_boot_inference(self):
        for value in [0,2**32-1]:
            record=ReceiverTelemetryParser().parse(changed(1,str(value).encode()))
            self.assertEqual(record['packet_id'],value);self.assertIsNone(record['boot_id'])
    def test_invalid_signal_values(self):
        for index,values in {10:[b'NaN',b'-165',b'92',b'-50.0'],11:[b'nan',b'inf',b'NaN',b'9.5',b'1e1',b'32.00',b'-32.25',b'9.51']}.items():
            for value in values:
                with self.subTest(index=index,value=value),self.assertRaises(TelemetryError):ReceiverTelemetryParser().parse(changed(index,value))
    def test_signal_boundaries(self):
        for rssi,snr in [(-164,'-32.00'),(91,'31.75')]:
            parts=LINE.split(b',');parts[-2:]=[str(rssi).encode(),snr.encode()];ReceiverTelemetryParser().parse(b','.join(parts))
    def test_invalid_gps_missing_inconsistent_nonfinite_and_ranges(self):
        cases=[changed(7,b'0.000000'),changed(8,b'NA '),changed(6,b'1')]
        for lat,lon in [('nan','80.000000'),('91.000000','0.000000'),('0.000000','181.000000'),('16.1','80.000000'),('NA','NA')]:
            cases.append(LINE.replace(b',0,NA,NA,0,',f',1,{lat},{lon},8,'.encode()))
        for raw in cases:
            with self.subTest(raw=raw),self.assertRaises(TelemetryError):ReceiverTelemetryParser().parse(raw)
    def test_coordinate_endpoints(self):
        ReceiverTelemetryParser().parse(LINE.replace(b',0,NA,NA,0,',b',1,-90.000000,180.000000,0,'))
    def test_no_embedded_prefix_salvage(self):
        for raw in [b'junk'+LINE,b' '+LINE,b'Packet ID: 1283 '+LINE,LINE+b'junk',LINE+b'\x00',LINE+b'\xff',LINE+b'\n'+LINE]:
            with self.subTest(raw=raw),self.assertRaises(TelemetryError):ReceiverTelemetryParser().parse(raw)
    def test_diagnostic_parser_exact_archived_output(self):
        path=ROOT/'Documentation/History/Phase8B_StageA/Application/Shadow/receiver_parser.py'
        spec=importlib.util.spec_from_file_location('archived_phase8b_parser_test',path)
        module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
        try:
            for raw in [rx(),state(),boot(),b'REG,01,81',b'ERROR,RADIO_INIT_FAILED',b'STOPPED,USER',b'POST_BEGIN_DEFAULTS,PRE_MSB=00,PRE_LSB=08,HOP=00,IQ=27,IQ2=1d']:
                self.assertEqual(module.ReceiverTelemetryParser().parse(raw),ReceiverTelemetryParser().parse(raw))
            for raw in [rx(snr='nan'),rx(config=73),rx()+b',extra',rx(payload='z')]:
                with self.assertRaises(module.TelemetryError):module.ReceiverTelemetryParser().parse(raw)
                with self.assertRaises(TelemetryError):ReceiverTelemetryParser().parse(raw)
        finally:sys.modules.pop(spec.name,None)


class FramingTests(Guarded):
    def test_cr_lf_crlf_and_split_crlf(self):
        for ending in (b'\r',b'\n',b'\r\n'):
            data=(LINE+ending)*3;events,_=decoded([bytes([b]) for b in data]);self.assertEqual(len(events),3)
    def test_every_single_record_chunk_boundary(self):
        data=LINE+b'\r\n'+rx()+b'\n'
        expected=decoded([data])[0]
        for boundary in range(len(data)+1): self.assertEqual(decoded([data[:boundary],data[boundary:]])[0],expected)
    def test_partial_final_line_is_never_a_reception(self):
        for raw in [LINE,LINE[:-2],b'DATA,1283']:
            accepted,frames=decoded([raw]);self.assertEqual(accepted,[]);self.assertIn('Incomplete',frames[-1].error)
    def test_empty_human_text_and_partial_headers_excluded(self):
        raw=b'\n\r\nPacket ID: 1283\n--- TRA====\nRSSI: -50 dBm\n'+LINE+b'\n'
        accepted,_=decoded([raw]);self.assertEqual(len(accepted),1)
    def test_overlong_fragment_never_salvages_suffix(self):
        for ending in (b'\n',b'\r',b'\r\n'):
            accepted,frames=decoded([b'x'*10000+LINE+ending+LINE+ending])
            self.assertEqual(len(accepted),1);self.assertEqual(sum(bool(f.error) for f in frames),1)
            self.assertLessEqual(max(len(f.data) for f in frames),2049)
    def test_bounded_pending_buffer(self):
        f=LineFramer();seen=[]
        for _ in range(100): seen.extend(f.feed(b'x'*4096));self.assertLessEqual(len(f.pending),2048)
        self.assertEqual(len(seen),1);self.assertTrue(f.discarding)
    def test_no_join_across_stream_boundaries(self):
        f=LineFramer();f.feed(LINE[:20]);self.assertIsNotNone(f.flush()[0].error)
        frame=f.feed(LINE[20:]+b'\n')[0]
        with self.assertRaises(TelemetryError):ReceiverTelemetryParser().parse(frame.data)
    def test_absolute_offsets(self):
        data=b'\r\n'+LINE+b'\r\n'+LINE+b'\n'
        _,frames=decoded([data[:8],data[8:]])
        for frame in frames:self.assertEqual(data[frame.start_byte:frame.end_byte],frame.data)
    def test_exact_capture_random_chunks_and_single_bytes(self):
        raw=(ROOT/FIXTURE/'observed_serial.txt').read_bytes();expected=decoded([raw])[0]
        for size in (1,2,3,7,31,64,127,512,2048,4096):
            self.assertEqual(decoded([raw[i:i+size] for i in range(0,len(raw),size)])[0],expected)
        rng=random.Random(813);chunks=[];offset=0
        while offset<len(raw):n=rng.randint(1,333);chunks.append(raw[offset:offset+n]);offset+=n
        self.assertEqual(decoded(chunks)[0],expected)


class ExactCaptureTests(Guarded):
    def test_fixture_sha_and_byte_length(self):
        raw=(ROOT/FIXTURE/'observed_serial.txt').read_bytes();self.assertEqual((len(raw),digest(raw)),(9742,CAPTURE_SHA256))
    def test_journal_reassembles_identical_bytes(self):
        records,receipts,p=load_capture();self.assertEqual(b''.join(r.data for r in records),(ROOT/FIXTURE/'observed_serial.txt').read_bytes())
        self.assertEqual(len(records),124);self.assertEqual(len(receipts),124);self.assertEqual(p['captured_port'],'COM11')
    def test_all_original_evidence_files_preserved(self):
        baseline=json.loads((ROOT/'Documentation/Phase8B_Legacy_Baseline_Manifest.json').read_text())
        for name,sha in baseline['capture_files'].items():self.assertEqual(digest((ROOT/FIXTURE/name).read_bytes()),sha)
    def test_fifteen_records_exact_sequence(self):
        s=replay();self.assertEqual([e['packet_id'] for e in s.observations],list(range(1283,1298)))
        self.assertEqual(len(s.accepted),15);self.assertEqual(s.view()['summary']['accepted_legacy_data'],15)
    def test_exact_signal_aggregates(self):
        v=replay().view()['summary'];self.assertAlmostEqual(v['mean_rssi_dbm'],-49.46666666666667)
        self.assertAlmostEqual(v['mean_snr_db'],9.833333333333334)
        self.assertEqual((v['rssi_min'],v['rssi_max'],v['snr_min'],v['snr_max']),(-50,-49,9.5,10.25))
    def test_no_fragments_counted_as_rf_duplicates(self):
        s=replay();self.assertEqual(s.duplicate_count,0)
        partials=[e for e in s.events if e['data'].get('raw_hex')==b'--- TRA===='.hex()]
        self.assertEqual(len(partials),44);self.assertTrue(all(e['kind']=='UNSUPPORTED_TELEMETRY' for e in partials))
    def test_empty_lines_ignored_and_raw_retained(self):
        s=replay();self.assertTrue(s.ignored>0)
        self.assertEqual(b''.join(bytes.fromhex(r['raw_hex']) for r in s.raw_records),(ROOT/FIXTURE/'observed_serial.txt').read_bytes())
        self.assertTrue(all(e['input_provenance']['frame'] is not None for e in s.events if e['kind']=='IGNORED_INPUT'))
    def test_host_receipts_match_terminating_read(self):
        s=replay();records,receipts,_=load_capture()
        logs=[e for e in s.events if e['kind']=='DATA']
        for log,event in zip(logs,s.observations):
            end=log['input_provenance']['frame']['end_byte']
            receipt=next(r for r in receipts if r['start_byte']<=end<r['end_byte'])
            self.assertEqual(event['timestamp'],receipt['host_received_utc'])
            self.assertEqual(log['input_provenance']['receipt'],receipt)
    def test_gps_no_fix_all_records(self):
        for event in replay().observations:
            self.assertEqual(event['source_record']['gps'],dict(fix=False,latitude=None,longitude=None,satellites=0))
    def test_complete_ids_never_create_verified_pdr_or_attempts(self):
        s=replay();v=s.view()
        for k in ['verified_pdr','attempts','losses','current_loss_burst','transmission_energy','switching_overhead','policy_counterfactual_pdr']:self.assertIsNone(v['summary'][k])
        self.assertEqual(v['windows'],[]);self.assertTrue(all(not e['is_attempt'] and not e['window_admissible'] for e in s.accepted))
    def test_packet_reset_and_repeat_are_ambiguous(self):
        s=LiveShadowSession();s.start_mock([ReadResult('DATA',i,line+b'\n') for i,line in enumerate([LINE,LINE,changed(1,b'1')])]);s.run()
        self.assertEqual(len(s.observations),3);self.assertEqual(s.duplicate_count,0);self.assertIsNone(s.boot_id)
        self.assertIsNone(s.view()['summary']['losses']);self.assertTrue(any(e['kind']=='LEGACY_ID_AMBIGUITY' for e in s.events))
    def test_no_current_serial_connection_or_local_configuration(self):
        v=replay().view();self.assertEqual(v['receiver']['connection'],'DISCONNECTED');self.assertIsNone(v['receiver']['port'])
        self.assertIsNone(v['observed_configuration']);self.assertIsNone(v['observed_tuple'])
        self.assertEqual(v['payload_reported_tx']['tx_power_dbm'],10)
    def test_no_hardware_open_write_enumeration_or_subprocess(self):
        replay();self.assertEqual(self.blocked,[])
    def test_tamper_fails_before_parse(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);shutil.copytree(ROOT/FIXTURE,root/FIXTURE)
            p=root/FIXTURE/'observed_serial.txt';p.write_bytes(p.read_bytes()+b'\n')
            with self.assertRaisesRegex(ValueError,'integrity'):RecordedSerialTransport(root)
    def test_journal_tamper_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);shutil.copytree(ROOT/FIXTURE,root/FIXTURE)
            p=root/FIXTURE/'raw_serial.jsonl';p.write_bytes(p.read_bytes().replace(b'2026-',b'2025-',1))
            with self.assertRaises(ValueError):RecordedSerialTransport(root)
    def test_missing_source_has_no_hardware_fallback(self):
        with tempfile.TemporaryDirectory() as directory,self.assertRaises(FileNotFoundError):RecordedSerialTransport(Path(directory))
        self.assertEqual(self.blocked,[])
    def test_file_transport_no_reopen_or_write(self):
        t=RecordedSerialTransport();t.open();t.close()
        with self.assertRaises(ValueError):t.open()
        with self.assertRaises(PermissionError):t.write(b'anything')
    def test_partial_export_has_only_consumed_records(self):
        s=LiveShadowSession(session_id=SESSION_ID);s.start_recorded();s.step()
        d=documents(s);self.assertEqual(d['corrected_receiver_events.jsonl'],b'')
        self.assertTrue(json.loads(d['provenance.json'])['partial']);s.close()
    def test_export_versioning_and_original_rejections_unchanged(self):
        original=(ROOT/FIXTURE/'parsed_events.jsonl').read_bytes();s=replay();files=documents(s)
        self.assertEqual(len(files['corrected_receiver_events.jsonl'].splitlines()),15)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);a=save(s,root);self.assertEqual(a,save(s,root))
            (root/a['path']/'summary.json').write_text('tampered')
            with self.assertRaises(ValueError):save(s,root)
        self.assertEqual((ROOT/FIXTURE/'parsed_events.jsonl').read_bytes(),original)
    def test_new_event_validation_rejects_fabricated_fields(self):
        e=replay().observations[0];self.assertEqual(e,validate_receiver_event(e))
        for k,v in [('observed_configuration',1),('is_attempt',True),('rssi_dbm',-20),('packet_id',5),('source_mode',LIVE)]:
            forged=copy.deepcopy(e);forged[k]=v
            with self.subTest(key=k),self.assertRaises(ValueError):validate_receiver_event(forged)


class PolicyAndDashboardTests(Guarded):
    def test_frozen_policies_fail_closed(self):
        s=replay();self.assertEqual(s.recommendations[0]['recommended_configuration'],27)
        for row in s.recommendations[1:]:
            self.assertIsNone(row['recommended_configuration']);self.assertEqual(row['reason'],'INSUFFICIENT EVIDENCE — VERIFIED PDR UNKNOWN')
        self.assertTrue(all(not row['applied'] and not row['radio_command_sent'] and row['hypothetical_policy_pdr'] is None for row in s.recommendations))
    def test_frozen_model_hashes(self):
        before=model_hashes();s=replay();s.policies.verify_unchanged();self.assertEqual(before,model_hashes())
        self.assertEqual(set(before.values()),{'75327b94b1307056e77d13403b80c47835e13ec74764e50d05ff91b893e7cd8c','b4715e575927f37d5171c8dca55fece75c5d47f1627373818e6cfc7f4d4a470b'})
    def test_policy_output_cannot_modify_saved_source(self):
        a=replay();b=LiveShadowSession(session_id=SESSION_ID);b.start_recorded()
        with patch.object(b.policies,'recommend',return_value=[]):b.run()
        self.assertEqual(a.observations,b.observations);self.assertEqual(a.raw_records,b.raw_records)
    def test_recorded_mode_is_separate_from_historical_mock_and_live(self):
        p=ReceiverPlayback();v=p.command('mode',RECORDED)
        self.assertEqual(set(v['source_modes']),{MOCK,HISTORICAL,RECORDED,LIVE})
        self.assertEqual(v['summary']['source_mode'],RECORDED);self.assertEqual(v['summary']['evidence_label'],RECORDED_LABEL)
        self.assertEqual(v['receiver']['connection'],'DISCONNECTED');p.close()
    def test_recorded_pause_reset_finish(self):
        now=[0];p=ReceiverPlayback(clock=lambda:now[0],recorded=True);now[0]=1
        self.assertEqual(p.state()['summary']['consumed_events'],4);p.command('pause');now[0]=10
        self.assertEqual(p.state()['summary']['consumed_events'],4);p.command('resume');now[0]=11
        self.assertEqual(p.state()['summary']['consumed_events'],8)
        self.assertEqual(p.command('reset')['summary']['consumed_events'],0)
        self.assertEqual(p.command('finish')['summary']['accepted_legacy_data'],15);p.close()
    def test_speed_changes_presentation_not_saved_values_or_timestamps(self):
        a=ReceiverPlayback(recorded=True);b=ReceiverPlayback(recorded=True);b.command('speed',10)
        a.command('finish');b.command('finish');self.assertEqual(a.session.observations,b.session.observations);a.close();b.close()
    def test_legacy_and_phase8a_modes_survive_switching(self):
        p=ReceiverPlayback(recorded=True);p.command('finish')
        for mode in (MOCK,HISTORICAL):
            p.command('mode',mode);v=p.command('window');self.assertEqual(v['summary']['source_mode'],mode);self.assertEqual(v['summary']['window_count'],1)
        p.command('mode',LIVE);self.assertEqual(p.command('mock')['receiver']['connection'],'MOCK TEST')
        p.session.run();self.assertEqual(p.session.view()['summary']['received'],4);p.close()
    def test_no_hardware_command_or_mock_mislabel_in_recorded_mode(self):
        p=ReceiverPlayback(recorded=True)
        for command in ['connect','write','flash','configure','port','mock']:
            with self.subTest(command=command),self.assertRaises(ValueError):p.command(command)
        p.close();self.assertEqual(self.blocked,[])
    def test_console_reports_actual_fields_unknown_pdr_and_offline_provenance(self):
        with patch('sys.stdout',new_callable=io.StringIO) as out:s=recorded_console()
        self.assertEqual(s['received'],15)
        for text in [RECORDED_LABEL,RECORDED_NOTICE,'DISCONNECTED','VERIFIED PDR: UNKNOWN',LINE.decode()]:self.assertIn(text,out.getvalue())
    def test_html_reuses_original_assets_and_has_recorded_controls(self):
        html=index_html().decode();self.assertIn('/app.js',html);self.assertIn('/style.css',html)
        self.assertIn('RECORDED_SERIAL_CAPTURE',html);self.assertIn('recorded-rows',html)
    def test_http_recorded_end_to_end(self):
        p=ReceiverPlayback(recorded=True);server=make_server(p,port=0)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            request=Request(f'http://127.0.0.1:{server.server_port}/api/control',data=b'{"command":"finish"}',headers={'Content-Type':'application/json'})
            with urlopen(request) as response:v=json.load(response)
            self.assertEqual(v['summary']['accepted_legacy_data'],15);self.assertEqual(v['receiver']['connection'],'DISCONNECTED')
            self.assertIsNone(v['summary']['verified_pdr'])
        finally:server.shutdown();server.server_close();thread.join();p.close()
    def test_full_replay_is_reproducible(self):
        self.assertEqual(documents(replay()),documents(replay()))


if __name__=='__main__':unittest.main()
