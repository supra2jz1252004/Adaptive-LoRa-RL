"""Portable V2 wire/accounting and persistence, reusing the constrained learner."""
from dataclasses import asdict
from collections import deque
from types import MappingProxyType
from .hybrid_policy import features as signal_features
import csv,hashlib,json,math,re,struct,time,uuid,zlib
from pathlib import Path
from .profiles import config_by_id,catalog_ids,control_id,DEMO8
from . import PORTABLE,PORTABLE_SAMPLE,DEMO8_LIVE,DEMO8_SAMPLE
from .learning import Learner,Parameters,context,cost,wilson,reward_value
from .store import ExperienceStore,digest,encoded

WIRE=struct.Struct('<HBBIQQIIIIBBBBiiB3sI')
from .profiles import BASE as PROFILE,POWER,FULL,PROFILES,firmware_ids
from .timing import verification_seconds
ALL_ACTIONS=tuple(range(1,73))

def catalog(profile=PROFILE):
    rows=[]
    for ident in catalog_ids(profile):
        c=config_by_id(ident,profile)
        reason='CONDITIONAL_RF_SCOPE_REQUIRED'
        if c.tx_power_dbm>10:reason='POWER_SPECIFIC_RF_AND_FUNCTIONAL_EVIDENCE_REQUIRED' if profile in (POWER,FULL) else 'HIGH_POWER_NOT_QUALIFIED'
        elif c.sf>10:reason='SF11_SF12_PHYSICAL_PHY_VALIDATION_PENDING'
        if c.config_id in firmware_ids(profile):reason='RF_AND_FUNCTIONAL_EVIDENCE_REQUIRED'
        rows.append(dict(config=c.config_id,**asdict(c),software_eligible=c.config_id in firmware_ids(profile),
                         ldro=(2**c.sf)/(c.bandwidth_khz*1000)>.016,restriction=reason,
                         airtime_60_bytes_ms=cost(c.config_id,payload_bytes=60,profile=profile)['packet_airtime_ms']))
    return rows

def registers_ok(config,raw,profile=PROFILE):
    c=config_by_id(config,profile)
    if len(raw)!=9:return False
    return (raw[0]&0x87==0x85 and raw[1]==((7 if c.bandwidth_khz==125 else 8)<<4)|((c.coding_rate_denominator-4)<<1)
        and raw[2]&0xf4==(c.sf<<4)|4 and bool(raw[3]&8)==((2**c.sf)/(c.bandwidth_khz*1000)>.016)
        and raw[4]==0x80|(c.tx_power_dbm-2) and raw[5]&7==4 and raw[6:]==bytes.fromhex('6c7ae1'))

def decode_frame(raw,profile=PROFILE):
    if len(raw)!=60:raise ValueError('Portable frame must be exactly 60 bytes')
    v=WIRE.unpack(raw)
    magic,version,kind,pair,boot,peer,seq,epoch,count,txn,cfg,target,flags,fix,lat,lon,sats,reserved,crc=v
    if (magic,version,pair)!=(0x5032,2,PROFILES[profile][1]) or not boot or kind not in range(1,9) or crc!=zlib.crc32(raw[:-4]):
        raise ValueError('Wire version, pair identity or CRC invalid')
    if cfg not in catalog_ids(profile) or target not in catalog_ids(profile) or flags>7 or fix not in (0,1) or sats>99 or reserved!=b'\0'*3:
        raise ValueError('Invalid catalog/flags/GPS fields')
    if not -90000000<=lat<=90000000 or not -180000000<=lon<=180000000 or not fix and (lat or lon):
        raise ValueError('Invalid or fabricated GPS fix')
    if kind==1 and (not seq or not epoch or not count):raise ValueError('DATA requires positive counters')
    return dict(kind=kind,boot=f'{boot:016x}',peer=f'{peer:016x}',seq=seq,epoch=epoch,count=count,txn=txn,
                config=cfg,target=target,flags=flags,gps_valid=bool(fix),latitude=lat/1e6 if fix else None,
                longitude=lon/1e6 if fix else None,satellites=sats,raw_payload_hex=raw.hex())

def parse(raw,profile=PROFILE):
    if type(raw) is not bytes or len(raw)>512:raise ValueError('Bounded bytes required')
    text=raw.rstrip(b'\r\n').decode('ascii','strict')
    if not text.startswith('P2,'):return None
    body,crc=text.rsplit(',',1)
    if not re.fullmatch('[0-9a-f]{8}',crc) or zlib.crc32(body.encode())!=int(crc,16):raise ValueError('Serial checksum mismatch')
    p=body.split(',')
    if len(p)<5 or not p[1].isdigit() or not 1<=int(p[1])<=0xffffffff or not re.fullmatch('[0-9a-f]{16}',p[2]):
        raise ValueError('Serial identity/counter malformed')
    t=dict(serial_seq=int(p[1]),rx_boot=p[2],type=p[3])
    if p[3]=='DATA':
        if len(p)!=9:raise ValueError('DATA field count')
        f=decode_frame(bytes.fromhex(p[4]),profile);cfg=int(p[5]);regs=bytes.fromhex(p[6]);rssi=int(p[7]);snr=int(p[8])
        if f['kind']!=1 or not -164<=rssi<=0 or not -128<=snr<=127:raise ValueError('DATA signal/kind invalid')
        t.update(frame=f,rx_config=cfg,registers_hex=regs.hex(),phy_ok=registers_ok(cfg,regs,profile) and cfg==f['config'] and bool(f['flags']&1),rssi_dbm=rssi,snr_db=snr/4)
    elif p[3]=='STATUS':
        if len(p)!=8 or p[4]!=profile or p[5]!='RX' or p[6] not in ('0','1') or int(p[7]) not in catalog_ids(profile):
            raise ValueError('Not matching portable receiver status')
        t.update(profile=p[4],armed=p[6]=='1',config=int(p[7]))
    elif p[3]=='EVENT':
        if len(p)!=7 or not re.fullmatch('[A-Z0-9_]{1,48}',p[4]):raise ValueError('Malformed event')
        t.update(event=p[4],txn=int(p[5]),config=int(p[6]))
    else:raise ValueError('Unknown portable telemetry')
    return t

class PortableEngine:
    def __init__(self,root,scenario='UNLABELLED',sample=False,session_id=None,parameters=None,profile=PROFILE):
        if not 1<=len(scenario)<=80:raise ValueError('Scenario length')
        firmware_ids(profile);self.profile=profile
        self.root=Path(root) if profile==PROFILE else Path(root)/profile;self.sample=sample;self.scenario=scenario
        self.actions=catalog_ids(profile)
        self.domain=(DEMO8_SAMPLE if sample else DEMO8_LIVE) if profile==DEMO8 else (PORTABLE_SAMPLE if sample else PORTABLE)
        self.session_id=session_id or time.strftime('%Y%m%dT%H%M%S',time.gmtime())+'-'+uuid.uuid4().hex[:10]
        if not re.fullmatch('[A-Za-z0-9_-]{8,80}',self.session_id):raise ValueError('Session identity')
        self.folder=self.root/('samples' if sample else 'live')/'sessions'/self.session_id
        self.folder.mkdir(parents=True,exist_ok=False)
        self.store=ExperienceStore(self.folder.parent.parent/'learner.sqlite3',self.domain)
        self.learner=Learner(self.store,parameters,actions=self.actions,payload_bytes=60,profile=profile)
        self.safety_history=tuple(MappingProxyType(dict(r)) for r in self.store.experiences())
        self.store.db.executescript('CREATE TABLE IF NOT EXISTS portable_packets(id INTEGER PRIMARY KEY,session TEXT,body TEXT,sha TEXT); CREATE TABLE IF NOT EXISTS portable_catalog(config INTEGER PRIMARY KEY,body TEXT);')
        for body,sha in self.store.db.execute('SELECT body,sha FROM portable_packets'):
            if hashlib.sha256(body.encode()).hexdigest()!=sha:raise ValueError('Portable packet integrity failure')
        with self.store.db:
            for row in catalog(self.profile):self.store.db.execute('INSERT OR IGNORE INTO portable_catalog VALUES (?,?)',(row['config'],encoded(row)))
        self.raw=(self.folder/'raw.jsonl').open('x',encoding='utf-8')
        self.chunks=(self.folder/'serial_chunks.jsonl').open('x',encoding='utf-8')
        self.csv_file=(self.folder/'observations.csv').open('x',newline='',encoding='utf-8')
        self.csv=csv.DictWriter(self.csv_file,fieldnames=['timestamp','session_id','rx_boot','tx_boot','packet_seq','epoch','attempt_counter','config','sf','bandwidth_khz','cr','power_dbm','gps_valid','latitude','longitude','satellites','rssi_dbm','snr_db','phy_ok','stable','raw_payload_hex'])
        self.csv.writeheader()
        # Signal features still use their unchanged last eight samples. DEMO8
        # additionally retains eleven anchors for independent recovery evidence.
        self.signal_history=deque(maxlen=11 if self.profile==DEMO8 else 8);self.window_features=None;self.status_time=0.;self.continuity_ok=False
        self.store.db.execute('CREATE TABLE IF NOT EXISTS hybrid_context(experience_id TEXT PRIMARY KEY,body TEXT NOT NULL,sha TEXT NOT NULL)');self.store.db.commit()
        for body,sha in self.store.db.execute('SELECT body,sha FROM hybrid_context ORDER BY rowid DESC LIMIT 480'):
            row=json.loads(body)
            if digest(row)!=sha:raise ValueError('Pre-action feature digest mismatch')
            self.learner.feature_records[row['experience_id']]=row['features']
        self.last_serial=None;self.anchor=None;self.seen={};self.hashes=[];self.latest=None;self.status=None
        self.previous=None;self.dwell=0;self.received=0;self.duplicates=0;self.censored=[];self.events=[];self.windows=[]
        self.switch=None;self.buffer=bytearray();self.drop=False;self.closed=False;self.last_utc=0
        self.verified_config=None;self.initial_updates=len(self.learner.records);self.last_unique=None;self.switches=0
        (self.folder/'metadata.json').write_text(encoded(dict(profile=self.profile,domain=self.domain,session_id=self.session_id,scenario=scenario,
            actions=list(self.actions),parameters=asdict(self.learner.p),accounting='RX-observed TX counters; inferred end-to-end losses, not paired TX serial completions',
            gps='No fix is distinct from no radio data',physical_rf_qualification=False,synthetic=sample))+'\n')
    def log(self,event,**fields):
        row=dict(event=event,timestamp=self.last_utc,session_id=self.session_id,**fields);self.events.append(row);self.store.audit(row)
    def censor(self,reason):
        if self.anchor:self.censored.append(dict(reason=reason,anchor=self.anchor,observed_unsealed=list(self.seen)))
        self.anchor=None;self.seen={};self.hashes=[];self.previous=None;self.dwell=0;self.continuity_ok=False;self.signal_history.clear();self.window_features=None
        self.log('CENSORED',reason=reason)
    def feed_chunk(self,data,stamp):
        if type(data) is not bytes or len(data)>4096:raise ValueError('Serial chunk must be bounded bytes')
        self.chunks.write(encoded(dict(timestamp=stamp,raw_hex=data.hex(),sha256=hashlib.sha256(data).hexdigest()))+'\n');self.chunks.flush()
        for b in data:
            if b==10:
                if not self.drop and self.buffer:self.feed(bytes(self.buffer)+b'\n',stamp)
                self.buffer.clear();self.drop=False
            elif not self.drop:
                self.buffer.append(b)
                if len(self.buffer)>512:
                    self.last_utc=stamp;self.raw.write(encoded(dict(timestamp=stamp,raw_hex=bytes(self.buffer).hex(),sha256=hashlib.sha256(self.buffer).hexdigest(),framing_error=True))+'\n');self.raw.flush()
                    self.censor('OVERSIZED_SERIAL_LINE');self.buffer.clear();self.drop=True
    def feed(self,raw,stamp):
        self.last_utc=stamp;h=hashlib.sha256(raw).hexdigest()
        self.raw.write(encoded(dict(timestamp=stamp,raw_hex=raw.hex(),sha256=h))+'\n');self.raw.flush()
        try:t=parse(raw,self.profile)
        except (ValueError,UnicodeError) as error:
            self.censor('MALFORMED_SERIAL:'+str(error));return
        if t is None:return
        if self.last_serial and (t['rx_boot']!=self.last_serial[0] or t['serial_seq']!=self.last_serial[1]+1):
            self.censor('RX_REBOOT_OR_SERIAL_GAP')
            if self.switch and self.switch['state']=='VERIFYING':self.switch['state']='FAILED_SERIAL_GAP'
        self.last_serial=(t['rx_boot'],t['serial_seq'])
        if t['type']=='STATUS':self.status=t;self.status_time=stamp;return
        if t['type']=='EVENT':
            self.log(t['event'],txn=t['txn'],config=t['config'])
            if self.switch and t['txn']==self.switch['txn']:
                if t['event']=='SYNCED' and t['config']==self.switch['target']:self.switch['synced']=True
                elif any(v in t['event'] for v in ('RECOVERY','FAILED','REJECTED','SWITCH_TIMEOUT','DISARM','LEASE_EXPIRED')):
                    self.switch['state']='FAILED_'+t['event'];self.censor(t['event'])
            if t['event'] in ('TX_SESSION_CHANGED','RECOVERY_BASELINE','LINK_TIMEOUT','HOST_DISARM','LEASE_EXPIRED'):
                self.censor(t['event'])
            return
        f=t['frame'];self.received+=1;self.latest=dict(t,timestamp=stamp)
        c=config_by_id(f['config'],self.profile);row=dict(timestamp=stamp,session_id=self.session_id,rx_boot=t['rx_boot'],tx_boot=f['boot'],packet_seq=f['seq'],epoch=f['epoch'],attempt_counter=f['count'],config=f['config'],sf=c.sf,bandwidth_khz=c.bandwidth_khz,cr=c.coding_rate_denominator,power_dbm=c.tx_power_dbm,gps_valid=f['gps_valid'],latitude=f['latitude'],longitude=f['longitude'],satellites=f['satellites'],rssi_dbm=t['rssi_dbm'],snr_db=t['snr_db'],phy_ok=t['phy_ok'],stable=f['flags']==7,raw_payload_hex=f['raw_payload_hex'])
        self.csv.writerow(row);self.csv_file.flush()
        body=encoded(row)
        with self.store.db:self.store.db.execute('INSERT INTO portable_packets(session,body,sha) VALUES (?,?,?)',(self.session_id,body,hashlib.sha256(body.encode()).hexdigest()))
        identity=(f['boot'],f['epoch'],f['config']);unique=(*identity,f['count'])
        if self.last_unique==unique:self.duplicates+=1;return
        self.last_unique=unique
        if not t['phy_ok'] or f['flags']!=7:self.censor('PHY_UNVERIFIED_OR_TRANSITION');return
        if self.switch and self.switch['state']=='VERIFYING':
            sw=self.switch
            if stamp>=sw['deadline']:sw['state']='FAILED_DEADLINE';self.censor('SWITCH_DEADLINE');return
            if f['boot']!=sw['tx_boot']:sw['state']='FAILED_TX_REBOOT';self.censor('SWITCH_TX_REBOOT');return
            if sw['synced'] and f['config']==sw['target'] and f['txn']==sw['txn'] and f['peer']==t['rx_boot'] and f['epoch']>sw['source_epoch']:
                key=(f['boot'],f['epoch'],f['count'])
                if sw['packets'] and (key[1]!=sw['packets'][-1][1] or key[2]<=sw['packets'][-1][2]):
                    sw['state']='FAILED_TARGET_COUNTER';self.censor('SWITCH_TARGET_COUNTER');return
                sw['packets'].append(key)
                if len(sw['packets'])>=3:
                    sw['state']='VERIFIED_FROM_RX_WIRE_AND_REGISTERS' if not self.sample else 'VERIFIED_SYNTHETIC_ONLY'
                    self.verified_config=sw['target'];self.log('SWITCH_VERIFIED',evidence=sw.copy());self.censor('VERIFICATION_PACKETS_EXCLUDED')
            return
        if self.switch and self.switch['state'].startswith('FAILED'):return
        if self.switch and self.switch['state'].startswith('VERIFIED') and f['config']==self.switch['target'] and f['txn']==self.switch['txn']:
            self.switch['post_verification_packets']+=1
        if self.status and self.status['config']==f['config'] and self.status['rx_boot']==t['rx_boot']:self.verified_config=f['config']
        if self.anchor and tuple(self.anchor['identity'])!=identity:self.censor('TX_REBOOT_EPOCH_OR_CONFIG_CHANGE')
        if self.anchor and (f['count']<=self.anchor['last_count'] or f['seq']-self.anchor['last_seq']!=f['count']-self.anchor['last_count']):
            self.censor('TX_COUNTER_INCONSISTENT')
        self.signal_history.append(dict(timestamp=stamp,rssi_dbm=t['rssi_dbm'],snr_db=t['snr_db'],gps_valid=f['gps_valid'],latitude=f['latitude'],longitude=f['longitude']))
        if self.profile==DEMO8:
            self.signal_history[-1].update(config=f['config'],boot=f['boot'],epoch=f['epoch'],counter=f['count'])
        if self.anchor is None:
            self.window_features=self.features()
            self.anchor=dict(identity=identity,start=f['count'],last_count=f['count'],last_seq=f['seq'],rx_boot=t['rx_boot']);self.hashes=[h];return
        if f['count']-self.anchor['last_count']>200:self.censor('COUNTER_JUMP_EXCEEDS_BOUNDED_ACCOUNTING');return
        self.continuity_ok=True
        self.anchor.update(last_count=f['count'],last_seq=f['seq']);self.seen[f['count']]=h;self.hashes.append(h)
        while f['count']-self.anchor['start']>=10:
            first=self.anchor['start']+1;last=first+9;got=[i for i in range(first,last+1) if i in self.seen]
            received=len(got);tail=last-max(got) if got else 10;ctx=context(self.previous,self.scenario)
            source=digest(dict(anchor=self.anchor,first=first,last=last,hashes=self.hashes))
            e=dict(experience_id=digest(dict(domain=self.domain,session=self.session_id,boot=f['boot'],epoch=f['epoch'],first=first)),
                   domain=self.domain,session_id=self.session_id,context=ctx,applied_config=f['config'],recommended_config=None,
                   attempts=10,received=received,trailing_loss_burst=tail,timestamp=stamp,complete=True,censored=False,qualified=True,
                   source_sha256=source,coverage_receipt='PORTABLE_V2_COUNTER_ANCHORS_SERIAL_CONTIGUOUS',control_airtime_ms=0.,listening_ms=0.)
            added=self.learner.update(e)
            if added:self.safety_history+=(MappingProxyType(dict(e)),)
            feature_body=encoded(dict(version='HYBRID_CONTEXT_1',experience_id=e['experience_id'],features=self.window_features,source_sha256=e['source_sha256']))
            with self.store.db:self.store.db.execute('INSERT OR IGNORE INTO hybrid_context VALUES (?,?,?)',(e['experience_id'],feature_body,hashlib.sha256(feature_body.encode()).hexdigest()))
            self.learner.feature_records[e['experience_id']]=self.window_features
            self.windows.append(e);self.previous=e;self.dwell+=1
            self.log('LEARNING_UPDATE',experience_id=e['experience_id'],added=added,reward=reward_value(received/10,self.learner.p.target,f['config'],60,self.profile),
                     estimated_missing=10-received,denominator='Firmware counter anchored; end-to-end inference')
            self.anchor['start']=last;self.seen={k:v for k,v in self.seen.items() if k>last};self.hashes=[source,h]
            if last==f['count']:self.window_features=self.features() # next window only; never attach its own outcomes as pre-action features
    def features(self):
        current=self.latest['frame']['config'] if self.latest else 1
        return signal_features(self.signal_history,self.previous,current,self.scenario,self.profile)
    def recommend(self,allowed=(),exploration=False):
        current=self.latest['frame']['config'] if self.latest else 1
        return self.learner.choose(context(self.previous,self.scenario),self.last_utc,current,tuple(allowed),current if current in allowed else None,
                                   self.dwell,switch_airtime_ms=6*cost(control_id(self.profile),payload_bytes=60,profile=self.profile)['packet_airtime_ms'],exploration=exploration)
    def begin_switch(self,target,txn,now):
        if self.switch and self.switch['state']=='VERIFYING':raise ValueError('Switch in progress')
        if not self.latest or target not in self.actions or not 0<txn<=0xffffffff:raise ValueError('Fresh source identity and valid transaction required')
        self.censor('REQUESTED_SWITCH');self.switches+=1
        self.switch=dict(state='VERIFYING',target=target,txn=txn,synced=False,packets=[],post_verification_packets=0,requested_utc=now,deadline=now+verification_seconds(self.profile,self.latest['frame']['config'],target),
                         tx_boot=self.latest['frame']['boot'],source_epoch=self.latest['frame']['epoch'])
        self.log('SWITCH_REQUEST',target=target,txn=txn)
    def snapshot(self,allowed=()):
        received=sum(e['received'] for e in self.windows);attempts=10*len(self.windows)
        # Progress is observational only. Never train on an open or censored tail.
        progress=None
        if self.anchor:
            elapsed=self.anchor['last_count']-self.anchor['start']
            progress=dict(counter_steps=elapsed,window_attempts=10,
                received_in_open_window=len(self.seen),counter_steps_to_close=10-elapsed,
                closing_counter=self.anchor['start']+10)
        return dict(profile=self.profile,verified_applied_config=self.verified_config,synthetic=self.sample,session_id=self.session_id,folder=str(self.folder),latest=self.latest,status=self.status,
            received_records=self.received,duplicates=self.duplicates,inferred_attempts=attempts,inferred_missing=attempts-received,matched_in_closed_windows=received,
            pdr=received/attempts if attempts else None,wilson=list(wilson(received,attempts)),windows=len(self.windows),dwell=self.dwell,
            updates=len(self.learner.records)-self.initial_updates,persistent_updates=len(self.learner.records),switch=self.switch,
            learning_progress=progress,
            recommendation=self.recommend(allowed),catalog=catalog(self.profile),events=self.events[-20:],censored=self.censored[-10:],
            accounting='Closed counter-anchored delivery estimate; serial gaps/reboots/transitions/tails censored. Not independently measured TX completions.',
            comparison=[dict(config=i,windows=len(r),attempts=10*len(r),received=sum(e['received'] for e in r),label='Descriptive, contexts/scenarios may differ; no causal improvement claim')
                for i in self.actions if (r:=[e for e in self.learner.records if e['applied_config']==i])])
    def close(self):
        if self.closed:return
        self.censor('SESSION_END_UNOBSERVED_TRAILING_TAIL');self.closed=True
        (self.folder/'result.json').write_text(encoded(self.snapshot())+'\n')
        self.store.checkpoint(self.folder/'checkpoints');self.raw.close();self.chunks.close();self.csv_file.close();self.store.close()
