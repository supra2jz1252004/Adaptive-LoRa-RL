import copy,hashlib,json,math,shutil,subprocess,tempfile,unittest
from pathlib import Path
from fractions import Fraction
from Application.Configuration_Control.catalog import CATALOG,by_id,PROVISIONAL_CORE_IDS,PROVISIONAL_CONTRAST_IDS
from Application.PHY.airtime import Phy,calculate,required_ldro,legacy_ldro,scheduling
from Application.PHY.payloads import data_packet,control_packet,data_examples
from Application.PHY.cost import CurrentAssumption,transmit_energy,energy_per_delivery,rf_output_mw,current_scenarios,nominal_current,control_exchange
from Application.PHY.registers import expected,compare_readback
from Application.PHY.tx_evidence import TxAttempt,inspect_records
ROOT=Path(__file__).resolve().parents[2]

class AirtimeTests(unittest.TestCase):
    def test_worked_reference_sf7_20bytes(self):
        r=calculate(Phy(7,125000,5),20)
        self.assertEqual(r.symbol_s,Fraction(128,125000));self.assertEqual(r.payload_symbols,43)
        self.assertEqual(r.total_s,Fraction(56576,1000000))
    def test_worked_reference_sf12_20bytes(self):
        r=calculate(Phy(12,125000,5),20)
        self.assertEqual(r.payload_symbols,28);self.assertEqual(r.total_s,Fraction(1318912,1000000))
    def test_worked_reference_sf12_44bytes(self):
        self.assertEqual(calculate(Phy(12,125000,5),44).total_s,Fraction(2138112,1000000))
        self.assertEqual(calculate(Phy(12,125000,7),44).total_s,Fraction(2727936,1000000))
    def test_manufacturer_ldro_boundary_exact(self):
        for sf,bw in [(11,125000),(12,250000)]:
            self.assertEqual(Fraction((1<<sf)*1000,bw),Fraction(2048,125))
            self.assertTrue(required_ldro(sf,bw));self.assertFalse(legacy_ldro(sf,bw))
    def test_affected_and_unaffected_catalog_tuples(self):
        bad=[c.config_id for c in CATALOG if required_ldro(c.sf,c.bandwidth_khz*1000)!=legacy_ldro(c.sf,c.bandwidth_khz*1000)]
        self.assertEqual(bad,list(range(49,55))+list(range(67,73)))
        self.assertEqual(sum(required_ldro(c.sf,c.bandwidth_khz*1000) for c in CATALOG),18)
    def test_forced_ldro_is_visible_and_not_certified(self):
        r=calculate(Phy(11,125000,5,ldro=False),44);correct=calculate(Phy(11,125000,5),44)
        self.assertFalse(r.ldro_requirement_met);self.assertLess(r.total_s,correct.total_s)
    def test_payload_boundaries_monotonic_across_entire_catalog(self):
        for c in CATALOG:
            values=[calculate(Phy.catalog(c),n).total_s for n in range(1,256)]
            self.assertEqual(values,sorted(values))
    def test_payload_symbol_quantization(self):
        a=calculate(Phy(7,125000,5),2);b=calculate(Phy(7,125000,5),3)
        self.assertEqual(a.total_s,b.total_s)
        self.assertTrue(any(calculate(Phy(7,125000,5),n).payload_symbols>calculate(Phy(7,125000,5),n-1).payload_symbols for n in range(2,20)))
    def test_header_crc_and_coding_rate_options(self):
        base=calculate(Phy(9,125000,5),32)
        for crc,implicit in [(False,False),(True,True),(False,True)]:
            self.assertLessEqual(calculate(Phy(9,125000,5,crc=crc,implicit_header=implicit),32).total_s,base.total_s)
        self.assertLess(base.total_s,calculate(Phy(9,125000,8),32).total_s)
    def test_preamble_contribution_is_linear(self):
        a=calculate(Phy(8,250000,7,preamble_symbols=8),32);b=calculate(Phy(8,250000,7,preamble_symbols=20),32)
        self.assertEqual(b.total_s-a.total_s,12*a.symbol_s)
    def test_reject_outside_verified_model_domain(self):
        for args in [(6,125000,5),(13,125000,5),(7,125,5),(7,125000,4),(True,125000,5)]:
            with self.subTest(args=args),self.assertRaises(ValueError):Phy(*args)
        for n in [0,256,-1,1.5,True]:
            with self.subTest(n=n),self.assertRaises(ValueError):calculate(Phy(7,125000,5),n)
    def test_serial_overhead_is_separate_from_rf_airtime(self):
        a=calculate(Phy(12,125000,7),64);s=scheduling(a.total_s)
        self.assertGreater(s['nominal_epoch_period_s'],2)
        self.assertAlmostEqual(s['nominal_epoch_period_s'],float(a.total_s)+.45)
        self.assertGreater(scheduling(a.total_s,other_overhead_s=.1)['nominal_epoch_period_s'],s['nominal_epoch_period_s'])
    def test_fast_phy_is_nominally_interval_limited(self):
        self.assertEqual(scheduling(calculate(Phy(7,125000,5),32).total_s)['nominal_epoch_frequency_hz'],.5)
    def test_invalid_scheduling_assumptions_rejected(self):
        for value in [0,float('nan'),float('inf'),-1,True]:
            with self.subTest(value=value),self.assertRaises(ValueError):scheduling(value)

class PayloadCostTests(unittest.TestCase):
    def test_exact_data_serialization_no_rf_newline_or_usb_fields(self):
        raw=data_packet(by_id(1),25)
        self.assertEqual(raw,b'PKT,25,7,125,5,10,0,NA,NA,0');self.assertNotIn(b'RSSI',raw);self.assertNotIn(b'\n',raw)
    def test_gps_decimal_strings_and_id_digits_affect_byte_count(self):
        a=data_packet(by_id(1),9);b=data_packet(by_id(1),10)
        self.assertEqual(len(b),len(a)+1)
        gps=data_packet(by_id(1),10,latitude_text='16.493990',longitude_text='80.501099',satellites=8)
        self.assertEqual(gps,b'PKT,10,7,125,5,10,1,16.493990,80.501099,8')
    def test_sf_two_digits_and_bounded_payloads(self):
        self.assertEqual(len(data_packet(by_id(37),1)),len(data_packet(by_id(1),1))+1)
        self.assertTrue(all(len(raw)<255 for c in CATALOG for raw in data_examples(c).values()))
    def test_control_serializations_all_branches(self):
        self.assertEqual(control_packet('CFG',1,by_id(1)),b'CFG,1,7,125,5,10')
        self.assertEqual(control_packet('DONE',2**32-1),b'DONE,4294967295')
        self.assertEqual(len(control_packet('REJECT',1)),8)
    def test_reject_bad_payload_inputs(self):
        with self.assertRaises(ValueError):data_packet(by_id(1),-1)
        with self.assertRaises(ValueError):data_packet(by_id(1),1,latitude_text='91.000000',longitude_text='1.000000')
        with self.assertRaises(ValueError):control_packet('SET',1)
        with self.assertRaises(ValueError):control_packet('CFG',1)
    def test_rf_output_is_distinct_from_electrical_input(self):
        self.assertEqual(rf_output_mw(10),10)
        self.assertAlmostEqual(rf_output_mw(17),50.1187233627)
        self.assertAlmostEqual(transmit_energy(1,nominal_current(by_id(3))),.297)
    def test_no_unjustified_electrical_curve_at_10_or_14dbm(self):
        self.assertIsNone(nominal_current(by_id(1)));self.assertIsNone(nominal_current(by_id(2)))
        self.assertIsNone(transmit_energy(.1))
    def test_current_sensitivity_labeled_and_same_across_powers(self):
        scenarios=current_scenarios();self.assertEqual([s.current_a for s in scenarios],[.06,.09,.12])
        self.assertTrue(all(s.classification=='SENSITIVITY_ASSUMPTION' for s in scenarios))
        for s,energy in zip(scenarios,[.0198,.0297,.0396]):self.assertAlmostEqual(transmit_energy(.1,s),energy)
    def test_energy_success_ratio_zero_unknown_and_valid_cases(self):
        self.assertIsNone(energy_per_delivery(.1,0));self.assertIsNone(energy_per_delivery(.1,None))
        self.assertAlmostEqual(energy_per_delivery(.1,.5),.2)
        with self.assertRaises(ValueError):energy_per_delivery(.1,1.1)
    def test_no_measured_or_complete_node_claim_without_data(self):
        with self.assertRaises(ValueError):CurrentAssumption(3.3,.1,'RADIO_TX_ONLY','MEASURED','no measurement')
        with self.assertRaises(ValueError):CurrentAssumption(3.3,.1,'COMPLETE_NODE_MEASURED_PROFILE','SENSITIVITY_ASSUMPTION','no measurement')
    def test_control_copies_and_elapsed_not_confused(self):
        rows,s=control_exchange(by_id(1),1);self.assertEqual(s['success_packet_copies'],9)
        self.assertEqual(s['aggregate_post_send_delay_ms'],405);self.assertIsNone(s['elapsed_handshake_ms'])
        self.assertEqual(sum(r['copies'] for r in rows),11)
    def test_register_predictions_are_not_measurements(self):
        self.assertTrue(all(r['status']=='UNKNOWN' for r in compare_readback(by_id(49),{})))
        self.assertEqual(expected(by_id(49))['26'],12);self.assertEqual(expected(by_id(49),corrected=False)['26'],4)
    def test_register_masks_preserve_timeout_bits(self):
        registers=expected(by_id(1));registers['1e']|=3
        self.assertTrue(all(r['status']=='MATCH' for r in compare_readback(by_id(1),registers)))
    def test_catalog_and_proposal_unchanged(self):
        self.assertEqual(len(CATALOG),72);self.assertEqual(len(PROVISIONAL_CORE_IDS),18)
        self.assertEqual(PROVISIONAL_CONTRAST_IDS,(9,18,33,42,66,69))

class TxContractTests(unittest.TestCase):
    def record(self,**kw):
        d=dict(schema_version='tx-attempt-0.1',evidence_domain='SIMULATED',device_id='001122334455',boot_id='a'*32,
               attempt_id=1,config_id=1,config_revision=1,payload_sha256='b'*64,payload_bytes=32,tx_command_us=100,
               tx_done_us=200,send_status='RADIO_TX_DONE',persistence='BATCH_COMMITTED',record_sequence=1,gap_before=False)
        d.update(kw);return TxAttempt(**d)
    def test_tx_done_never_proves_receiver_delivery(self):
        r=inspect_records([self.record()])[0];self.assertTrue(r['durable_completion_candidate']);self.assertFalse(r['receiver_key_match']);self.assertFalse(r['phase2_admission'])
    def test_power_loss_before_durable_commit_stays_unknown(self):
        r=inspect_records([self.record(persistence='RAM_ONLY')])[0]
        self.assertFalse(r['durable_completion_candidate']);self.assertEqual(r['classification'],'UNKNOWN_CENSORED')
    def test_intent_only_is_not_physical_attempt_proof(self):
        r=inspect_records([self.record(send_status='INTENT_ONLY',tx_done_us=None)])[0];self.assertFalse(r['durable_completion_candidate'])
    def test_gap_detected_without_synthesizing_missing_attempts(self):
        rows=inspect_records([self.record(),self.record(attempt_id=5,record_sequence=2,tx_command_us=300,tx_done_us=400)])
        self.assertEqual(len(rows),2);self.assertTrue(rows[1]['gap_before'])
    def test_reset_uses_new_boot_identity(self):
        rows=inspect_records([self.record(),self.record(boot_id='c'*32,tx_command_us=0,tx_done_us=100)])
        self.assertEqual(len(rows),2)
    def test_duplicate_or_backward_clock_rejected(self):
        with self.assertRaises(ValueError):inspect_records([self.record(),self.record()])
        with self.assertRaises(ValueError):self.record(tx_done_us=50)
    def test_config_revision_must_change_with_tuple(self):
        with self.assertRaises(ValueError):inspect_records([self.record(),self.record(attempt_id=2,record_sequence=2,config_id=2)])
    def test_live_and_simulated_domains_retained_and_unadmitted(self):
        rows=inspect_records([self.record(evidence_domain='LIVE_EXPLORATORY')]);self.assertEqual(rows[0]['evidence_domain'],'LIVE_EXPLORATORY');self.assertFalse(rows[0]['phase2_admission'])
    def test_receiver_key_alone_is_insufficient_for_admission(self):
        r=self.record();out=inspect_records([r],[r.key])[0]
        self.assertTrue(out['receiver_key_match']);self.assertFalse(out['phase2_admission'])

class IndependentHostTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.addClassCleanup(cls.temp.cleanup);cls.dir=Path(cls.temp.name)
        cls.compiler=shutil.which('g++')
        if not cls.compiler:raise RuntimeError('Independent source tests require the existing MinGW g++ toolchain; no device compilation is needed.')
    def compile(self,files,includes,name):
        exe=self.dir/(name+'.exe');cmd=[self.compiler,'-std=c++11','-O2']+['-I'+str(p) for p in includes]+[str(p) for p in files]+['-o',str(exe)]
        result=subprocess.run(cmd,capture_output=True,text=True,timeout=45)
        if result.returncode:self.fail(result.stderr)
        return exe
    def test_pinned_semtech_c_reference_exhaustive_catalog_payload_header_crc(self):
        source=ROOT/'Research_References/Phase3/sx1276_vendor_commit.c';raw=source.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),'a080edb0c1a159e65b60fbb042d3a129df8276f2c0644255b583eb659e79650f')
        text=raw.decode();start=text.index('static uint32_t SX1276GetLoRaTimeOnAirNumerator(',text.index('static uint32_t SX1276GetLoRaTimeOnAirNumerator(')+1)
        body_start=text.index('{',start);depth=1;end=body_start+1
        while depth:
            depth+=(text[end]=='{')-(text[end]=='}');end+=1
        fn=text[start:end]
        driver='#include <cstdint>\n#include <iostream>\n'+fn+'''\nint main(){for(int sf=7;sf<=12;sf++)for(int bw=0;bw<2;bw++)for(int cr=1;cr<=4;cr++)for(int pl=1;pl<=255;pl++)for(int ih=0;ih<2;ih++)for(int crc=0;crc<2;crc++)std::cout<<SX1276GetLoRaTimeOnAirNumerator(bw,sf,cr,8,ih,pl,crc)<<"\\n";}'''
        file=self.dir/'vendor_oracle.cpp';file.write_text(driver);exe=self.compile([file],[],'vendor')
        values=iter(map(int,subprocess.check_output([str(exe)],text=True,timeout=30).splitlines()));count=0
        for sf in range(7,13):
            for bw in (125000,250000):
                for cr in range(5,9):
                    for pl in range(1,256):
                        for ih in (False,True):
                            for crc in (False,True):
                                self.assertEqual(calculate(Phy(sf,bw,cr,implicit_header=ih,crc=crc),pl).total_s,Fraction(next(values),bw));count+=1
        self.assertEqual(count,48960);self.assertEqual(list(values),[])
    def probe(self,folder,name):
        stub=ROOT/'Tests/PHY/host_stubs';exe=self.compile([stub/'library_probe.cpp',folder/'src/LoRa.cpp'],[stub,folder/'src'],name)
        return [list(map(int,x.split(','))) for x in subprocess.check_output([str(exe)],text=True,timeout=20).splitlines()]
    def test_actual_original_library_reproduces_exact_12_tuple_defect(self):
        rows=self.probe(ROOT/'Firmware/Stable_Backup/Installed_Libraries/LoRa','original')
        bad=[i for i,de,*_ in rows if bool(de)!=required_ldro(by_id(i).sf,by_id(i).bandwidth_khz*1000)]
        self.assertEqual(bad,list(range(49,55))+list(range(67,73)))
    def test_actual_candidate_library_passes_all72_and_retains_register_bits(self):
        rows=self.probe(ROOT/'Firmware/Phase3_Validation/LoRa_0.8.0_ldro1','candidate');self.assertEqual(len(rows),72)
        for i,de,mc1,mc2,pa in rows:
            e=expected(by_id(i));self.assertEqual((bool(de),mc1,mc2,pa),(bool(e['26']&8),e['1d'],e['1e'],e['09']))
