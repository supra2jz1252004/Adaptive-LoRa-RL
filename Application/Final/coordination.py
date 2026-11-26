"""Reference transaction logic mirrored in firmware; deadlines never extend on duplicates."""
from dataclasses import dataclass,field
from . import RENDEZVOUS,CANDIDATES
from .protocol import Frame,Kind

@dataclass
class Node:
    role:str
    node:int
    boot:int
    session:int
    peer:int
    peer_boot:int
    config:int=RENDEZVOUS
    state:str='RENDEZVOUS'
    transaction:int=0
    last_transaction:int=0
    target:int=RENDEZVOUS
    deadline:float=0.
    switch_at:float=0.
    lease_until:float=0.
    armed_until:float=0.
    commit_sent:bool=False
    log:list=field(default_factory=list)
    def event(self,state):self.state=state;self.log.append(state)
    def message(self,kind,**kw):return Frame(kind,self.session,self.node,self.boot,self.peer_boot,self.transaction,config=self.target,**kw)
    def arm(self,now,seconds):
        if not 0<seconds<=1800:raise ValueError('Bounded RF authorization required')
        self.armed_until=now+seconds
    def propose(self,config,transaction,now,lease=120.):
        if self.role!='RX' or now>=self.armed_until or self.state!='RENDEZVOUS' or transaction<=self.last_transaction or config not in CANDIDATES or not 30<=lease<=180:raise ValueError('Proposal rejected')
        if now+lease+10>self.armed_until:raise ValueError('RF authority shorter than trial and transition')
        self.transaction=transaction;self.last_transaction=transaction;self.target=config;self.deadline=now+12;self.lease=lease
        self.event('CONTROL PROPOSED');return self.message(Kind.PROPOSE,lease_ms=int(lease*1000))
    def receive(self,frame,now):
        frame.validate()
        if now>=self.armed_until or frame.session!=self.session or frame.node!=self.peer or frame.boot!=self.peer_boot or frame.peer_boot!=self.boot:return []
        if frame.kind==Kind.PROPOSE and self.role=='TX':
            if frame.transaction==self.transaction and self.state=='ACKNOWLEDGED':return [self.message(Kind.ACK,lease_ms=int(self.lease*1000))]
            if self.state!='RENDEZVOUS' or frame.transaction<=self.last_transaction or not 30000<=frame.lease_ms<=180000 or now+frame.lease_ms/1000+10>self.armed_until:return []
            self.transaction=frame.transaction;self.last_transaction=frame.transaction;self.target=frame.config;self.lease=frame.lease_ms/1000;self.deadline=now+12
            self.event('ACKNOWLEDGED');return [self.message(Kind.ACK,lease_ms=frame.lease_ms)]
        if frame.transaction!=self.transaction or frame.config!=self.target:return []
        if frame.kind==Kind.ACK and self.role=='RX' and self.state=='CONTROL PROPOSED':
            self.event('ACKNOWLEDGED');self.deadline=now+12
            return [self.message(Kind.COMMIT,lease_ms=int(self.lease*1000))]
        if frame.kind==Kind.COMMIT and self.role=='TX' and self.state=='ACKNOWLEDGED':
            self.commit_sent=False;self.deadline=now+20;self.event('SWITCHING')
            return [self.message(Kind.COMMIT,lease_ms=int(self.lease*1000),flags=1)]
        if frame.kind==Kind.COMMIT and self.role=='RX' and self.state=='ACKNOWLEDGED' and frame.flags==1:
            self.switch_at=now+6;self.lease_until=self.switch_at+self.lease;self.event('SWITCHING');return []
        if frame.kind==Kind.APPLIED and self.role=='RX' and self.state=='APPLIED':return [self.message(Kind.LINK_VERIFY)]
        if frame.kind==Kind.LINK_VERIFY and self.role=='TX' and self.state in ('APPLIED','LINK VERIFIED'):
            self.event('LINK VERIFIED');return [self.message(Kind.LINK_OK)]
        if frame.kind==Kind.LINK_OK and self.role=='RX' and self.state=='APPLIED':self.event('LINK VERIFIED')
        return []
    def tick(self,now,registers_ok=True):
        if now>=self.armed_until:
            self.config=RENDEZVOUS;self.event('DISARMED');return []
        if self.state=='SWITCHING' and self.role=='TX' and not self.commit_sent and now>=self.deadline:self.recover()
        if self.state in ('SWITCHING','APPLIED','LINK VERIFIED') and (self.role!='TX' or self.commit_sent) and now>=self.lease_until:
            self.recover();return []
        if self.state=='SWITCHING' and (self.role!='TX' or self.commit_sent) and now>=self.switch_at:
            if not registers_ok:self.recover();return []
            self.config=self.target;self.event('APPLIED');self.deadline=now+15
            return [self.message(Kind.APPLIED)] if self.role=='TX' else []
        if self.state in ('CONTROL PROPOSED','ACKNOWLEDGED','APPLIED') and now>=self.deadline:self.recover()
        if self.state=='LINK VERIFIED' and now>=self.lease_until:self.recover()
        return []
    def recover(self):
        self.commit_sent=False;self.event('RECOVERING');self.config=RENDEZVOUS;self.target=RENDEZVOUS;self.event('RENDEZVOUS')
    def committed_on_air(self,now):
        if self.role=='TX' and self.state=='SWITCHING':
            self.commit_sent=True;self.switch_at=now+6;self.lease_until=self.switch_at+self.lease
    def reboot(self,new_boot):
        if new_boot==self.boot:raise ValueError('Boot identity must change')
        self.boot=new_boot;self.armed_until=0.;self.config=RENDEZVOUS;self.event('DISARMED')
