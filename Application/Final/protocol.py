"""Fixed little-endian RF frames; CRC32 plus truncated HMAC-SHA256 pairing."""
from dataclasses import dataclass,asdict
from enum import IntEnum
import hashlib,hmac,struct,zlib

class Kind(IntEnum):
    STATUS=1;PROPOSE=2;ACK=3;COMMIT=4;APPLIED=5;LINK_VERIFY=6;LINK_OK=7
    WINDOW_START=8;WINDOW_READY=9;DATA=10;SUMMARY=11;SUMMARY_ACK=12;RECOVERY=13;ERROR=14;SESSION_START=15;STOP=16

WIRE=struct.Struct('<4sBBHQQQQQQIHHIIIIIII')
WIRE_SIZE=WIRE.size+16
MASK10=(1<<10)-1

@dataclass(frozen=True)
class Frame:
    kind:int
    session:int=0
    node:int=0
    boot:int=0
    peer_boot:int=0
    transaction:int=0
    attempt:int=0
    sequence:int=0
    config:int=25
    count:int=0
    started:int=0
    completed:int=0
    received:int=0
    lease_ms:int=0
    flags:int=0
    firmware:int=0

    def validate(self):
        for name,value in asdict(self).items():
            limit=(1<<64)-1 if name in ('session','node','boot','peer_boot','transaction','attempt') else (1<<32)-1
            if (type(value) is not int and not isinstance(value,Kind)) or not 0<=value<=limit:raise ValueError('Invalid unsigned field: '+name)
        Kind(self.kind)
        if self.config not in (1,25) or self.count>10 or self.started>MASK10 or self.completed>MASK10 or self.received>MASK10:raise ValueError('Unsupported frame configuration/count/bitmap')
        if self.completed & ~self.started:raise ValueError('Completion without local start')
        if self.lease_ms>(1800000 if self.kind==Kind.SESSION_START else 180000):raise ValueError('Session/trial lease exceeds bound')
        return self

    def encode(self,key):
        self.validate()
        if not isinstance(key,bytes) or len(key)!=32:raise ValueError('32-byte pairing key required')
        raw=WIRE.pack(b'LRF1',1,int(self.kind),WIRE_SIZE,self.session,self.node,self.boot,self.peer_boot,self.transaction,
            self.attempt,self.sequence,self.config,self.count,self.started,self.completed,self.received,self.lease_ms,self.flags,self.firmware,0)
        raw=raw[:-4]+struct.pack('<I',zlib.crc32(raw[:-4]))
        return raw+hmac.new(key,raw,hashlib.sha256).digest()[:16]

    @classmethod
    def decode(cls,data,key):
        if len(data)!=WIRE_SIZE or len(key)!=32:raise ValueError('Invalid frame/key length')
        raw,tag=data[:-16],data[-16:]
        if not hmac.compare_digest(tag,hmac.new(key,raw,hashlib.sha256).digest()[:16]):raise ValueError('Pairing authentication failed')
        v=WIRE.unpack(raw)
        if v[:2]!=(b'LRF1',1) or v[3]!=WIRE_SIZE or v[-1]!=zlib.crc32(raw[:-4]):raise ValueError('Frame header/CRC mismatch')
        return cls(v[2],*v[4:-1]).validate()


def fingerprint(frame):return hashlib.sha256(repr(asdict(frame)).encode()).hexdigest()
