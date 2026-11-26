"""Add a receiver panel to the unchanged Phase8A local dashboard; Stage A mocks only."""
import argparse
import math
import threading
import time
from pathlib import Path
from . import MOCK, HISTORICAL
from .dashboard import Playback, make_server as base_server
from .integrity import ROOT
from .receiver_events import LIVE
from .receiver_session import LiveShadowSession
from .receiver_fixtures import demonstration
from .receiver_export import save
from .recorded_capture import RECORDED, RECORDED_LABEL, RECORDED_NOTICE, SESSION_ID
from .recorded_export import save as save_recorded

MODES=[MOCK,HISTORICAL,RECORDED,LIVE]


class ReceiverPlayback:
    def __init__(self, root=ROOT, clock=time.monotonic, mock=False, recorded=False):
        self.root=Path(root);self.clock=clock;self.lock=threading.RLock()
        self.offline=Playback(root,clock=clock);self.mode=LIVE
        self.session=LiveShadowSession(root);self.status='WAITING FOR HARDWARE APPROVAL'
        self.last=clock();self.credit=0.;self.speed=1.;self.last_export=None
        if mock: self.command('mock')
        if recorded:
            if mock: raise ValueError('Choose one receiver source')
            self.command('mode',RECORDED);self.command('start')

    def tick(self):
        now=self.clock();elapsed=max(0,now-self.last);self.last=now
        if self.mode in {LIVE,RECORDED} and self.status=='RUNNING':
            self.credit+=elapsed*self.speed
            interval=.25 if self.mode==RECORDED else 1
            while self.credit>=interval and not self.session.ended:
                self.credit-=interval;self.session.step()
            if self.session.ended: self.status='ENDED';self.credit=0.

    def state(self):
        with self.lock:
            self.tick()
            if self.mode not in {LIVE,RECORDED}:
                view=self.offline.state();view['source_modes']=MODES;return view
            return dict(**self.session.view(),playback_status=self.status,speed=self.speed,
                last_export=self.last_export,notice=RECORDED_NOTICE if self.mode==RECORDED else 'LIVE RECEIVER — SHADOW ONLY',source_modes=MODES)

    def command(self, command, value=None):
        with self.lock:
            if command not in {'mode','mock','pause','resume','reset','step','speed','export','start','window','finish'}:
                raise ValueError('Unsupported SHADOW command; hardware control is unavailable')
            if command=='mode' and value not in MODES: raise ValueError('Unknown mode')
            if command=='speed' and (type(value) not in (int,float) or not math.isfinite(value) or value not in (.5,1,2,5,10)):
                raise ValueError('Unsupported speed')
            if command=='mock' and value is not None: raise ValueError('Mock accepts no hardware parameters')
            if command=='mock' and self.mode!=LIVE: raise ValueError('Select LIVE_RECEIVER for the explicit mock fixture')
            if command=='finish' and self.mode!=RECORDED: raise ValueError('Finish applies only to saved-file playback')
            self.tick()
            if command=='mode':
                if self.mode in {LIVE,RECORDED}: self.session.close()
                self.mode=value
                if value in {LIVE,RECORDED}:
                    self.session=LiveShadowSession(self.root,session_id=SESSION_ID if value==RECORDED else 'host:mock-fixture-8b')
                    if value==RECORDED: self.session.start_recorded(self.root)
                    self.status='READY' if value==RECORDED else 'WAITING FOR HARDWARE APPROVAL'
                    self.credit=0;self.last_export=None
                else: self.offline.command('mode',value)
            elif self.mode not in {LIVE,RECORDED}:
                if command=='mock': raise ValueError('Select LIVE_RECEIVER first')
                return self.offline.command(command,value)
            elif command=='mock':
                self.session.close();self.session=LiveShadowSession(self.root)
                self.session.start_mock(demonstration());self.status='RUNNING';self.credit=0;self.last_export=None
            elif command=='reset':
                self.session.close();self.session=LiveShadowSession(self.root,session_id=SESSION_ID if self.mode==RECORDED else 'host:mock-fixture-8b')
                if self.mode==RECORDED: self.session.start_recorded(self.root)
                self.status='READY' if self.mode==RECORDED else 'WAITING FOR HARDWARE APPROVAL';self.credit=0;self.last_export=None
            elif command=='pause' and self.status=='RUNNING': self.status='PAUSED'
            elif command=='resume' and self.status=='PAUSED': self.status='RUNNING'
            elif command=='speed': self.speed=float(value)
            elif command=='step':
                if self.session.transport is None: raise ValueError('Start the explicit mock fixture first; hardware stays disconnected')
                self.session.step();self.status='ENDED' if self.session.ended else 'PAUSED';self.credit=0
            elif command=='export': self.last_export=(save_recorded if self.mode==RECORDED else save)(self.session,self.root)
            elif command=='finish':
                self.session.run();self.status='ENDED';self.credit=0
            elif command=='start' and self.mode==RECORDED:
                if self.status=='READY': self.status='RUNNING'
            elif command in {'start','window'}:
                raise ValueError('Use Run mock serial fixture; RX-only telemetry has no attempt windows')
            self.last=self.clock()
            return self.state()

    def close(self):
        self.session.close();self.offline.engine.policies.verify_unchanged()


def index_html():
    text=(Path(__file__).parent/'static/index.html').read_text(encoding='utf-8')
    text=text.replace('</head>','<link rel="stylesheet" href="/receiver.css"><script src="/receiver.js" defer></script></head>')
    text=text.replace('RESEARCH DEMONSTRATOR / PHASE 8A','RESEARCH DEMONSTRATOR / PHASE 8B · LEGACY COMPATIBILITY')
    text=text.replace('Offline Recommendation Demonstration','Receiver adapter validation · Recommendation only')
    text=text.replace('</select></label>', '<option value="RECORDED_SERIAL_CAPTURE">RECORDED_SERIAL_CAPTURE</option><option value="LIVE_RECEIVER">LIVE_RECEIVER</option></select></label>',1)
    panel='''<section id="receiver-panel" hidden aria-label="Receiver connection"><div class="section-title"><h2 id="receiver-title">RECEIVER — SHADOW ONLY</h2><button id="mock-start" class="primary">Run mock serial fixture</button><button id="recorded-finish" hidden>Finish saved replay</button></div><p id="receiver-note" class="note">Hardware access is disabled.</p><div id="receiver-details" class="receiver-grid"></div></section><section id="recorded-records" hidden><h2>Accepted DATA records · original host receipt times</h2><p class="note">All fields below come from complete saved serial records. These are reception notifications, not a verified transmitter attempt ledger.</p><div class="log-scroll"><table><thead><tr><th>Packet ID</th><th>RSSI dBm</th><th>SNR dB</th><th>GPS</th><th>Payload-reported TX</th><th>Host receipt UTC</th></tr></thead><tbody id="recorded-rows"></tbody></table></div></section>'''
    panel,table=panel.split('<section id="recorded-records"',1)
    text=text.replace('<section aria-label="Communication metrics">',panel+'<section aria-label="Communication metrics">')
    text=text.replace('<section><div class="section-title"><h2>Chronological event log',
                      '<section id="recorded-records"'+table+'<section><div class="section-title"><h2>Chronological event log')
    text=text.replace('No live receiver adapter · Phase 8B not started','Saved receiver capture replay · New-parser live SHADOW awaits separate approval and validation')
    return text.encode('utf-8')


def make_server(playback,host='127.0.0.1',port=8768):
    server=base_server(playback,host,port)
    original=server.RequestHandlerClass
    class ReceiverHandler(original):
        def do_GET(self):
            if not self.authorized(): return self.reply(403,b'{"error":"Loopback origin required"}')
            if self.path=='/': return self.reply(200,index_html(),'text/html; charset=utf-8')
            assets={'/receiver.js':'text/javascript; charset=utf-8','/receiver.css':'text/css; charset=utf-8'}
            if self.path in assets:
                return self.reply(200,(Path(__file__).parent/'static'/self.path[1:]).read_bytes(),assets[self.path])
            return super().do_GET()
    server.RequestHandlerClass=ReceiverHandler
    return server


def console(root=ROOT, export=False):
    session=LiveShadowSession(root);session.start_mock(demonstration())
    print('PHASE 8B STAGE A | MOCK SERIAL TEST | NO HARDWARE | NO RADIO CONTROL')
    try:
        while session.step():
            state=session.view();r=state['receiver'];s=state['summary'];e=session.last_event
            raw=session.raw_records[-1]
            print(f"{raw['elapsed_s']:5.1f}s {raw['kind']}: {bytes.fromhex(raw['raw_hex'])!r}")
            print(f"  {r['connection']} / {r['telemetry_status']} | RX {s['received']} | VERIFIED PDR: UNKNOWN | TX ATTEMPTS: UNKNOWN")
            if e and e['received']: print(f"  MOCK RX RSSI {e['rssi_dbm']} dBm | SNR {e['snr_db']} dB | packet ID UNKNOWN")
            if r['last_error']: print('  Last error:',r['last_error'])
        print('Fixed #27: STATIC REFERENCE. Rule / Q / DCTS: INSUFFICIENT EVIDENCE.')
        if export: print('Export:',save(session,root)['path'])
        return session.view()['summary']
    finally: session.close()


def recorded_console(root=ROOT, export=False):
    session=LiveShadowSession(root,session_id=SESSION_ID)
    print(RECORDED_LABEL);print(RECORDED_NOTICE)
    print('Earlier receiver COM11 capture. Current serial connection: DISCONNECTED. NO RADIO CONTROL.')
    try:
        session.start_recorded(root);session.run()
        for event in session.observations:
            print(event['source_record']['raw']+' | HOST RECEIPT '+str(event['timestamp']))
        summary=session.view()['summary']
        print(f"Accepted DATA: {summary['accepted_legacy_data']} | RSSI mean {summary['mean_rssi_dbm']:.6f} dBm | SNR mean {summary['mean_snr_db']:.6f} dB")
        print('VERIFIED PDR: UNKNOWN | TX ATTEMPTS / LOSSES: UNKNOWN | RECEIVER PHY: NOT INDEPENDENTLY VERIFIED')
        print('Fixed #27: STATIC REFERENCE. Rule / Q / DCTS: INSUFFICIENT EVIDENCE — VERIFIED PDR UNKNOWN.')
        print('Further live receiver access requires NEW explicit authorization; prior approval is consumed.')
        if export: print('Export:',save_recorded(session,root)['path'])
        return summary
    finally: session.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--console',action='store_true');parser.add_argument('--export',action='store_true')
    parser.add_argument('--mock',action='store_true',help='Explicitly start the in-memory serial fixture')
    parser.add_argument('--recorded',action='store_true',help='Replay the pinned original COM11 capture from disk; no serial connection')
    parser.add_argument('--port',type=int,default=8768,help='Local HTTP port, never a serial port')
    args=parser.parse_args()
    if args.export and not args.console: parser.error('--export requires --console')
    if args.mock and args.recorded: parser.error('Choose mock or recorded input')
    if args.console: return (recorded_console if args.recorded else console)(export=args.export)
    playback=ReceiverPlayback(mock=args.mock,recorded=args.recorded)
    try:
        try: server=make_server(playback,port=args.port)
        except OSError as error:
            print('Local browser server unavailable:',error,'; running offline console fallback.')
            return (recorded_console if args.recorded else console)()
        print(f'Open http://127.0.0.1:{server.server_port}/ | OFFLINE ONLY | NO HARDWARE | Ctrl+C stops.',flush=True)
        try: server.serve_forever(poll_interval=.2)
        except KeyboardInterrupt: print('Stage A demo stopped.')
        finally: server.server_close()
    finally: playback.close()


if __name__=='__main__':
    from .guards import offline_guard
    try:
        with offline_guard(): main()
    except (OSError,ValueError,TypeError,KeyError,AssertionError) as error:
        raise SystemExit('Receiver SHADOW stopped safely: '+str(error))
