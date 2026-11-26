"""Single local browser UI, with explicit playback and a console fallback."""
import argparse,json,math,threading,time
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from pathlib import Path
from . import MOCK,HISTORICAL,LABELS
from .engine import create
from .integrity import ROOT,load_config
from .export import save

class Playback:
    def __init__(self,root=ROOT,mode=MOCK,clock=time.monotonic,factory=None):
        self.root=Path(root);self.clock=clock;self.factory=factory or (lambda mode:create(mode,root))
        self.engine=self.factory(mode);self.status='READY';self.speed=1.;self.credit=0.;self.last=clock()
        self.interval=load_config(root)['playback_interval_seconds'];self.lock=threading.RLock();self.last_export=None

    def tick(self):
        now=self.clock();elapsed=max(0.,now-self.last);self.last=now
        if self.status=='RUNNING':
            self.credit+=elapsed*self.speed
            while self.credit>=self.interval and not self.engine.ended:
                self.credit-=self.interval;self.engine.step()
            if self.engine.ended:self.status='ENDED';self.credit=0.

    def state(self):
        with self.lock:
            self.tick()
            return dict(**self.engine.view(),playback_status=self.status,speed=self.speed,last_export=self.last_export,
                nominal_demo_seconds=150*self.interval,notice='NO RADIO CONTROL',source_modes=list(LABELS))

    def command(self,command,value=None):
        with self.lock:
            if command not in ('start','pause','resume','reset','speed','mode','step','window','export'): raise ValueError('Unknown playback command')
            if command=='speed' and (type(value) not in (int,float) or not math.isfinite(value) or value not in (.5,1,2,5,10)):
                raise ValueError('Unsupported playback speed')
            if command=='mode' and value not in LABELS: raise ValueError('Only offline sources are available')
            self.tick()
            if command=='start' and self.status=='READY':self.status='RUNNING'
            elif command=='pause' and self.status=='RUNNING':self.status='PAUSED'
            elif command=='resume' and self.status=='PAUSED':self.status='RUNNING'
            elif command=='reset':
                self.engine.reset();self.status='READY';self.credit=0.;self.last_export=None
            elif command=='mode':
                replacement=self.factory(value);self.engine=replacement;self.status='READY';self.credit=0.;self.last_export=None
            elif command=='speed': self.speed=float(value)
            elif command in ('step','window'):
                self.status='PAUSED';before=len(self.engine.windows);self.engine.step()
                if command=='window':
                    while not self.engine.ended and len(self.engine.windows)==before:self.engine.step()
                self.credit=0.
                if self.engine.ended:self.status='ENDED'
            elif command=='export':self.last_export=save(self.engine,self.root)
            self.last=self.clock()
            return self.state()

def make_server(playback,host='127.0.0.1',port=8768):
    if host!='127.0.0.1' or type(port) is not int or not 0<=port<=65535: raise ValueError('Loopback IPv4 binding required')
    static=Path(__file__).parent/'static'
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def reply(self,status,body,kind='application/json; charset=utf-8'):
            self.send_response(status);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(body)))
            self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; frame-ancestors 'none'")
            self.end_headers();self.wfile.write(body)
        def authorized(self):
            expected='127.0.0.1:'+str(self.server.server_port)
            return self.headers.get('Host')==expected and self.headers.get('Origin','http://'+expected)=='http://'+expected
        def do_GET(self):
            if not self.authorized():return self.reply(403,b'{"error":"Loopback origin required"}')
            if self.path=='/api/state':return self.reply(200,json.dumps(playback.state(),allow_nan=False).encode())
            names={'/':('index.html','text/html; charset=utf-8'),'/style.css':('style.css','text/css; charset=utf-8'),'/app.js':('app.js','text/javascript; charset=utf-8')}
            if self.path not in names:return self.reply(404,b'{"error":"Not found"}')
            name,kind=names[self.path];self.reply(200,(static/name).read_bytes(),kind)
        def do_POST(self):
            if not self.authorized():return self.reply(403,b'{"error":"Loopback origin required"}')
            if self.path!='/api/control':return self.reply(404,b'{"error":"Not found"}')
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=1024 or self.headers.get('Content-Type')!='application/json':raise ValueError('Small JSON body required')
                data=json.loads(self.rfile.read(size))
                if not isinstance(data,dict) or set(data)-{'command','value'}:raise ValueError('Invalid control fields')
                result=playback.command(data['command'],data.get('value'))
                self.reply(200,json.dumps(result,allow_nan=False).encode())
            except (ValueError,KeyError,TypeError,OSError) as error:self.reply(400,json.dumps(dict(error=str(error))).encode())
    return ThreadingHTTPServer((host,port),Handler)

def console(root=ROOT,mode=MOCK,limit=None,export=False):
    engine=create(mode,root)
    print('Adaptive LoRa Communication - SHADOW Mode | NO RADIO CONTROL')
    print(LABELS[mode]);print('Fast console playback; browser default plays the mock in 3 minutes.')
    while not engine.ended and (limit is None or len(engine.windows)<limit):
        before=len(engine.windows);engine.step()
        if len(engine.windows)>before:
            w=engine.windows[-1];pdr='UNKNOWN' if w['verified_pdr'] is None else f"{w['verified_pdr']:.0%} SYNTHETIC"
            print(f"Window {len(engine.windows)} | observed #{w['observed_configuration']} | PDR {pdr} | RX {w['received']}/{w['attempts']} | {'COMPLETE' if w['complete'] else 'PARTIAL'}")
            for r in engine.current_recommendations:
                text=f"  {r['policy']}: recommend {r['recommended_configuration']} | {r['reason']} | {r['support']}"
                print(text.encode('ascii','replace').decode())
    if export:print('Export:',save(engine,root)['path'])
    engine.policies.verify_unchanged();return engine.summary()

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--mode',choices=list(LABELS),default=MOCK)
    parser.add_argument('--port',type=int,default=8768);parser.add_argument('--console',action='store_true')
    parser.add_argument('--limit',type=int);parser.add_argument('--export',action='store_true');args=parser.parse_args()
    if args.limit is not None and args.limit<1:parser.error('limit must be positive')
    if args.console:return console(mode=args.mode,limit=args.limit,export=args.export)
    if args.limit is not None or args.export:parser.error('limit/export arguments are console-only; browser has an Export button')
    playback=Playback(mode=args.mode)
    try:server=make_server(playback,port=args.port)
    except OSError as error:
        print('Local dashboard unavailable:',error,'; using offline console fallback.')
        return console(mode=args.mode)
    print(f'Open http://127.0.0.1:{server.server_port}/ | NO RADIO CONTROL | Press Ctrl+C to stop.',flush=True)
    try:server.serve_forever(poll_interval=.2)
    except KeyboardInterrupt:print('Offline dashboard stopped.')
    finally:server.server_close();playback.engine.policies.verify_unchanged()

if __name__=='__main__':
    from .guards import offline_guard
    try:
        with offline_guard():main()
    except (ValueError,KeyError,TypeError,OSError,AssertionError) as error:raise SystemExit('SHADOW stopped safely: '+str(error))
