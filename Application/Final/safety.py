"""Operator authority, hardware qualification and process-local arming are separate."""
from dataclasses import dataclass
from pathlib import Path
import hashlib,json,re,time,math
from . import CANDIDATES,RENDEZVOUS,SYNTHETIC,PHYSICAL
from .store import digest

MODES=('OBSERVE ONLY','SUPERVISED ADAPTATION','ARMED AUTOMATIC ADAPTATION')

@dataclass(frozen=True)
class Qualification:
    domain:str
    configurations:tuple=()
    fallback:int=RENDEZVOUS
    tx_node:int=0
    rx_node:int=0
    tx_firmware:int=0
    rx_firmware:int=0
    evidence_sha256:str=''
    expires_utc:float=0.
    max_duty_fraction:float=.01
    frequency_hz:int=433920000
    min_packet_interval_ms:int=60000

    @classmethod
    def load(cls,path,root,now=None):
        now=time.time() if now is None else now;doc=json.loads(Path(path).read_text())
        required={'schema','operator_reviewed','physical_qualification','configurations','fallback','tx_node','rx_node','tx_firmware','rx_firmware','expires_utc','max_duty_fraction','frequency_hz','min_packet_interval_ms','evidence'}
        if set(doc)!=required or doc['schema']!='final-qualification-1' or doc['operator_reviewed'] is not True or doc['physical_qualification'] is not True:raise ValueError('Physical qualification receipt required')
        if not math.isfinite(doc['expires_utc']) or doc['expires_utc']<=now or not 0<doc['max_duty_fraction']<=.1 or doc['min_packet_interval_ms']<2000:raise ValueError('Expired/invalid RF bounds')
        if doc['frequency_hz']!=433920000:raise ValueError('Build frequency differs; rebuild and qualify separately')
        if not doc['configurations'] or not set(doc['configurations'])<=set(CANDIDATES) or doc['fallback'] not in doc['configurations']:raise ValueError('Qualified action set/fallback required')
        gates={'registers','switch_recovery','accounting_coverage','regulatory','power_antennas','firmware_identity'}
        if set(doc['evidence'])!=gates:raise ValueError('Missing physical qualification evidence')
        root=Path(root).resolve()
        for entry in doc['evidence'].values():
            p=(root/entry['path']).resolve()
            if not p.is_relative_to(root) or hashlib.sha256(p.read_bytes()).hexdigest()!=entry['sha256']:raise ValueError('Qualification evidence hash/path mismatch')
        return cls(PHYSICAL,tuple(doc['configurations']),doc['fallback'],int(doc['tx_node']),int(doc['rx_node']),
            int(doc['tx_firmware']),int(doc['rx_firmware']),digest(doc),doc['expires_utc'],doc['max_duty_fraction'],doc['frequency_hz'],doc['min_packet_interval_ms'])

class Safety:
    def __init__(self,qualification,clock=time.monotonic,wall=time.time):
        self.q=qualification;self.clock=clock;self.wall=wall;self.mode=MODES[0];self.authority=None;self.armed_until=0.;self.used_transactions=set();self.stop_reason='STARTED_DISARMED'
    def authorize(self,receipt,consumed_folder):
        required={'approval_id','board','port','allowed_actions','session_id','expires_utc','max_seconds','max_switches','configurations','antenna_power_regulatory_confirmed','qualification_sha256','remote_tx'}
        if set(receipt)!=required or receipt['board']!='RX' or not re.fullmatch(r'COM[1-9][0-9]{0,2}',receipt['port']):raise PermissionError('Specific RX approval required')
        if not re.fullmatch(r'[A-Za-z0-9_-]{8,80}',receipt['approval_id']):raise PermissionError('Invalid approval identity')
        if not math.isfinite(receipt['expires_utc']) or receipt['expires_utc']<=self.wall() or not 0<receipt['max_seconds']<=1800 or type(receipt['max_switches']) is not int or not 0<=receipt['max_switches']<=20:raise PermissionError('Approval expired/unbounded')
        if not isinstance(receipt['session_id'],int) or receipt['session_id']<=0:raise PermissionError('Explicit session required')
        if set(receipt['allowed_actions'])-{'open','read','write','rf','switch','auto','explore','recover'}:raise PermissionError('Unknown hardware authority')
        if self.q.domain!=PHYSICAL or self.q.expires_utc<=self.wall() or receipt['qualification_sha256']!=self.q.evidence_sha256:raise PermissionError('Unqualified or stale physical build')
        if set(receipt['allowed_actions']) & {'write','rf','switch','auto','explore','recover'}:
            if receipt['remote_tx']!={'node':self.q.tx_node,'firmware':self.q.tx_firmware,'rf_authorized':True}:raise PermissionError('Explicit remote transmitter RF authority required')
        if receipt['antenna_power_regulatory_confirmed'] is not True or not set(receipt['configurations'])<=set(self.q.configurations):raise PermissionError('RF/configuration checks missing')
        folder=Path(consumed_folder);folder.mkdir(parents=True,exist_ok=True)
        with (folder/(receipt['approval_id']+'.json')).open('x',encoding='utf-8') as f:json.dump(receipt,f)
        self.authority=dict(receipt);self.authorized_until=min(self.clock()+receipt['max_seconds'],self.clock()+receipt['expires_utc']-self.wall())
        self.stop_reason='AUTHORIZED_BUT_DISARMED'
    def permits(self,action):
        if not self.authority or self.clock()>=self.authorized_until or self.wall()>=self.authority['expires_utc'] or self.wall()>=self.q.expires_utc:raise PermissionError('No current hardware authority')
        if action not in self.authority['allowed_actions']:raise PermissionError('Action outside approval: '+action)
    def arm(self,mode,seconds):
        if mode not in MODES[1:] or not 0<seconds<=1800:raise PermissionError('Bounded adaptation mode required')
        for action in ('write','rf','switch'):self.permits(action)
        if mode==MODES[2]:self.permits('auto')
        self.mode=mode;self.armed_until=min(self.clock()+seconds,self.authorized_until);self.stop_reason=None
    def proposal(self,config,transaction,lease_ms,supervised=False,exploration=False):
        for action in ('write','rf','switch'):self.permits(action)
        if self.mode==MODES[0] or self.clock()>=self.armed_until:raise PermissionError('Adaptation disarmed/expired')
        if self.mode==MODES[1] and not supervised:raise PermissionError('This switch needs explicit operator approval')
        if exploration:self.permits('explore')
        if config not in self.q.configurations or config not in self.authority['configurations']:raise PermissionError('Unqualified config')
        if not 135000<=lease_ms<=180000 or self.clock()+lease_ms/1000+40>=min(self.armed_until,self.authorized_until):raise PermissionError('Trial plus transition exceeds authority/arming bounds')
        if transaction in self.used_transactions or len(self.used_transactions)>=self.authority['max_switches']:raise PermissionError('Stale transaction/switch budget exhausted')
        self.used_transactions.add(transaction)
    def disarm(self,reason='OPERATOR_STOP'):
        self.mode=MODES[0];self.armed_until=0.;self.stop_reason=reason
    def view(self):
        if self.mode!=MODES[0] and self.clock()>=self.armed_until:self.disarm('ARM_LEASE_EXPIRED')
        return dict(mode=self.mode,armed_seconds=max(0,self.armed_until-self.clock()),stop_reason=self.stop_reason,
            qualified_configs=list(self.q.configurations),physical_qualification=self.q.domain==PHYSICAL and bool(self.q.configurations) and self.wall()<self.q.expires_utc,
            hardware_authorized=self.authority is not None and self.clock()<getattr(self,'authorized_until',0) and self.wall()<self.q.expires_utc and self.wall()<self.authority['expires_utc'])
