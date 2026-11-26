"""Bounded commissioning progress; physical PASS requires saved wire/window evidence."""
from pathlib import Path
import hashlib,json,os,time
from .store import encoded,digest
from .profiles import BASE,PROFILES,firmware_ids
from .timing import commissioning_seconds,link_timeout_seconds
from . import PORTABLE,PORTABLE_SAMPLE,DEMO8_LIVE
from .profiles import DEMO8

def firmware_fingerprint(root,profile=BASE):
    base=Path(root)/'Firmware'/PROFILES[profile][0]
    return digest({str(p.relative_to(base)):hashlib.sha256(p.read_bytes()).hexdigest()
        for role,name in [('TX','Transmitter'),('RX','Receiver')]
        for p in sorted((base/role/(name+'_Portable')).glob('*')) if p.suffix in ('.ino','.h')})

class CommissioningLedger:
    def __init__(self,path,domain,identity):
        self.path=Path(path);self.domain=domain;self.identity=identity;self.rows=[]
        if domain not in ('LIVE','SYNTHETIC'):raise ValueError('Explicit commissioning domain required')
        if self.path.exists():
            for line in self.path.read_text(encoding='utf-8').splitlines():
                entry=json.loads(line);row=entry['body']
                if entry['sha256']!=digest(row) or row['domain']!=domain:raise ValueError('Commissioning digest/domain mismatch')
                self.rows.append(row)
        # An interrupted START is never a PASS and is never automatically retried.
    def append(self,**fields):
        row=dict(version='COMMISSIONING_1',domain=self.domain,identity=self.identity,timestamp=time.time(),**fields)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.path.open('a',encoding='utf-8') as f:
            f.write(encoded(dict(body=row,sha256=digest(row)))+'\n');f.flush();os.fsync(f.fileno())
        self.rows.append(row);return row
    def latest(self):
        return {r['config']:r for r in self.rows if r['identity']==self.identity}
    def verified_ids(self):
        good=[]
        for i,r in self.latest().items():
            if r['result']!='PASS':continue
            path=Path(r['raw_path'])
            if not path.is_file():continue
            with path.open('rb') as f:raw=f.read(r['raw_prefix_bytes'])
            if len(raw)!=r['raw_prefix_bytes'] or hashlib.sha256(raw).hexdigest()!=r['raw_prefix_sha256']:continue
            if r['domain']=='LIVE' and r.get('observation_domain')!=(DEMO8_LIVE if r.get('firmware_profile')==DEMO8 else PORTABLE):continue
            verification=r.get('verification')
            baseline=verification=='VERIFIED_BASELINE_RX_WIRE_AND_REGISTERS' and i==1 and r.get('txn')==0
            if verification not in ('VERIFIED_FROM_RX_WIRE_AND_REGISTERS','VERIFIED_SYNTHETIC_ONLY') and not baseline:continue
            if r['domain']=='LIVE' and verification!='VERIFIED_FROM_RX_WIRE_AND_REGISTERS' and not baseline:continue
            if len(r.get('verification_packets',[]))<3 or r.get('received',0)<10 or r.get('attempts',0)<10:continue
            good.append(i)
        return tuple(sorted(good))

def plan(scope,ledger,requested,now):
    previous=ledger.latest();passed=set(ledger.verified_ids());rows=[]
    demo8=scope.firmware_profile==DEMO8
    for ident in requested:
        reasons=[];old=previous.get(ident);result=old['result'] if old else 'PENDING'
        if ident not in firmware_ids(scope.firmware_profile):reasons.append('OUTSIDE_FIRMWARE_ENVELOPE')
        if not demo8 and not scope.valid(now):reasons.append('RF_QUALIFICATION_MISSING_OR_EXPIRED')
        if not demo8 and ident not in scope.qualified:reasons.append('NOT_RF_QUALIFIED')
        if ident not in scope.operator_allowed:reasons.append('OUTSIDE_OPERATOR_SCOPE')
        if not demo8 and ident not in scope.commissioning_allowed:reasons.append('NO_EXPLICIT_COMMISSIONING_AUTHORITY')
        if ident in passed:reasons.append('ALREADY_PASSED')
        elif old and (demo8 or ident not in scope.commissioning_retry or not scope.retry_reference or any(r['identity']==ledger.identity and r['config']==ident and r.get('retry_reference')==scope.retry_reference for r in ledger.rows)):reasons.append('PRIOR_ATTEMPT_REQUIRES_REVIEW_NO_AUTO_RETRY')
        rows.append(dict(config=ident,result=result,eligible=not reasons,reasons=reasons,previous=old))
    return rows

class CommissioningRun:
    def __init__(self,ledger,requested):
        self.ledger=ledger;self.requested=tuple(requested);self.pending=None;self.message='Waiting for verified stable source';self.ended=False
    def begin_baseline(self,engine,now,retry_reference='',authority_reference=''):
        """Validate the actual startup PHY without pretending a SET or SYNCED occurred."""
        if self.pending or engine.sample!=(self.ledger.domain=='SYNTHETIC'):raise ValueError('Baseline commissioning state/domain mismatch')
        f=engine.latest['frame']
        if f['config']!=1 or not engine.latest['phy_ok'] or f['flags']!=7:raise ValueError('Baseline requires stable actual #1')
        self.pending=dict(kind='BASELINE',config=1,session_id=engine.session_id,txn=0,
            deadline=now+commissioning_seconds(engine.profile,1,1),first_window=len(engine.windows),
            retry_reference=retry_reference,authority_reference=authority_reference,
            rx_boot=engine.latest['rx_boot'],tx_boot=f['boot'],epoch=f['epoch'],
            censor_count=sum(x['event']=='CENSORED' for x in engine.events))
        self.ledger.append(config=1,result='STARTED',reason='OBSERVE_BASELINE_ONLY_NO_SET',session_id=engine.session_id,txn=0,
            retry_reference=retry_reference,authority_reference=authority_reference)
        self.message='Observing startup #1: verified registers and >=10 accepted receptions; no SET'
    def finish_baseline(self,engine,result,reason):
        p=self.pending
        windows=[w for w in engine.windows[p['first_window']:] if w['applied_config']==1]
        received=sum(w['received'] for w in windows);attempts=sum(w['attempts'] for w in windows)
        rows=[json.loads(b) for b, in engine.store.db.execute('SELECT body FROM portable_packets WHERE session=?',(engine.session_id,))]
        samples=[s for s in rows if s['config']==1 and s['phy_ok'] and s['stable'] and s['tx_boot']==p['tx_boot'] and s['rx_boot']==p['rx_boot'] and s['epoch']==p['epoch']]
        keys=sorted({(s['tx_boot'],s['epoch'],s['attempt_counter']) for s in samples})
        if result=='PASS' and (received<10 or len(keys)<3 or not windows):raise ValueError('Baseline has no complete verified window')
        engine.raw.flush();raw_path=engine.folder/'raw.jsonl';raw=raw_path.read_bytes()
        row=self.ledger.append(config=1,result=result,reason=reason,session_id=engine.session_id,session_path=str(engine.folder),
            retry_reference=p['retry_reference'],authority_reference=p['authority_reference'],firmware_profile=engine.profile,
            rx_boot=p['rx_boot'],tx_boot=p['tx_boot'],txn=0,observation_domain=engine.domain,
            raw_path=str(raw_path),raw_prefix_bytes=len(raw),raw_prefix_sha256=hashlib.sha256(raw).hexdigest(),
            verification='VERIFIED_SYNTHETIC_ONLY' if engine.sample else 'VERIFIED_BASELINE_RX_WIRE_AND_REGISTERS',
            verification_packets=keys[:3],window_ids=[w['experience_id'] for w in windows],
            attempts=attempts,received=received,estimated_missing=attempts-received,pdr=received/attempts if attempts else None,
            note='Observed startup baseline only; NO switch, NO RF qualification, NO inferred target trials')
        self.pending=None;self.message=result+': '+reason
        if result!='PASS':self.ended=True
        return row
    def begin(self,engine,target,now,retry_reference='',authority_reference=''):
        if self.pending:raise ValueError('One commissioning target at a time')
        if engine.sample!=(self.ledger.domain=='SYNTHETIC'):raise ValueError('Physical/synthetic commissioning domain mismatch')
        self.pending=dict(config=target,session_id=engine.session_id,txn=engine.switch['txn'],deadline=now+commissioning_seconds(engine.profile,engine.latest['frame']['config'],target),
            retry_reference=retry_reference,authority_reference=authority_reference,first_window=len(engine.windows),rx_boot=engine.latest['rx_boot'],tx_boot=engine.latest['frame']['boot'],
            censor_count=sum(x['event']=='CENSORED' for x in engine.events))
        self.ledger.append(config=target,result='STARTED',reason='ONE_SUPERVISED_SWITCH_INTENT_BEFORE_WRITE',session_id=engine.session_id,txn=engine.switch['txn'],retry_reference=retry_reference,authority_reference=authority_reference)
        self.message='Verifying target handshake then collecting >=10 accepted receptions'
    def finish(self,engine,result,reason):
        p=self.pending
        if not p:return None
        if p.get('kind')=='BASELINE':return self.finish_baseline(engine,result,reason)
        windows=[w for w in engine.windows[p['first_window']:] if w['applied_config']==p['config']]
        sw=engine.switch or {}
        if result=='PASS' and (sw.get('target')!=p['config'] or sw.get('txn')!=p['txn']):raise ValueError('Commissioning transaction replaced; no PASS')
        engine.raw.flush();raw_path=engine.folder/'raw.jsonl';raw=raw_path.read_bytes()
        received=sum(w['received'] for w in windows);attempts=sum(w['attempts'] for w in windows)
        samples=[json.loads(body) for body, in engine.store.db.execute('SELECT body FROM portable_packets WHERE session=?',(engine.session_id,))]
        samples=[s for s in samples if s['config']==p['config'] and s['phy_ok'] and s['stable'] and s['tx_boot']==p['tx_boot'] and s['epoch']>sw.get('source_epoch',0)]
        if result=='PASS' and (sw.get('state')!=('VERIFIED_SYNTHETIC_ONLY' if engine.sample else 'VERIFIED_FROM_RX_WIRE_AND_REGISTERS') or received<10 or not windows):raise ValueError('No physical commissioning PASS without wire verification and real windows')
        row=self.ledger.append(config=p['config'],result=result,reason=reason,session_id=engine.session_id,session_path=str(engine.folder),
            retry_reference=p['retry_reference'],authority_reference=p['authority_reference'],firmware_profile=engine.profile,rx_boot=p['rx_boot'],tx_boot=p['tx_boot'],txn=p['txn'],observation_domain=engine.domain,
            raw_path=str(raw_path),raw_prefix_bytes=len(raw),raw_prefix_sha256=hashlib.sha256(raw).hexdigest(),
            verification=sw.get('state'),verification_packets=sw.get('packets',[]),window_ids=[w['experience_id'] for w in windows],
            attempts=attempts,received=received,estimated_missing=attempts-received,pdr=received/attempts if attempts else None,
            rssi_dbm=[s['rssi_dbm'] for s in samples],snr_db=[s['snr_db'] for s in samples],
            note='Functional commissioning only; no RF qualification or statistical reliability is granted')
        self.pending=None;self.message=result+': '+reason
        if result!='PASS':self.ended=True
        return row
    def observe(self,engine,now):
        if not self.pending:return None
        p=self.pending;latest=engine.latest or {};sw=engine.switch or {};status=engine.status or {}
        if latest.get('rx_boot')!=p['rx_boot'] or latest.get('frame',{}).get('boot')!=p['tx_boot'] or status.get('rx_boot')!=p['rx_boot']:
            return self.finish(engine,'FAIL','UNEXPECTED_BOOT_ID')
        if p.get('kind')=='BASELINE':
            if latest.get('frame',{}).get('config')!=1 or latest['frame']['epoch']!=p['epoch'] or status.get('config')!=1:return self.finish(engine,'FAIL','BASELINE_CHANGED')
            if sum(x['event']=='CENSORED' for x in engine.events)!=p['censor_count']:return self.finish(engine,'FAIL','BASELINE_CONTINUITY_UNCERTAIN')
            if now>=p['deadline']:return self.finish(engine,'INCOMPLETE','BASELINE_COLLECTION_TIMEOUT')
            if now-latest.get('timestamp',0)>link_timeout_seconds(engine.profile,1):return self.finish(engine,'FAIL','BASELINE_PACKET_TIMEOUT')
            if sum(w['received'] for w in engine.windows[p['first_window']:] if w['applied_config']==1)>=10:
                return self.finish(engine,'PASS','BASELINE_REGISTERS_UNIQUE_PACKETS_AND_ACCEPTED_WINDOW_NO_SWITCH')
            return None
        if sw.get('target')!=p['config'] or sw.get('txn')!=p['txn']:return self.finish(engine,'FAIL','COMMISSIONING_TRANSACTION_REPLACED')
        if sw.get('state','').startswith('FAILED'):return self.finish(engine,'FAIL',sw['state'])
        new_censors=[r for r in engine.events if r['event']=='CENSORED'][p['censor_count']:]
        if any(r['reason'] not in ('PHY_UNVERIFIED_OR_TRANSITION','VERIFICATION_PACKETS_EXCLUDED') for r in new_censors):return self.finish(engine,'FAIL','UNCERTAIN_SERIAL_OR_PACKET_CONTINUITY')
        if now>=p['deadline']:return self.finish(engine,'INCOMPLETE','BOUNDED_TARGET_COLLECTION_TIMEOUT')
        gap=max(link_timeout_seconds(engine.profile,p['config']),link_timeout_seconds(engine.profile,latest.get('frame',{}).get('config',1)))
        if now-latest.get('timestamp',0)>gap:return self.finish(engine,'FAIL','NO_TARGET_PACKET_FOR_'+str(gap)+'_SECONDS')
        windows=[w for w in engine.windows[p['first_window']:] if w['applied_config']==p['config']]
        if sw.get('state') in ('VERIFIED_SYNTHETIC_ONLY','VERIFIED_FROM_RX_WIRE_AND_REGISTERS') and sum(w['received'] for w in windows)>=10:
            return self.finish(engine,'PASS','HANDSHAKE_REGISTERS_THREE_TARGET_PACKETS_AND_ACCEPTED_WINDOW')
        return None
    def snapshot(self,scope,now):
        return dict(domain=self.ledger.domain,identity=self.ledger.identity,pending=self.pending,message=self.message,
            rows=plan(scope,self.ledger,self.requested,now),passed=list(self.ledger.verified_ids()),ended=self.ended)
