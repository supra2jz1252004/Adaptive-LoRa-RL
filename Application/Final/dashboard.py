"""Final integrated interface reusing the accepted SHADOW dashboard and saved replay."""
import argparse,json,threading,time
from pathlib import Path
from Application.Shadow.receiver_dashboard import ReceiverPlayback,make_server as shadow_server,index_html
from . import PHYSICAL,SYNTHETIC
from .controller import Controller
from .safety import Qualification,MODES
from .transport import ReceiverSerial
from .offline import fixture_qualification,TEST_KEY,run
from .learning import Parameters
from .manage import RecordedController

ROOT=Path(__file__).resolve().parents[2]
PANEL='''<section id="final-panel"><p class="eyebrow">FINAL DEMONSTRATOR · COST-CONSTRAINED ONLINE LEARNING</p><h1>Adaptive LoRa · Evidence before action</h1><p id="final-domain"></p><div class="final-controls"><button id="final-demo">Run isolated synthetic learning demo</button><button id="final-export">Export / checkpoint</button><button id="final-supervised">Arm supervised (600 s)</button><button id="final-auto">Arm auto (600 s)</button><label><input id="final-explore" type="checkbox">Allow approved exploration</label><button id="final-switch">Approve recommended bounded trial</button><button id="final-stop">Stop / disarm / close</button></div><p id="final-feedback" role="status"></p><div id="final-cards" class="final-grid"></div><h2>Candidate evidence · 90% target by default</h2><div class="final-scroll"><table><thead><tr><th>Config</th><th>Attempts</th><th>Windows / sessions</th><th>PDR / confidence interval</th><th>Eligible</th><th>Airtime proxy ms/delivery</th></tr></thead><tbody id="final-candidates"></tbody></table></div><h2>Performance history · source domain stays visible</h2><div class="final-scroll"><table><thead><tr><th>Source</th><th>Config</th><th>PDR</th><th>RSSI</th><th>SNR</th><th>Proxy cost</th></tr></thead><tbody id="final-history"></tbody></table></div><details><summary>Recent audit events</summary><pre id="final-events"></pre></details></section><h2 class="final-legacy">Preserved research / recorded telemetry replay</h2>'''


def make_server(controller,playback,port=8770):
    server=shadow_server(playback,port=port);original=server.RequestHandlerClass
    class Handler(original):
        def do_GET(self):
            if not self.authorized():return self.reply(403,b'{"error":"Loopback origin required"}')
            if self.path=='/':
                html=index_html().decode().replace('</head>','<link rel="stylesheet" href="/final.css"><script src="/final.js" defer></script></head>')
                html=html.replace('<main>', '<main>'+PANEL)
                if PANEL not in html:html=html.replace('<body>','<body>'+PANEL)
                return self.reply(200,html.encode(),'text/html; charset=utf-8')
            if self.path=='/final/state':return self.reply(200,json.dumps(controller.snapshot(),allow_nan=False).encode())
            if self.path in ('/final.js','/final.css'):
                return self.reply(200,(Path(__file__).parent/'static'/self.path[1:]).read_bytes(),'text/javascript' if self.path.endswith('.js') else 'text/css')
            return super().do_GET()
        def do_POST(self):
            if self.path!='/final/control':return super().do_POST()
            if not self.authorized():return self.reply(403,b'{"error":"Loopback origin required"}')
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=512:raise ValueError('Bounded request required')
                doc=json.loads(self.rfile.read(size));cmd=doc['command']
                if cmd=='demo':
                    if not hasattr(controller,'q') or controller.q.domain!=SYNTHETIC:raise PermissionError('Restart with --offline-demo; physical store cannot accept synthetic data')
                    with controller.lock:result=run(controller)
                    reply={'message':f"Synthetic run complete: {result['updates']} updates; zero hardware access"}
                elif cmd=='export':reply={'message':controller.export()}
                elif cmd=='stop':controller.stop();reply={'message':'Closed receiver; remote firmware returns on its bounded lease. No remote stop claim.'}
                elif cmd in ('supervised','auto'):
                    controller.arm(MODES[1] if cmd=='supervised' else MODES[2],doc.get('seconds',600),doc.get('exploration') is True);reply={'message':'Authorized bounded session requested; waiting for authenticated peer status'}
                elif cmd=='switch':controller.switch(supervised=True);reply={'message':'Proposal sent; applied state awaits evidence'}
                else:raise ValueError('Unknown operation')
                self.reply(200,json.dumps(reply).encode())
            except (ValueError,PermissionError,KeyError,ConnectionError,OSError) as error:self.reply(400,json.dumps({'error':str(error)}).encode())
    server.RequestHandlerClass=Handler
    return server


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline-demo',action='store_true');parser.add_argument('--console',action='store_true')
    parser.add_argument('--port',type=int,default=8770,help='Loopback HTTP port; never a serial port')
    parser.add_argument('--qualification');parser.add_argument('--approval');parser.add_argument('--store')
    parser.add_argument('--scenario',default='UNLABELLED');parser.add_argument('--distance-m',type=float)
    parser.add_argument('--replay-export');parser.add_argument('--settings',default=str(ROOT/'Configuration/final_settings.json'))
    args=parser.parse_args()
    if args.offline_demo and (args.qualification or args.approval):parser.error('Synthetic demo cannot take hardware authority')
    if args.approval and not args.qualification:parser.error('Physical qualification required before live controller')
    if args.replay_export and (args.approval or args.qualification or args.offline_demo):parser.error('Replay is a separate read-only mode')
    q=fixture_qualification() if args.offline_demo else Qualification.load(args.qualification,ROOT) if args.qualification else Qualification(PHYSICAL)
    key=TEST_KEY if args.offline_demo else bytes.fromhex((ROOT/'Configuration/Final_Private/pair-key.hex').read_text().strip())
    folder=Path(args.store) if args.store else ROOT/'Runtime/Final'/('synthetic' if args.offline_demo else 'physical')
    parameters=Parameters(**json.loads(Path(args.settings).read_text()))
    c=RecordedController(args.replay_export) if args.replay_export else Controller(folder,q,key,args.scenario,args.distance_m,parameters=parameters)
    playback=None;server=None;done=threading.Event()
    try:
        if args.approval:
            receipt=json.loads(Path(args.approval).read_text())
            c.safety.authorize(receipt,ROOT/'Runtime/Final/consumed_approvals')
            c.attach(ReceiverSerial(c.safety))
        if args.offline_demo and args.console:
            result=run(c);print(json.dumps({'domain':SYNTHETIC,'updates':result['updates'],'scenarios':len(result['scenarios']),'checkpoint':result['checkpoint']}));return
        playback=ReceiverPlayback(root=ROOT,recorded=True)
        server=make_server(c,playback,args.port)
        def worker():
            while not done.wait(.05):c.poll()
        thread=threading.Thread(target=worker,daemon=True);thread.start()
        print(f'Open http://127.0.0.1:{server.server_port}/ | {q.domain} | starts OBSERVE ONLY',flush=True)
        server.serve_forever(poll_interval=.2)
    except KeyboardInterrupt:pass
    finally:
        done.set()
        if server:server.server_close()
        if playback:playback.close()
        c.close()


if __name__=='__main__':main()
