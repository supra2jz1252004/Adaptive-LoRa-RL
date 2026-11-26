"""Characterize the unchanged recorder without importing its GUI or opening serial.

Known defects are expected failures, not claims of implemented fixes.
Only AST function definitions are loaded; CSV writes and UI are replaced in memory.
"""
import ast, unittest, types, contextlib, io, datetime
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]

class Widget:
    def __init__(self,value=''):self.value=value
    def config(self,**kwargs):pass
    def get(self):return self.value

class LegacyAudit(unittest.TestCase):
    def setUp(self):
        source=ROOT/'Firmware/Stable_Backup/LoRa_Dataset/dataset_recorder.py'
        tree=ast.parse(source.read_text(encoding='utf-8-sig'))
        functions=ast.Module(body=[x for x in tree.body if isinstance(x,ast.FunctionDef)],type_ignores=[])
        self.rows=[];self.now=105.2
        env={'time':types.SimpleNamespace(monotonic=lambda:self.now),'datetime':datetime.datetime,'print':lambda *a,**k:None,'ser':types.SimpleNamespace(is_open=True,in_waiting=0),'TX_INTERVAL_SECONDS':2.,'recording':False,'config_change_pending':False,'current_matrix_index':1,'current_radio_config':dict(index=1,sf=7,bandwidth=125,cr=5,power=10),'live_last_packet_id':500,'live_last_packet_time':100.,'live_last_config':dict(sf='7',bandwidth='125',coding_rate='CR4_5',tx_power='10'),'last_packet_id':None,'last_config':None,'run_expected_first_id':None,'received_count':0,'lost_count':0,'current_run_id':'TEST','current_floor':'14','current_place':'Floor','CSV_FILE':'MEMORY_ONLY'}
        for node in ast.walk(functions):
            if isinstance(node,ast.Name) and (node.id.endswith('_label') or node.id.endswith('_button') or node.id.endswith('_entry')):env[node.id]=Widget('Floor' if node.id=='place_entry' else '14')
        env['messagebox']=types.SimpleNamespace(showerror=lambda *a:None,showwarning=lambda *a:None,showinfo=lambda *a:None,askyesno=lambda *a:False)
        exec(compile(functions,str(source),'exec'),env)
        env['write_row']=lambda r:self.rows.append(r)
        self.e=env

    def packet(self,n=540,**kwargs):
        p=['DATA',str(n),'7','125','5','10','0','NA','NA','0','-100','-5.25']
        for key,value in kwargs.items():p[int(key)]=value
        return p

    def test_all_72_matrix_roundtrips(self):
        for n in range(1,73):
            c=self.e['matrix_config'](n)
            self.assertEqual(self.e['matrix_index_for_config'](c['sf'],c['bandwidth'],c['cr'],c['power']),n)
        self.assertIsNone(self.e['matrix_config'](0));self.assertIsNone(self.e['matrix_config'](73))

    def test_anchor_exists_outside_recording(self):
        self.e['update_live_packet_reference'](self.packet(700))
        self.assertEqual(self.e['live_last_packet_id'],700);self.assertEqual(self.e['live_last_packet_time'],105.2)
        self.assertEqual(self.rows,[])

    def test_start_and_leading_losses(self):
        self.e['start_recording']();self.assertEqual(self.e['run_expected_first_id'],503)
        self.e['save_received_packet'](self.packet(540))
        self.assertEqual(self.e['lost_count'],37);self.assertEqual(self.e['received_count'],1)
        self.assertEqual([r[4] for r in self.rows],list(range(503,541)))

    def test_prestart_rejection(self):
        self.e['start_recording']();self.e['save_received_packet'](self.packet(502))
        self.assertEqual(self.rows,[]);self.assertEqual(self.e['last_packet_id'],502)

    def test_duplicate_ignored(self):
        self.e['last_packet_id']=540
        self.e['save_received_packet'](self.packet(540));self.assertEqual(self.rows,[])

    def test_sequence_gap_and_missing_signal(self):
        self.e['last_packet_id']=537;self.e['last_config']=self.e['live_last_config']
        self.e['save_received_packet'](self.packet(540))
        self.assertEqual(self.e['lost_count'],2)
        for row in self.rows[:2]:self.assertEqual(row[9],0);self.assertEqual(row[14:16],['',''])
        self.assertAlmostEqual(self.e['received_count']/(self.e['received_count']+self.e['lost_count']),1/3)

    def test_reset_after_reception_reanchors(self):
        self.e['last_packet_id']=540;self.e['received_count']=1
        self.e['save_received_packet'](self.packet(1))
        self.assertEqual(self.e['last_packet_id'],1);self.assertEqual(self.e['lost_count'],0)

    def test_config_sync_resets_anchor(self):
        self.e['handle_config_line']('CONFIG_SYNCED,2,7,125,5,14')
        self.assertIsNone(self.e['live_last_packet_id']);self.assertFalse(self.e['config_change_pending'])

    def test_unconfirmed_switch_resets_anchor(self):
        self.e['handle_config_line']('CONFIG_APPLIED_UNCONFIRMED,2,7,125,5,14')
        self.assertIsNone(self.e['live_last_packet_time'])

    def test_start_requires_anchor(self):
        self.e['clear_live_anchor']();self.e['start_recording']();self.assertFalse(self.e['recording'])

    def test_start_rejects_config_mismatch(self):
        self.e['current_radio_config']['power']=14;self.e['start_recording']();self.assertFalse(self.e['recording'])

    def test_unparseable_packet_id_ignored(self):
        self.e['save_received_packet'](self.packet('bad'));self.assertEqual(self.rows,[])

    @unittest.expectedFailure
    def test_known_defect_reset_before_first_reception(self):
        self.e['start_recording']();self.e['save_received_packet'](self.packet(1))
        self.assertEqual(self.e['received_count'],1) # currently rejected as pre-start

    @unittest.expectedFailure
    def test_known_defect_invalid_signal_accepted(self):
        p=self.packet();p[10]='not-a-number';self.e['save_received_packet'](p)
        self.assertEqual(self.rows,[]) # currently written without validation

    @unittest.expectedFailure
    def test_known_defect_stop_does_not_account_trailing_losses(self):
        self.e['start_recording']();self.now=120.;self.e['stop_recording']()
        self.assertGreater(self.e['lost_count'],0) # no trailing-loss inference exists

if __name__=='__main__':unittest.main(verbosity=2)
