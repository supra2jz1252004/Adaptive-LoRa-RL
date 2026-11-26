import copy
import importlib
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from Application.Shadow import MOCK, HISTORICAL
from Application.Shadow.integrity import ROOT, model_hashes
from Application.Shadow.guards import offline_guard
from Application.Shadow.receiver_parser import ReceiverTelemetryParser, TelemetryError, UnsupportedTelemetry, LineFramer
from Application.Shadow.receiver_transport import ReadResult, MockSerialTransport, ReadOnlySerialTransport
from Application.Shadow.receiver_safety import HardwareAuthorization, load_settings
from Application.Shadow.receiver_events import ReceiverEventAdapter, validate_receiver_event, MOCK_LABEL, LIVE
from Application.Shadow.receiver_fixtures import demonstration, rx, boot, state, BOOT_A, BOOT_B
from Application.Shadow.receiver_session import LiveShadowSession
from Application.Shadow.receiver_dashboard import ReceiverPlayback, make_server, index_html, console
from Application.Shadow.receiver_export import documents, save
from Application.Shadow.events import FIELDS, validate as validate_8a


def session(records=None):
    s=LiveShadowSession()
    s.start_mock(demonstration() if records is None else records)
    return s


def data(raw,elapsed=0): return ReadResult('DATA',elapsed,raw+b'\n')


class ParserTests(unittest.TestCase):
    def setUp(self): self.p=ReceiverTelemetryParser()
    def test_rx_fields_and_unknown_packet_id(self):
        r=self.p.parse(rx());self.assertEqual((r['payload_bytes'],r['payload_hex'],r['rssi_dbm'],r['snr_db']),(2,'5050',-80,7.25))
        self.assertIsNone(r['packet_id']);self.assertIsNone(r['device_id'])
    def test_boot_fields(self):
        r=self.p.parse(boot());self.assertEqual(r['boot_id'],BOOT_A);self.assertIsNone(r['config_id'])
    def test_config_status(self):
        r=self.p.parse(state());self.assertEqual((r['config_id'],r['revision'],r['role']),(1,1,1))
    def test_all_catalog_state_tuples(self):
        from Application.Environment.actions import action
        for i in range(1,73):
            c=action(i);raw=f"STATE,0123456789ab,{BOOT_A},{i},0,{c['sf']},{c['bandwidth_khz']},{c['coding_rate_denominator']},{c['tx_power_dbm']},ROLE=0".encode()
            with self.subTest(config=i): self.assertEqual(self.p.parse(raw)['config_id'],i)
    def test_diagnostics(self):
        for raw in [b'REG,01,81',b'STOPPED,USER',b'ERROR,RADIO_INIT_FAILED',b'POST_BEGIN_DEFAULTS,PRE_MSB=00,PRE_LSB=08,HOP=00,IQ=27,IQ2=1d']:
            with self.subTest(raw=raw): self.assertIsNone(self.p.parse(raw)['rssi_dbm'])
    def test_invalid_signals(self):
        for raw in [rx(rssi=-165),rx(rssi=92),rx(snr='nan'),rx(snr='inf'),rx(snr='32.00'),rx(snr='-32.25'),rx(snr='1.10'),rx(snr='')]:
            with self.subTest(raw=raw),self.assertRaises(TelemetryError): self.p.parse(raw)
    def test_signal_boundaries(self):
        for raw in [rx(rssi=-164,snr='-32.00'),rx(rssi=91,snr='31.75')]: self.p.parse(raw)
    def test_missing_fields(self):
        for i in range(1,8):
            fields=rx().split(b',');fields[i]=b''
            with self.subTest(field=i),self.assertRaises(TelemetryError): self.p.parse(b','.join(fields))
    def test_field_counts(self):
        for raw in [rx()+b',extra',b','.join(rx().split(b',')[:-1]),state()+b',extra',b'BOOT',b'REG,01',b'ERROR,']:
            with self.subTest(raw=raw),self.assertRaises(TelemetryError): self.p.parse(raw)
    def test_encoding_and_controls(self):
        for raw in [b'\xff',rx()+b'\r',rx()+b'\x00',b'',b'x'*2049]:
            with self.subTest(raw=raw[:30]),self.assertRaises(TelemetryError): self.p.parse(raw)
    def test_unknown_protocol_and_tx_not_receiver(self):
        for raw in [b'DATA,1',b'TX_DONE,1,2,3',b'ARMED,ONE_BATCH_ONLY',boot().replace(b'0.1.1',b'0.2.0')]:
            with self.subTest(raw=raw),self.assertRaises(UnsupportedTelemetry): self.p.parse(raw)
    def test_payload_length(self):
        for raw in [rx().replace(b',2,',b',3,'),rx(payload=''),rx(payload='aa'*256),rx().replace(b'HEX=5050',b'HEX=zzzz')]:
            with self.subTest(raw=raw[:60]),self.assertRaises(TelemetryError): self.p.parse(raw)
    def test_tuple_config_and_identity(self):
        for raw in [rx(config=0),rx(config=73),rx(boot='a'),state().replace(b',7,125',b',8,125'),state().replace(b'ROLE=1',b'ROLE=3')]:
            with self.subTest(raw=raw),self.assertRaises(TelemetryError): self.p.parse(raw)
    def test_partial_crlf(self):
        f=LineFramer();self.assertEqual(f.feed(rx()[:30]),[])
        frames=f.feed(rx()[30:]+b'\r\n');self.assertEqual(self.p.parse(frames[0].data)['kind'],'RX')
    def test_overflow_no_suffix_injection(self):
        f=LineFramer(128);frames=f.feed(b'x'*200+rx()+b'\n'+rx()+b'\n')
        self.assertEqual(len(frames),2);self.assertIsNotNone(frames[0].error);self.assertEqual(frames[1].data,rx())
    def test_flush_does_not_join_connections(self):
        f=LineFramer();f.feed(b'RX,partial');self.assertIn('Incomplete',f.flush()[0].error)
        self.assertEqual(f.feed(b'suffix\n')[0].data,b'suffix')


class EventTests(unittest.TestCase):
    def setUp(self):
        self.e=ReceiverEventAdapter().convert(ReceiverTelemetryParser().parse(rx()),1,'host:test',0,1,'MOCK_SERIAL')
    def test_phase8a_field_compatibility_versioned_semantics(self):
        self.assertEqual(set(self.e),FIELDS);self.assertEqual(self.e['event_schema'],'8B.0')
        with self.assertRaises(ValueError):validate_8a(self.e)
        self.assertEqual(validate_receiver_event(self.e),self.e)
    def test_nullable_measurement_provenance(self):
        self.assertIsNone(self.e['packet_id']);self.assertIsNone(self.e['timestamp'])
        self.assertFalse(self.e['is_attempt']);self.assertFalse(self.e['window_admissible']);self.assertTrue(self.e['received'])
    def test_reject_manufactured_denominator_or_signal(self):
        for key,value in [('is_attempt',True),('packet_id',1),('rssi_dbm',-50),('denominator_status','VERIFIED'),('source_mode',MOCK),('closed_window',{})]:
            changed=copy.deepcopy(self.e);changed[key]=value
            with self.subTest(field=key),self.assertRaises(ValueError):validate_receiver_event(changed)
    def test_source_record_forgery_rejected(self):
        self.e['source_record']['rssi_dbm']=-10
        with self.assertRaises(ValueError):validate_receiver_event(self.e)
    def test_unknown_config_diagnostic(self):
        e=ReceiverEventAdapter().convert(ReceiverTelemetryParser().parse(b'REG,01,81'),1,'host:test',0,0,'MOCK_SERIAL')
        self.assertIsNone(e['configuration']);self.assertIsNone(e['received'])
    def test_labels_cannot_be_swapped_without_explicit_origin(self):
        self.assertEqual(self.e['evidence_label'],MOCK_LABEL)
        self.e['evidence_label']='real'
        with self.assertRaises(ValueError):validate_receiver_event(self.e)


class SafetyTests(unittest.TestCase):
    def grant(self,**kwargs):
        values=dict(port='COM999',confirmation_reference='UNIT TEST ONLY',receiver_only=True,reset_risk_accepted=True,expires_at=200)
        values.update(kwargs);return HardwareAuthorization(**values)
    def test_default_gate_precedes_import_factory(self):
        with patch('Application.Shadow.receiver_transport.importlib.import_module') as load:
            t=ReadOnlySerialTransport('COM999')
            with self.assertRaises(PermissionError):t.open()
            load.assert_not_called()
    def test_enabled_without_grant_rejected(self):
        factory=Mock();t=ReadOnlySerialTransport('COM999',hardware_enabled=True,serial_factory=factory)
        with self.assertRaises(PermissionError):t.open()
        factory.assert_not_called()
    def test_grant_constraints(self):
        for change in [dict(port='COM998'),dict(expires_at=99),dict(expires_at=999),dict(reset_risk_accepted=False),dict(receiver_only=False),dict(confirmation_reference='')]:
            factory=Mock();t=ReadOnlySerialTransport('COM999',hardware_enabled=True,authorization=self.grant(**change),clock=lambda:100,serial_factory=factory)
            with self.subTest(change=change),self.assertRaises(PermissionError):t.open()
            factory.assert_not_called()
    def test_explicit_port_only(self):
        for port in [None,'','auto','COM0','COM11\n','/dev/ttyUSB0',True]:
            with self.subTest(port=port),self.assertRaises(ValueError):ReadOnlySerialTransport(port)
    def test_boolean_gate_not_truthy(self):
        factory=Mock();t=ReadOnlySerialTransport('COM999',hardware_enabled=1,authorization=self.grant(),serial_factory=factory)
        with self.assertRaises(PermissionError):t.open()
        factory.assert_not_called()
    def test_fake_open_presets_and_no_writes(self):
        fake=Mock();fake.is_open=True
        def opening():
            self.assertFalse(fake.dtr);self.assertFalse(fake.rts);self.assertEqual(fake.port,'COM999')
        fake.open.side_effect=opening;factory=Mock(return_value=fake)
        t=ReadOnlySerialTransport('COM999',hardware_enabled=True,authorization=self.grant(),clock=lambda:100,serial_factory=factory)
        t.open();self.assertIsNone(factory.call_args.kwargs['port']);self.assertEqual(factory.call_args.kwargs['timeout'],.25)
        with self.assertRaises(PermissionError):t.write(b'STATUS')
        fake.write.assert_not_called();t.close();fake.close.assert_called_once()
        with self.assertRaises(PermissionError):t.open()
    def test_fake_read_timeout_and_bound(self):
        now=[100];fake=Mock(is_open=True);fake.read.return_value=b''
        t=ReadOnlySerialTransport('COM999',hardware_enabled=True,authorization=self.grant(),clock=lambda:now[0],serial_factory=lambda **k:fake)
        t.open();self.assertEqual(t.read().kind,'TIMEOUT');now[0]=131
        self.assertEqual(t.read().kind,'END');fake.close.assert_called_once();self.assertEqual(fake.read.call_count,1)
    def test_fake_disconnect_no_reconnect(self):
        fake=Mock(is_open=True);fake.read.side_effect=OSError('UNPLUGGED')
        t=ReadOnlySerialTransport('COM999',hardware_enabled=True,authorization=self.grant(),clock=lambda:100,serial_factory=lambda **k:fake)
        t.open();self.assertEqual(t.read().kind,'DISCONNECTED')
        with self.assertRaises(ValueError):t.read()
        self.assertEqual(fake.open.call_count,1)
    def test_failed_open_consumes_grant_and_closes(self):
        fake=Mock();fake.open.side_effect=OSError('FAKE FAILURE')
        t=ReadOnlySerialTransport('COM999',hardware_enabled=True,authorization=self.grant(),clock=lambda:100,serial_factory=lambda **k:fake)
        with self.assertRaises(OSError):t.open()
        fake.close.assert_called_once()
        with self.assertRaises(PermissionError):t.open()
    def test_mock_write_prohibited(self):
        t=MockSerialTransport([])
        with self.assertRaises(PermissionError):t.write(b'anything')
    def test_application_session_cannot_enable_hardware(self):
        s=LiveShadowSession();t=ReadOnlySerialTransport('COM999')
        with self.assertRaises(PermissionError):s.start_approved_receiver(t)
        self.assertEqual(s.connection,'DISCONNECTED')
    def test_config_cannot_enable_stage_b(self):
        self.assertIs(load_settings()['hardware_enabled'],False)
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder);(p/'Configuration').mkdir();c=load_settings();c['hardware_enabled']=True
            (p/'Configuration/phase8b.json').write_text(json.dumps(c))
            with self.assertRaises(ValueError):load_settings(p)
    def test_reload_and_demo_under_hardware_training_guards(self):
        with offline_guard() as attempts:
            import Application.Shadow.receiver_transport as module
            # Parsing and mock operation, not a serial constructor, supply the demo.
            s=session();s.run();s.policies.verify_unchanged();self.assertEqual(attempts,[])


class SessionTests(unittest.TestCase):
    def test_default_disconnected_unknowns(self):
        s=LiveShadowSession();v=s.view();self.assertEqual(v['receiver']['connection'],'DISCONNECTED')
        self.assertIsNone(v['summary']['verified_pdr']);self.assertIsNone(v['observed_configuration']);self.assertFalse(s.step())
    def test_fixture_counts_signals_errors(self):
        s=session();v=s.run();self.assertEqual(v['summary']['received'],4)
        self.assertEqual(v['summary']['duplicates'],1);self.assertEqual(v['summary']['rejected_lines'],6)
        self.assertAlmostEqual(v['summary']['mean_rssi_dbm'],(-80-91-115-75)/4)
        self.assertEqual(v['summary']['source_origin'],'MOCK_SERIAL')
    def test_no_denominator_or_losses_after_gap(self):
        s=session([data(rx()),ReadResult('TIMEOUT',10000),data(rx(10000000000),10001)])
        v=s.run();self.assertEqual(v['summary']['received'],2)
        for key in ['attempts','losses','verified_pdr','current_loss_burst','transmission_energy','switching_overhead']:
            self.assertIsNone(v['summary'][key])
    def test_duplicate_exact_but_identical_payload_new_time_counts(self):
        s=session([data(rx()),data(rx(),1),data(rx(2000000),2)])
        s.run();self.assertEqual(len(s.observations),2);self.assertEqual(s.duplicate_count,1)
    def test_boot_change_separates_intervals(self):
        s=session([data(boot()),data(rx(),1),data(boot(BOOT_B),2),data(rx(20,boot=BOOT_B),3)])
        s.run();self.assertEqual(s.boot_id,BOOT_B);self.assertIsNone(s.last_interval)
    def test_clock_backwards_is_not_tx_packet_reset(self):
        s=session([data(rx(200)),data(rx(100),1)])
        s.run();self.assertIsNone(s.last_interval);self.assertEqual(len(s.observations),2)
        self.assertTrue(any('clock moved backwards' in e['data'].get('reason','') for e in s.events))
    def test_timeout_status(self):
        s=session([data(rx()),ReadResult('TIMEOUT',20)]);s.step();s.step()
        self.assertEqual(s.telemetry,'NO TELEMETRY');self.assertEqual(s.connection,'MOCK TEST')
    def test_disconnect_clears_config_partial_and_identity(self):
        s=session([data(state()),ReadResult('DATA',1,b'RX,partial'),ReadResult('DISCONNECTED',2)])
        for _ in range(3):s.step()
        self.assertIsNone(s.observed);self.assertIsNone(s.boot_id);self.assertEqual(s.connection,'CONNECTION LOST')
        self.assertEqual(s.rejected,1)
    def test_reconnect_simulation_not_real_connected(self):
        s=session([ReadResult('DISCONNECTED',0),ReadResult('RECONNECTED',1),data(rx(),2)])
        for _ in range(3):s.step();self.assertNotEqual(s.connection,'CONNECTED')
        self.assertEqual(len(s.observations),1)
    def test_partial_messages_are_not_early_receptions(self):
        s=session([ReadResult('DATA',0,rx()[:30]),ReadResult('DATA',1,rx()[30:]+b'\n')])
        s.step();self.assertEqual(len(s.observations),0);s.step();self.assertEqual(len(s.observations),1)
    def test_no_future_fields_or_events(self):
        s=session();s.step();self.assertIsNone(s.boot_id);self.assertIsNone(s.observed);self.assertEqual(len(s.observations),0)
        self.assertNotIn(BOOT_A,json.dumps(s.view()))
    def test_policy_fail_closed_even_after_many_rx(self):
        s=session([data(rx(i*1000000),i) for i in range(20)]);s.run()
        self.assertEqual(s.recommendations[0]['recommended_configuration'],27)
        self.assertTrue(all(r['reason']=='INSUFFICIENT EVIDENCE' and r['recommended_configuration'] is None for r in s.recommendations[1:]))
        self.assertTrue(all(r['hypothetical_policy_pdr'] is None and not r['applied'] for r in s.recommendations))
    def test_models_unchanged(self):
        before=model_hashes();s=session();s.run();s.policies.verify_unchanged();self.assertEqual(before,model_hashes())
    def test_policies_do_not_drive_source(self):
        a=session();b=session()
        with patch.object(b.policies,'recommend',return_value=[]):b.run()
        a.run();self.assertEqual(a.observations,b.observations)
    def test_view_copy_and_end_idempotence(self):
        s=session();s.run();n=len(s.events);s.view()['summary']['received']=999
        s.close();self.assertFalse(s.step());self.assertEqual(len(s.events),n);self.assertEqual(len(s.observations),4)
    def test_transport_chronology_validation(self):
        with self.assertRaises(ValueError):MockSerialTransport([data(rx(),2),data(rx(),1)])
        with self.assertRaises(ValueError):ReadResult('DATA',float('nan'))
    def test_unknown_config_and_packet_numbering_not_filled(self):
        s=session([data(rx().replace(b',1,1000000',b',,1000000'))]);s.run()
        self.assertEqual(len(s.observations),0);self.assertIsNone(s.observed)
    def test_session_limit_closes(self):
        s=session();s.settings['maximum_session_records']=1;s.step();self.assertFalse(s.step());self.assertTrue(s.ended)


class DashboardTests(unittest.TestCase):
    def test_live_selection_is_disconnected(self):
        p=ReceiverPlayback();p.command('mode',MOCK);v=p.command('mode',LIVE)
        self.assertEqual(v['receiver']['connection'],'DISCONNECTED');self.assertIsNone(p.session.transport)
        with self.assertRaises(ValueError):p.command('start')
    def test_mock_pause_resume_reset(self):
        now=[0];p=ReceiverPlayback(clock=lambda:now[0]);p.command('mock');now[0]=3
        self.assertEqual(p.state()['summary']['consumed_events'],3);p.command('pause');now[0]=50
        self.assertEqual(p.state()['summary']['consumed_events'],3);p.command('resume');now[0]=51
        self.assertEqual(p.state()['summary']['consumed_events'],4)
        v=p.command('reset');self.assertEqual(v['summary']['consumed_events'],0);self.assertIsNone(p.session.transport)
    def test_existing_offline_modes(self):
        p=ReceiverPlayback()
        for mode in (MOCK,HISTORICAL):
            p.command('mode',mode);v=p.command('window');self.assertEqual(v['summary']['source_mode'],mode)
            self.assertEqual(v['summary']['window_count'],1)
    def test_no_hardware_commands_or_parameters(self):
        p=ReceiverPlayback()
        for command in ('connect','port','write','configure','flash','train'):
            with self.subTest(command=command),self.assertRaises(ValueError):p.command(command,'COM999')
        with self.assertRaises(ValueError):p.command('mock',dict(hardware_enabled=True))
    def test_console_and_provenance(self):
        with patch('sys.stdout',new_callable=io.StringIO) as out:summary=console()
        self.assertIn('VERIFIED PDR: UNKNOWN',out.getvalue());self.assertIn('MOCK SERIAL TEST',out.getvalue())
        self.assertEqual(summary['received'],4)
    def test_ui_extension_preserves_assets(self):
        html=index_html().decode();self.assertIn('LIVE_RECEIVER',html);self.assertIn('/app.js',html)
        self.assertIn('Run mock serial fixture',html);self.assertNotIn('Phase 8B not started',html)
    def test_diagnostic_does_not_hide_last_reported_tuple(self):
        s=session([data(state()),data(b'REG,01,81',1)]);s.run()
        self.assertEqual(s.view()['observed_tuple']['catalog_id'],1)
    def test_http_state_control_and_guards(self):
        p=ReceiverPlayback();server=make_server(p,port=0)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        url=f'http://127.0.0.1:{server.server_port}'
        try:
            with urlopen(url+'/') as response:self.assertIn(b'receiver.js',response.read())
            req=Request(url+'/api/control',data=b'{"command":"mock"}',headers={'Content-Type':'application/json'})
            with urlopen(req) as response:self.assertEqual(json.load(response)['receiver']['connection'],'MOCK TEST')
            req=Request(url+'/api/control',data=b'{"command":"connect"}',headers={'Content-Type':'application/json'})
            with self.assertRaises(HTTPError) as error:urlopen(req)
            self.assertEqual(error.exception.code,400)
            req=Request(url+'/api/state',headers={'Origin':'https://example.invalid'})
            with self.assertRaises(HTTPError) as error:urlopen(req)
            self.assertEqual(error.exception.code,403)
        finally:server.shutdown();server.server_close();thread.join();p.close()
    def test_nonlocal_binding_rejected(self):
        with self.assertRaises(ValueError):make_server(ReceiverPlayback(),host='0.0.0.0',port=0)
    def test_export_reproducible_and_no_future(self):
        a=session();a.step();partial=documents(a)
        self.assertNotIn(BOOT_A.encode(),partial['receiver_events.jsonl'])
        b=session();b.run();a.run();self.assertEqual(documents(a),documents(b))
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve();first=save(a,root);self.assertEqual(first,save(a,root))
            target=root/first['path']/'summary.json';target.write_text('tampered')
            with self.assertRaises(ValueError):save(a,root)


class ReleaseTests(unittest.TestCase):
    def test_prior_files_and_archives_preserved(self):
        from Application.Shadow.receiver_integrity import preservation
        p=preservation();self.assertEqual((p['protected_files'],p['archived_living_files']),(2029,9))
    def test_new_sources_bound(self):
        from Application.Shadow.receiver_integrity import source_hashes
        hashes=source_hashes()
        for name in ['Application/Shadow/receiver_transport.py','Application/Shadow/static/receiver.js',
                     'Configuration/phase8b.json','Tools/Diagnostics/run_phase8b_tests.py']:
            self.assertIn(name,hashes)
    def test_publication_refuses_failed_tests(self):
        from Application.Shadow.receiver_publication import publish
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'bad.json';path.write_text(json.dumps(dict(success=False)))
            with self.assertRaises(ValueError):publish(ROOT,path)
    def test_publication_refuses_stale_source_report(self):
        from Application.Shadow.receiver_publication import publish
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'stale.json';path.write_text(json.dumps(dict(success=True,source_sha256={})))
            with self.assertRaises(ValueError):publish(ROOT,path)
    def test_no_real_receiver_provenance_in_mock_export(self):
        s=session();s.run();files=documents(s)
        self.assertNotIn(b'LIVE RECEIVER OBSERVATION',b''.join(files.values()))
        p=json.loads(files['provenance.json']);self.assertFalse(p['hardware_access']);self.assertEqual(p['stage_b'],'NOT AUTHORIZED')
    def test_keyboard_interrupt_fake_open_closes(self):
        fake=Mock();fake.open.side_effect=KeyboardInterrupt
        grant=HardwareAuthorization('COM999','UNIT TEST ONLY',True,True,200)
        t=ReadOnlySerialTransport('COM999',hardware_enabled=True,authorization=grant,clock=lambda:100,serial_factory=lambda **k:fake)
        with self.assertRaises(KeyboardInterrupt):t.open()
        fake.close.assert_called_once()
