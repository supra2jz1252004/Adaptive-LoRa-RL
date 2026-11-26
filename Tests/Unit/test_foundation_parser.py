import csv
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest

from Application.Communication.parser import PacketParser
from Application.Communication.scenarios import packet
from Application.Configuration_Control.catalog import CATALOG, PROVISIONAL_CORE_IDS, PROVISIONAL_CONTRAST_IDS, RadioConfig, by_id
from Application.Utilities.errors import PacketParseError, SettingsError
from Application.Utilities.models import BootEvent, DiagnosticEvent
from Application.Utilities.settings import PROJECT_ROOT, Settings, load_settings


class ParserTests(unittest.TestCase):
    def setUp(self):
        self.parser = PacketParser()

    def test_actual_received_rows_parse_without_filtering_weak_signals(self):
        count = 0
        with (PROJECT_ROOT/'Data/Raw/indoor_dataset.csv').open(newline='', encoding='utf-8-sig') as f:
            for row in csv.DictReader(f):
                if row['received'] != '1':
                    continue
                fields = ['DATA', row['packet_id'], row['sf'], row['bandwidth_khz'], row['coding_rate'][-1], row['tx_power_dbm'],
                          row['gps_fix'], row['latitude'], row['longitude'], row['satellites'], row['rssi_dbm'], row['snr_db']]
                parsed = self.parser.parse(','.join(fields))
                self.assertEqual(parsed.packet_id, int(row['packet_id']))
                count += 1
        self.assertEqual(count, 872)

    def test_invalid_signal_values_rejected(self):
        for signal in ['NaN', 'nan', 'inf', '-inf', 'Infinity', '', 'not-a-number', '-100junk', '1e2', ' 0', '−10']:
            for field in ['rssi', 'snr']:
                with self.subTest(signal=signal, field=field), self.assertRaises(PacketParseError):
                    self.parser.parse(packet(1, **{field: signal}))

    def test_register_bounds_and_missing_are_strict(self):
        for rssi, snr in [('-164.01','0'), ('91.01','0'), ('0','-32.01'), ('0','31.76')]:
            with self.subTest(rssi=rssi, snr=snr), self.assertRaises(PacketParseError):
                self.parser.parse(packet(1,rssi,snr))
        self.assertEqual(self.parser.parse(packet(1,'-164','31.75')).rssi_dbm, -164)

    def test_bad_frame_and_encoding_rejected(self):
        for raw in [b'\xff', b'DATA,1\x00', b'DATA,1\nDATA,2', b'DATA,1\r', b'DATA,broken', b'DATAxxx,1', b'CONFIG_BOGUS,1', b'x'*513]:
            with self.subTest(raw=raw[:25]), self.assertRaises(PacketParseError):
                self.parser.parse(raw)

    def test_exact_integer_grammar_and_uint32(self):
        for token in ['-1', '+1', '01', '1.0', '4294967296', '1abc', '١']:
            with self.subTest(token=token), self.assertRaises(PacketParseError):
                self.parser.parse(packet(1).replace(b'DATA,1,', ('DATA,'+token+',').encode()))
        for pid in [0, 1, 2**32-1]:
            self.assertEqual(self.parser.parse(packet(pid)).packet_id, pid)

    def test_gps_fields_and_ranges(self):
        base = packet(1).decode().strip().split(',')
        for fields in [('2','NA','NA','0'), ('0','0','NA','0'), ('1','NA','0','0'), ('1','91','0','0'), ('1','0','181','0'), ('0','NA','NA','256')]:
            with self.subTest(fields=fields), self.assertRaises(PacketParseError):
                self.parser.parse(','.join(base[:6]+list(fields)+base[10:]))
        fields = base[:6]+['1','16.493990','80.501099','0']+base[10:]
        self.assertTrue(self.parser.parse(','.join(fields)).gps_fix)  # asynchronous satellites=0 is retained

    def test_config_events_preserve_index_mismatch_without_peer_claim(self):
        event = self.parser.parse('CONFIG_STATUS,2,7,125,5,10')
        self.assertFalse(event.index_matches_tuple)
        self.assertEqual(event.config.config_id, 1)
        self.assertFalse(event.peer_verified)
        self.assertIsNone(self.parser.parse('CONFIG_QUEUED,CUSTOM,7,125,7,14').reported_index)
        self.assertFalse(self.parser.parse('CONFIG_SYNCED,1,7,125,5,10').peer_verified)

    def test_all_current_machine_event_forms(self):
        for line in ['CONFIG_QUEUED,1,7,125,5,10', 'CONFIG_SENT,123', 'CONFIG_RETRY_NO_READY,123',
                     'CONFIG_WARNING,DONE not heard; applying target,123', 'CONFIG_SYNCED,1,7,125,5,10',
                     'CONFIG_APPLIED_UNCONFIRMED,1,7,125,5,10', 'CONFIG_ERROR,Unknown command: CFG,garbage']:
            self.assertEqual(self.parser.parse(line).name, line.split(',')[0])

    def test_bad_control_events_rejected(self):
        for line in ['CONFIG_STATUS,0,7,125,5,10', 'CONFIG_STATUS,CUSTOM,7,125,5,10', 'CONFIG_STATUS,1,7,125,5,10,extra',
                     'CONFIG_SENT,0', 'CONFIG_SENT,1,extra', 'CONFIG_WARNING,anything,1', 'CONFIG_ERROR,', 'CONFIG_STATUS,1,13,125,5,10']:
            with self.subTest(line=line), self.assertRaises(PacketParseError):
                self.parser.parse(line)

    def test_diagnostics_and_rx_startup_are_distinct(self):
        self.assertIsInstance(self.parser.parse('LoRa Receiver Ready!'), DiagnosticEvent)
        boot = self.parser.parse('LoRa GPS Receiver Starting...')
        self.assertIsInstance(boot, BootEvent)
        self.assertEqual(boot.node, 'rx')


class SettingsCatalogTests(unittest.TestCase):
    def test_all_72_match_preserved_catalog(self):
        with (PROJECT_ROOT/'Data/Derived/configuration_catalog.csv').open(newline='') as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(CATALOG), 72)
        for i, row in enumerate(rows, 1):
            self.assertEqual(by_id(i).as_tuple(), (int(row['sf']), int(row['bandwidth_khz']), int(row['coding_rate'][-1]), int(row['tx_power_dbm'])))
            self.assertEqual(by_id(i).config_id, i)
        self.assertEqual(len(PROVISIONAL_CORE_IDS),18)
        self.assertEqual(len(PROVISIONAL_CONTRAST_IDS),6)

    def test_ldro_issue_kept_visible_for_all_affected_tuples(self):
        self.assertEqual({(c.sf,c.bandwidth_khz) for c in CATALOG if c.ldro_review_required}, {(11,125),(12,250)})

    def test_invalid_settings_cannot_enable_control_or_write_raw(self):
        for kwargs in [dict(mode='LEARN'),dict(mode='REAL'),dict(storage_relative_path='Data/Raw'),dict(storage_relative_path='../outside'),
                       dict(action_space_status='final'),dict(target_pdr=float('nan')),dict(target_pdr=True),dict(serial_port='socket://host:1'),
                       dict(max_inferred_gap=1.5),dict(baudrate=9600),dict(max_line_bytes=True),dict(schema_version=2)]:
            with self.subTest(kwargs=kwargs), self.assertRaises(SettingsError):
                Settings(**kwargs)

    def test_catalog_rejects_nonlegacy_and_bool_ids(self):
        for value in [0,73,True,'1']:
            with self.assertRaises(ValueError): by_id(value)
        with self.assertRaises(ValueError): RadioConfig(7,125,6,10)

    def test_json_duplicate_unknown_and_invalid_root_fail(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'settings.json'
            for data in ['{"mode":"MOCK","mode":"REAL"}', '{"unknown":1}', '[]', '{bad']:
                path.write_text(data)
                with self.subTest(data=data), self.assertRaises(SettingsError): load_settings(path)

    def test_default_settings_are_mock_and_frozen(self):
        settings = load_settings()
        self.assertEqual(settings.mode, 'MOCK')
        self.assertIsNone(settings.serial_port)
        self.assertEqual(settings.action_space_status, 'provisional')
        with self.assertRaises(AttributeError): settings.mode = 'LEARN'
