"""RX-only portable mode for the existing launcher. No flashing or bootloader APIs."""
import argparse,json,hashlib,secrets,threading,time,webbrowser,re,struct,zlib
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from pathlib import Path
from .portable import PortableEngine,catalog,WIRE,parse,registers_ok
from .store import ExperienceStore,encoded,digest
from .commissioning import CommissioningLedger,CommissioningRun,plan as commissioning_plan,firmware_fingerprint
from .learning import Parameters,context,cost
from .profiles import BASE,POWER,FULL,PROFILES,firmware_ids
from .timing import packet_fresh_seconds,link_timeout_seconds,recovery_seconds,max_lease_seconds,interval_seconds
from dataclasses import asdict,replace
from .hybrid_policy import cold_start
from .safety_supervisor import Scope,Evidence,evaluate,load_scope,FIRMWARE_IDS

ROOT=Path(__file__).resolve().parents[2]

class Live:
    def __init__(self,args,serial_factory=None):
        self.args=args;self.lock=threading.RLock();self.stop_event=threading.Event();self.thread=None
        self.factory=serial_factory;self.engine=None;self.phase='IDLE';self.error=None;self.writes=0
        self.controls=bool(args.controls_approved);self.armed_sent=False;self.arm_requested_at=None;self.stopped_at=None
        self.profile=args.firmware_profile;self.envelope=firmware_ids(self.profile);self.allowed=tuple(args.allowed);self.token=secrets.token_urlsafe(32);self.serial=None;self.started=0
        self.start_count=0;self.last_auto_windows=-1;self.hybrid=None;self.last_decision_key=None
        self.scope=load_scope(getattr(args,'qualification_file',None),self.allowed,time.time(),self.profile)
        self.base_functional=self.scope.functionally_tested;self.identity_seen=None
        domain='SYNTHETIC' if args.sample or args.hybrid_demo else 'LIVE'
        identity=digest(dict(firmware_source=firmware_fingerprint(ROOT,self.profile),profile=self.profile,equipment=self.scope.equipment_reference,firmware_reference=self.scope.firmware_reference))
        self.ledger=CommissioningLedger(args.output/('commissioning-synthetic' if domain=='SYNTHETIC' else 'commissioning')/'ledger.jsonl',domain,identity)
        self.refresh_functional_scope()
        self.commission=CommissioningRun(self.ledger,self.allowed) if args.commission else None
    def start(self,reconnect=False):
        with self.lock:
            if self.thread and self.thread.is_alive():raise ValueError('Session still open; no reconnect')
            if self.controls and not reconnect and (not self.scope.valid(time.time()) or self.scope.expires-time.time()<self.args.seconds+2):raise ValueError('RF qualification must cover the entire controlled session before opening')
            if reconnect:
                if self.start_count<1:raise ValueError('No earlier session')
                self.controls=False # a new connection is read-only; RF authority never carries across
                self.scope=Scope(operator_allowed=self.allowed,firmware_profile=self.profile,functionally_tested=self.base_functional);self.commission=None
            elif self.start_count:raise ValueError('Use explicit reconnect action')
            self.stop_event.clear();self.phase='OPENING';self.error=None;self.writes=0;self.armed_sent=False
            self.arm_requested_at=None;self.started=time.monotonic();self.start_count+=1;self.last_auto_windows=-1
            self.engine=PortableEngine(self.args.output,self.args.scenario,profile=self.profile)
            self.engine.learner.phy_transfer=True;self.identity_seen=None
            self.engine.log('OPERATOR_SCOPE',port=self.args.rx,baud=115200,duration=self.args.seconds,
                controls=self.controls,allowed=list(self.allowed) if self.controls else [],rf_scope=self.args.rf_scope if self.controls else None,
                automatic=self.args.auto and self.controls,exploration=self.args.explore and self.controls,max_switches=self.args.max_switches,commissioning=bool(self.commission),qualification=asdict(self.scope),firmware_source_fingerprint=firmware_fingerprint(ROOT,self.profile))
            self.thread=threading.Thread(target=self.run,daemon=True);self.thread.start()
    def write(self,line):
        if not self.controls or self.serial is None:raise ValueError('No serial control authority')
        if line!='DISARM' and not self.scope.valid(time.time()):raise ValueError('RF qualification absent or expired; no ARM/SET')
        if self.scope.domain=='SYNTHETIC' and self.factory is None:raise ValueError('Synthetic scope cannot access a physical serial transport')
        data=(line+'\n').encode('ascii')
        self.engine.log('SERIAL_WRITE_ATTEMPT',command=line)
        self.writes+=1
        if self.serial.write(data)!=len(data):raise IOError('Short serial write; never retry')
    def ready(self):
        e=self.engine
        if not self.controls:return 'Read-only session; controls disabled'
        if not self.scope.valid(time.time()):return 'RF qualification absent/expired; functional test is not RF qualification'
        if self.phase!='CONNECTED' or e is None or e.closed:return 'No connected receiver'
        if not e.status or not e.status['armed']:return 'Waiting for confirmed PORTABLE_V2 RX ARM status'
        if not e.latest or time.time()-e.latest['timestamp']>packet_fresh_seconds(self.profile,e.latest['frame']['config']) or not e.latest['phy_ok'] or e.latest['frame']['flags']!=7:return 'Fresh stable packet with verified registers required'
        if time.monotonic()-self.started<60:return 'Wait 60 seconds for empty-at-boot airtime budget'
        if self.args.seconds-(time.monotonic()-self.started)<155:return 'Insufficient remaining lease/session time'
        if e.switch and (e.switch['state']=='VERIFYING' or e.switch['state'].startswith('FAILED')):return 'Previous switch pending or failed; no automatic recovery commands'
        if e.switch and time.time()-e.switch['requested_utc']<90:return '90-second inter-switch dwell'
        if e.switches>=self.args.max_switches:return 'Authorized switch bound reached'
        return None
    def request_switch(self,target,automatic=False,commissioning=False):
        with self.lock:
            if self.stop_event.is_set():raise ValueError('Session stopping; no further switches')
            if self.commission and not commissioning:raise ValueError('Commissioning owns this session; no competing switch')
            reason=self.ready()
            if reason:raise ValueError(reason)
            if type(target) is not int or target not in self.allowed:raise ValueError('Target outside explicit RF scope')
            if target==self.engine.latest['frame']['config']:raise ValueError('Already on requested configuration')
            pipeline=self.decision_pipeline(log=True)
            proposal=pipeline['rl']
            if commissioning:
                if not self.commission or self.commission.pending:raise ValueError('No available commissioning operation')
                if target not in [r['config'] for r in commissioning_plan(self.scope,self.ledger,self.allowed,time.time()) if r['eligible']]:raise ValueError('Commissioning target blocked or previously attempted')
                safety=evaluate(target,'COMMISSIONING_TRIAL',self.safety_evidence(),self.scope)
                self.engine.log('SAFETY_DECISION',commissioning=True,decision=asdict(safety))
                if safety.decision!='ACCEPT':raise ValueError('; '.join(safety.reasons))
            elif automatic:
                safety=evaluate(proposal['selected'],proposal['mode'],self.safety_evidence(),self.scope,pipeline['rule']['selected'])
                if safety.decision not in ('ACCEPT','OVERRIDE') or safety.target!=target:raise ValueError('Independent safety decision does not authorize this automatic target')
            else:
                safety=evaluate(target,'MANUAL_SUPERVISED',self.safety_evidence(),self.scope,manual=True)
                self.engine.log('SAFETY_DECISION',manual=True,decision=asdict(safety))
                if safety.decision!='ACCEPT':raise ValueError('; '.join(safety.reasons))
            txn=secrets.randbelow(0xfffffffe)+1
            self.engine.log('APPLIED_REQUEST',target=target,txn=txn,automatic=automatic,safety=asdict(safety),actually_applied=False)
            self.engine.begin_switch(target,txn,time.time())
            try:
                # Durable intent precedes serial output: a crash can never silently retry a target.
                if commissioning:self.commission.begin(self.engine,target,time.time(),self.scope.retry_reference,self.scope.commissioning_reference)
                self.write(f'SET,{target},{txn}')
            except Exception:
                self.engine.switch['state']='FAILED_SERIAL_WRITE';self.stop_event.set();raise
    def tick(self):
        e=self.engine;now=time.time()
        if self.stop_event.is_set():return
        if e.switch and e.switch['state']=='VERIFYING' and now>=e.switch['deadline']:
            e.switch['state']='FAILED_DEADLINE';self.error='FAILED_DEADLINE';e.censor('SWITCH_DEADLINE_NO_DATA');self.stop_event.set();return
        if not e.status and time.monotonic()-self.started>12:
            self.error='No matching RX firmware STATUS within 12 seconds; port/profile mismatch or unavailable receiver';self.stop_event.set();return
        if self.controls and not self.scope.valid(now):
            self.stop_event.set();self.error='RF qualification absent/expired; no more ARM/SET';return
        if self.controls and e.status and (e.status.get('profile')!=self.profile or e.status['config'] not in self.scope.qualified):
            self.error='RX status source outside qualified scope';self.stop_event.set();return
        if self.controls and e.latest:
            identity=(e.latest['rx_boot'],e.latest['frame']['boot'])
            if self.identity_seen is None:self.identity_seen=identity
            if identity!=self.identity_seen or e.status and e.status['rx_boot']!=identity[0]:
                self.error='Unexpected RX/TX reboot; no further switches';self.stop_event.set();return
            gap=max(link_timeout_seconds(self.profile,e.latest['frame']['config']),link_timeout_seconds(self.profile,e.switch['target']) if e.switch and e.switch['state']=='VERIFYING' else 0)
            if now-e.latest['timestamp']>gap or now-e.status_time>12:
                self.error='Packet link or RX status expired; stopping control';self.stop_event.set();return
        if self.controls and e.switch and e.switch['state'].startswith('FAILED'):
            self.error=e.switch['state'];self.stop_event.set();return
        if self.controls and e.status and not self.armed_sent:
            if e.status['armed']:raise ValueError('Receiver already armed: unknown RF scope; stop and inspect')
            self.armed_sent=True;self.arm_requested_at=now;self.write(f'ARM,P2,{self.args.seconds}')
        if self.armed_sent and self.arm_requested_at and now-self.arm_requested_at>8 and (not e.status or not e.status['armed']):
            raise ValueError('ARM not confirmed or receiver disarmed; no retries')
        if self.commission and self.controls:
            self.commission_tick()
            self.decision_pipeline(log=True);return
        pipeline=self.decision_pipeline(log=True)
        if self.args.auto and self.controls and e.windows and len(e.windows)!=self.last_auto_windows and self.ready() is None:
            self.last_auto_windows=len(e.windows);decision=pipeline['supervisor']
            if decision['decision'] in ('ACCEPT','OVERRIDE') and decision['target']!=e.latest['frame']['config']:
                self.request_switch(decision['target'],automatic=True)
    def run(self):
        port=None;failed=False;unidentified_bytes=0;first_unidentified=bytearray()
        try:
            if self.scope.domain=='SYNTHETIC' and self.factory is None:raise ValueError('Synthetic scope has no hardware transport')
            if self.factory is None:
                import serial
                self.factory=serial.Serial
            # Match the standalone diagnostic that successfully captured real CRC-valid RX STATUS.
            # No flow control, one open, no flush/reset, no write and no automatic retry.
            port=self.factory(port=None,baudrate=115200,bytesize=8,parity='N',stopbits=1,
                              timeout=.2,write_timeout=.2,rtscts=False,dsrdtr=False,xonxoff=False)
            # Pre-open inactive lines; OS/USB driver may still pulse. No intentional reset or retry.
            port.dtr=False;port.rts=False;port.port=self.args.rx;port.open()
            with self.lock:self.serial=port;self.phase='CONNECTED'
            while not self.stop_event.is_set() and time.monotonic()-self.started<self.args.seconds:
                # Match the pySerial miniterm reader that captured stable RX STATUS.
                # Read currently queued bytes or wait for one byte, bounded to 512.
                # This makes no writes and does not discard/alter observations.
                waiting = port.in_waiting
                data = port.read(min(512, waiting or 1))
                with self.lock:
                    if data:
                        if self.engine.status is None and len(first_unidentified)<96:
                            first_unidentified.extend(data[:96-len(first_unidentified)])
                        self.engine.feed_chunk(data,time.time())
                        if not self.engine.status:
                            unidentified_bytes+=len(data)
                            if unidentified_bytes>65536:
                                # The actual device has emitted e0 / blank-line floods. Print
                                # bounded raw evidence to distinguish serial faults from RL bugs.
                                raise ValueError('More than 64 KiB without valid RX STATUS; serial stream fault. '
                                                 f'First bytes hex: {first_unidentified.hex(" ")}. '
                                                 'Port will close; no retry.')
                    self.tick()
        except Exception as error:
            failed=True
            with self.lock:
                self.error=f'{type(error).__name__}: {error}';self.engine.censor('SERIAL_OR_PROCESSING_FAILURE');self.engine.log('ERROR',detail=self.error)
        finally:
            with self.lock:
                # Only the approved control session has one bounded DISARM on a healthy connection.
                if not failed and port is not None and self.armed_sent:
                    try:self.write('DISARM')
                    except Exception as error:self.error=f'DISARM unconfirmed: {error}';failed=True
                if port is not None:
                    try:port.close()
                    except Exception as error:self.error=f'Close error: {error}';failed=True
                self.serial=None;self.phase='STOPPED_ON_ERROR' if failed or self.error else 'CLOSED';self.stopped_at=time.time()
                if self.commission and self.commission.pending:
                    try:self.commission.finish(self.engine,'FAIL' if failed or self.error else 'INCOMPLETE',self.error or 'SESSION_ENDED_BEFORE_TARGET_COMPLETION')
                    except Exception as error:self.error='Commissioning evidence error: '+str(error)
                try:self.engine.close()
                except Exception as error:self.phase='EVIDENCE_ERROR';self.error=str(error)
    def refresh_functional_scope(self):
        proven=set(self.base_functional)|set(self.ledger.verified_ids())
        self.scope=replace(self.scope,functionally_tested=tuple(sorted(proven)))
    def selectable(self):
        self.refresh_functional_scope()
        return tuple(i for i in self.allowed if i in self.envelope and i in self.scope.qualified and i in self.scope.functionally_tested and i in self.scope.operator_allowed) if self.scope.valid(time.time()) else ()
    def commission_tick(self):
        run=self.commission;e=self.engine;now=time.time()
        outcome=run.observe(e,now)
        if outcome:
            e.log('COMMISSIONING_RESULT',result=outcome)
            if outcome['result']!='PASS':self.error=outcome['reason'];self.stop_event.set();return
            self.refresh_functional_scope()
        if run.pending or run.ended:return
        rows=commissioning_plan(self.scope,self.ledger,run.requested,now)
        # A new installation cannot borrow the original pair's baseline evidence.
        # Qualify startup #1 from actual accepted observations before the first SET.
        if 1 not in self.scope.functionally_tested:
            baseline=next((r for r in rows if r['config']==1),None)
            t=e.latest or {};f=t.get('frame',{});s=e.status or {}
            if (baseline and baseline['eligible'] and f.get('config')==1 and t.get('phy_ok') and f.get('flags')==7
                and s.get('config')==1 and s.get('armed') and s.get('rx_boot')==t.get('rx_boot')
                and 0<=now-t.get('timestamp',0)<=packet_fresh_seconds(self.profile,1) and 0<=now-e.status_time<=12):
                run.begin_baseline(e,now,self.scope.retry_reference,self.scope.commissioning_reference)
            else:run.message='Fresh verified baseline #1 observations and explicit baseline commissioning scope required'
            return
        options=[r['config'] for r in rows if r['eligible'] and (not e.latest or r['config']!=e.latest['frame']['config'])]
        if not options:
            run.message='No remaining authorized targets; completed or skipped with reasons';run.ended=True;self.stop_event.set();return
        if self.ready() is not None:return
        for target in options:
            decision=evaluate(target,'COMMISSIONING_TRIAL',self.safety_evidence(),self.scope)
            if decision.decision=='ACCEPT':
                self.request_switch(target,commissioning=True);return
            run.message='Waiting: '+', '.join(decision.reasons)
        # Never bypass a HOLD, force a faster PHY, or blind-retry a failed switch.
    def operating_snapshot(self,pipeline):
        ranking={r['config']:r for r in pipeline['rl']['ranking']};choices=set(self.selectable());previous=self.ledger.latest();rows=[]
        for ident in self.envelope:
            c=next(c for c in catalog(self.profile) if c['config']==ident);r=ranking[ident];reasons=[]
            if ident not in self.scope.functionally_tested:reasons.append('COMMISSIONING_PENDING')
            if not self.scope.valid(time.time()) or ident not in self.scope.qualified:reasons.append('RF_NOT_QUALIFIED')
            if ident not in self.scope.operator_allowed:reasons.append('OUTSIDE_OPERATOR_SCOPE')
            if not r['statistically_supported']:reasons.append('STATISTICAL_RELIABILITY_NOT_ESTABLISHED')
            rows.append(dict(config=ident,sf=c['sf'],bandwidth_khz=c['bandwidth_khz'],cr=c['coding_rate_denominator'],power_dbm=c['tx_power_dbm'],
                firmware_compatible=True,packet_interval_bound_seconds=interval_seconds(self.profile,ident),functionally_tested=ident in self.scope.functionally_tested,
                commissioning_result=previous.get(ident,{}).get('result','HISTORICAL_FUNCTIONAL' if ident in self.base_functional else 'PENDING'),
                rf_qualified=self.scope.valid(time.time()) and ident in self.scope.qualified,selectable=ident in choices,
                statistically_supported=r['statistically_supported'],rank=next(n+1 for n,x in enumerate(pipeline['rl']['ranking']) if x['config']==ident),
                attempts=r['attempts'],received=r['received'],cost_ms=r['cost'],airtime_ms=r['packet_airtime_ms'],transfer=r.get('phy_transfer'),reasons=reasons))
        return dict(catalog_count=72,envelope_count=len(self.envelope),tx_lease_seconds=max_lease_seconds(self.profile),physical_dimensions=('SF/BW/CR/power; candidate 10/14/17 dBm, independent qualification required' if self.profile in (POWER,FULL) else 'SF/BW/CR; fixed 10 dBm (no power adaptation)'),
            functionally_tested=list(self.scope.functionally_tested),commissioning_passed=list(self.ledger.verified_ids()),
            rf_qualified=list(self.scope.qualified) if self.scope.valid(time.time()) else [],selectable=list(choices),rows=rows,
            control_note='Selectable means eligible for evaluation, not guaranteed ACCEPT; every SET still passes live supervisor checks',
            commissioning=self.commission.snapshot(self.scope,time.time()) if self.commission else None,
            lease_remaining=max(0.,self.args.seconds-(time.monotonic()-self.started)),
            observed_switches=[dict(txn=x.get('evidence',{}).get('txn'),target=x.get('evidence',{}).get('target'),
                elapsed_ms=1000*(x['timestamp']-x['evidence']['requested_utc']),label='Observed request-to-verification duration, NOT RF airtime') for x in self.engine.events if x['event']=='SWITCH_VERIFIED'])

    def safety_evidence(self,now=None):
        e=self.engine;now=time.time() if now is None else now
        f=e.features();t=e.latest or {};frame=t.get('frame',{});status=e.status or {};sw=e.switch or {}
        current=frame.get('config',1);ctx=context(e.previous,e.scenario)
        rows=[]
        for ident in range(1,73):
            r=[x for x in e.safety_history if x['context']==ctx and x['applied_config']==ident and 0<=now-x['timestamp']<=3600][-30:]
            if r:rows.append((ident,sum(x['attempts'] for x in r),sum(x['received'] for x in r),len(r),len({x['session_id'] for x in r}),max(x['timestamp'] for x in r),len(r)>=2 and all(x['received']/10<.9 for x in r[-2:])))
        elapsed=time.monotonic()-self.started
        return Evidence(now,t.get('timestamp',0.),e.status_time,current,t.get('rx_config',0),status.get('config',0),
            t.get('rx_boot',''),status.get('rx_boot',''),frame.get('boot',''),t.get('phy_ok',False),frame.get('flags')==7,e.continuity_ok,
            status.get('armed',False),self.phase=='CONNECTED',self.controls,self.args.seconds-elapsed,elapsed,sw.get('state','NONE'),
            e.switches,self.args.max_switches,now-sw['requested_utc'] if sw else 1e9,e.dwell,f['pdr'],f['loss_burst'],f['snr_margin_db'],f['snr_trend_db'],f['rssi_dbm'],
            tuple(w['received']/10 for w in e.windows[-2:]),6*cost(25,payload_bytes=60)['packet_airtime_ms'],3000.,tuple(rows),self.args.explore)
    def decision_pipeline(self,log=False):
        e=self.engine;now=time.time();f=e.features()
        planning=self.selectable() if self.controls else self.allowed
        proposal=e.learner.propose(context(e.previous,e.scenario),now,f['current'],f,planning,exploration_due=self.args.explore and e.dwell>=3 and e.dwell%6==0)
        rule=cold_start(f,tuple(i for i in planning if i in self.scope.functionally_tested))
        safety=evaluate(proposal['selected'],proposal['mode'],self.safety_evidence(now),self.scope,rule.selected)
        self.hybrid=dict(rl=proposal,rule=asdict(rule),supervisor=asdict(safety),scope=asdict(self.scope),
            catalog_count=72,firmware_eligible_count=len(self.envelope),functionally_tested=list(self.scope.functionally_tested),rf_qualified=list(self.scope.qualified),
            actual_config=e.latest['frame']['config'] if e.latest else None,switch_verification=e.switch['state'] if e.switch else 'NO_SWITCH',
            labels='SYNTHETIC' if e.sample else 'LIVE_OBSERVATIONS; no automatic physical success inferred from a proposal')
        key=(e.last_unique,len(e.windows),proposal['selected'],safety.decision,safety.reasons,e.switch['state'] if e.switch else None)
        if log and not e.closed and key!=self.last_decision_key:
            self.last_decision_key=key
            e.log('RL_PROPOSAL',proposal=proposal)
            e.log('RULE_ADVICE',rule=asdict(rule))
            e.log('SAFETY_DECISION',decision=asdict(safety),actually_applied=False)
        return self.hybrid
    def snapshot(self):
        with self.lock:
            s=self.engine.snapshot(self.selectable() if self.controls else ()) if self.engine else {}
            pipeline=self.decision_pipeline()
            return dict(s,operating=self.operating_snapshot(pipeline),offline_demo=getattr(self,"demo_report",None),hybrid=pipeline,phase=self.phase,error=self.error,port=self.args.rx,elapsed=time.monotonic()-self.started,
                limit=self.args.seconds,serial_writes=self.writes,controls=self.controls,automatic=self.args.auto and self.controls,
                allowed=list(self.selectable()) if self.controls and not self.commission else [],ready_reason=('Automatic commissioning owns the switch queue' if self.commission else self.ready()),parameters=vars(Parameters()),
                can_reconnect=bool(self.thread and not self.thread.is_alive()),
                recovery=f'On failure, no host retry. RX returns to passive #1; TX recovery timeout is at most {max(recovery_seconds(self.profile,i) for i in self.envelope)} seconds without KEEP. TX lease is {max_lease_seconds(self.profile)//60} minutes. Local hold/release BOOT or removing TX power stops transmission earlier.')

def sample_line(seq,count,config=1,epoch=1,txn=0,flags=7,body=None,boot=1,rxboot=2,gps=False,profile=BASE):
    if body is None:
        c=catalog(profile)[config-1]
        v=[0x5032,2,1,PROFILES[profile][1],boot,rxboot if txn else 0,count,epoch,count,txn,config,config,flags,int(gps),12345678 if gps else 0,76543210 if gps else 0,6 if gps else 0,b'\0'*3,0]
        raw=WIRE.pack(*v);raw=raw[:-4]+struct.pack('<I',zlib.crc32(raw[:-4]))
        regs=bytes([0x85,((7 if c['bandwidth_khz']==125 else 8)<<4)|((c['coding_rate_denominator']-4)<<1),(c['sf']<<4)|4,4|(8 if c['ldro'] else 0),0x80|(c['tx_power_dbm']-2),0x84,0x6c,0x7a,0xe1])
        body=f'DATA,{raw.hex()},{config},{regs.hex()},-77,28'
    s=f'P2,{seq},{rxboot:016x},{body}'.encode();return s+f',{zlib.crc32(s):08x}\n'.encode()

def run_sample(args):
    e=PortableEngine(args.output,args.scenario,sample=True,profile=args.firmware_profile);t=time.time();seq=0
    seq+=1;e.feed(sample_line(seq,0,body=f'STATUS,{e.profile},RX,0,1'),t)
    for count in range(1,62):
        seq+=1;e.feed(sample_line(seq,count,gps=count>30,profile=e.profile),t+12*count)
    e.begin_switch(25,99,t+750);seq+=1;e.feed(sample_line(seq,0,body='EVENT,SYNCED,99,25'),t+751)
    for count in range(1,47):
        seq+=1;e.feed(sample_line(seq,count,25,2,99,gps=True,profile=e.profile),t+760+12*count)
    e.close();print(encoded(dict(sample=True,session=str(e.folder),updates=len(e.learner.records),switch=e.switch['state'])));return e

def serve(app,args):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def answer(self,data,code=200,kind='application/json'):
            data=data.encode() if isinstance(data,str) else data
            self.send_response(code);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(data)
        def do_GET(self):
            if self.path=='/':return self.answer((ROOT/'Application/Final/static/portable_live.html').read_text(encoding='utf-8').replace('__SESSION_TOKEN__',app.token),kind='text/html; charset=utf-8')
            if self.path=='/state':return self.answer(encoded(app.snapshot()))
            if self.path=='/csv':
                with app.lock:return self.answer((app.engine.folder/'observations.csv').read_bytes(),kind='text/csv')
            self.answer('{}',404)
        def do_POST(self):
            if self.headers.get('X-Session-Token')!=app.token:return self.answer('{}',403)
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<=n<=1024:raise ValueError('Request too large')
                data=json.loads(self.rfile.read(n) or b'{}')
                if self.path=='/stop':app.stop_event.set()
                elif self.path=='/connect':
                    if data.get('confirm')!='ONE_READ_ONLY_SESSION':raise ValueError('Fresh explicit read-only connection confirmation required')
                    app.start(reconnect=True)
                elif self.path=='/switch':app.request_switch(data.get('target'))
                else:raise ValueError('Unknown action')
                self.answer(encoded(dict(message='Accepted')))
            except Exception as e:self.answer(encoded(dict(message=str(e))),409)
    server=ThreadingHTTPServer(('127.0.0.1',args.http_port),Handler);server.timeout=.5
    url=f'http://127.0.0.1:{server.server_port}/';print(url,flush=True)
    if not args.no_browser:webbrowser.open(url)
    started=time.monotonic()
    try:
        while not args.serve_seconds or time.monotonic()-started<args.serve_seconds:server.handle_request()
    except KeyboardInterrupt:pass
    finally:
        app.stop_event.set()
        if app.thread:app.thread.join(3)
        server.server_close()

def arguments(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--rx-only',action='store_true');p.add_argument('--rx');p.add_argument('--seconds',type=int,default=120)
    p.add_argument('--scenario',default='UNLABELLED');p.add_argument('--output',type=Path,default=ROOT/'Runtime/LegacyLive/portable-v2')
    p.add_argument('--sample',action='store_true');p.add_argument('--exit-after-sample',action='store_true');p.add_argument('--replay',type=Path)
    p.add_argument('--serial-approved',action='store_true');p.add_argument('--controls-approved',action='store_true');p.add_argument('--rf-scope',default='')
    p.add_argument('--allowed',default='auto');p.add_argument('--auto',action='store_true');p.add_argument('--explore',action='store_true');p.add_argument('--max-switches',type=int,default=1)
    p.add_argument('--firmware-profile',choices=tuple(PROFILES),default=BASE)
    p.add_argument('--field',action='store_true');p.add_argument('--commission',action='store_true');p.add_argument('--commission-plan',action='store_true');p.add_argument('--commission-report',action='store_true')
    p.add_argument('--qualification-file',type=Path);p.add_argument('--hybrid-demo',action='store_true');p.add_argument('--hybrid-replay',type=Path)
    p.add_argument('--http-port',type=int,default=8766);p.add_argument('--no-browser',action='store_true');p.add_argument('--serve-seconds',type=float,default=0)
    a=p.parse_args(argv)
    if a.field:a.auto=True;a.explore=True;a.controls_approved=True
    if a.commission:a.controls_approved=True
    if a.firmware_profile!=BASE and (a.hybrid_demo or a.hybrid_replay or a.replay):p.error('Historical replay/demo retain their recorded BASE profile; --sample supports the selected profile')
    if a.commission and (a.auto or a.explore):p.error('Commissioning and normal automatic policy are separate session modes')
    envelope=firmware_ids(a.firmware_profile)
    if a.allowed=='auto':
        a.allowed=envelope
        if a.qualification_file:
            raw=json.loads(a.qualification_file.read_text(encoding='utf-8'))
            a.allowed=tuple(i for i in envelope if i in raw.get('qualified_ids',[]))
    else:a.allowed=tuple(int(x) for x in a.allowed.split(','))
    if not 30<=a.seconds<=max_lease_seconds(a.firmware_profile) or not 1<=a.max_switches<=4:p.error(f'Duration 30..{max_lease_seconds(a.firmware_profile)}; switch limit 1..4')
    if not a.allowed or len(set(a.allowed))!=len(a.allowed) or any(i not in [r['config'] for r in catalog(a.firmware_profile) if r['software_eligible']] for i in a.allowed):p.error('Allowed IDs must be unique within the conditional physical envelope')
    if (a.auto or a.explore) and not a.controls_approved:p.error('Automatic/exploration controls require explicit controls approval')
    if a.controls_approved and (len(a.rf_scope.strip())<12 or a.seconds<240):p.error('Control requires a documented RF scope and >=240 seconds')
    if a.sample and a.controls_approved:p.error('Offline sample cannot have hardware authority')
    if a.controls_approved or a.qualification_file:
        try:load_scope(a.qualification_file,a.allowed,time.time(),a.firmware_profile)
        except ValueError as error:p.error(str(error))
        if not a.qualification_file:p.error('RF qualification file required; --rf-scope text alone is not equipment qualification')
    if a.commission and a.seconds<600:p.error('Commissioning needs a bounded >=600 second session')
    if a.commission and a.qualification_file and not load_scope(a.qualification_file,a.allowed,time.time(),a.firmware_profile).commissioning_allowed:p.error('No explicit commissioning IDs/reference in RF scope')
    return a

def main(argv=None):
    a=arguments(argv)
    if a.commission_plan or a.commission_report:
        app=Live(a)
        print(encoded(dict(mode='OFFLINE_COMMISSIONING_STATUS',hardware_operations=0,firmware_ids=list(app.envelope),
            functionally_tested=list(app.scope.functionally_tested),rf_qualified=list(app.scope.qualified),selectable=list(app.selectable()),
            rows=commissioning_plan(app.scope,app.ledger,app.allowed,time.time()))),flush=True)
        return 0
    if a.hybrid_demo or a.hybrid_replay:
        from .hybrid_demo import run_demo,replay_hardware
        return replay_hardware(a) if a.hybrid_replay else run_demo(a)
    if a.replay:
        # Rebuild the recorded policy in a new database; preserve original domains, IDs and rewards.
        dest=a.output/'replayed_learner.sqlite3';s=ExperienceStore.restore(a.replay,dest);print(encoded(dict(rebuilt_updates=len(s.experiences()),database=str(dest),domain=s.domain)));s.close();return 0
    app=Live(a)
    if a.sample:
        app.engine=run_sample(a);app.phase='OFFLINE_SAMPLE_COMPLETE';app.started=time.monotonic()
        if a.exit_after_sample:return 0
    else:
        if not a.rx:a.rx=input('Receiver COM port (no transmitter port required): ').strip().upper()
        if not re.fullmatch(r'COM[1-9][0-9]*',a.rx):raise ValueError('Explicit current receiver COM port required')
        if not a.serial_approved:
            print(f'One RX {a.rx} session, 115200 8N1, <= {a.seconds}s. Opening/closing may reset via USB driver. No automatic reconnect.')
            if input(f'Type READ {a.rx} to approve: ')!=f'READ {a.rx}':raise ValueError('No serial authorization')
        if a.controls_approved:
            print(f'RF scope: {a.rf_scope}. One ARM; <= {a.max_switches} SETs among {a.allowed}; firmware bounded handshakes/KEEP; one DISARM on healthy stop. Auto={a.auto}, exploration={a.explore}. TX must have separate local activation authority.')
            if input(f'Type ARM {a.rx} to authorize this exact RF-control scope: ')!=f'ARM {a.rx}':raise ValueError('No RF control authorization')
        app.start()
    serve(app,a);return 0

if __name__=='__main__':raise SystemExit(main())
