"""Offline bounded transport contract checks for user-provided FULL72 host reader.

No serial ports, firmware, hardware, learner database or RF operations.
"""
import ast
import contextlib
import hashlib
from pathlib import Path
import re
import types
import time
import zlib

HERE=Path(__file__).resolve().parent
HOST=HERE/'patch'/'portable_live.py'


def run_only():
    tree=ast.parse(HOST.read_text(encoding='utf-8'))
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Live')
    fn=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='run')
    cls2=ast.ClassDef(name='ExtractedLive',bases=[],keywords=[],body=[fn],decorator_list=[])
    mod=ast.fix_missing_locations(ast.Module(body=[cls2],type_ignores=[]))
    ns={'time': time}
    exec(compile(mod,str(HOST),'exec'),ns)
    return ns['ExtractedLive']


VALID=b'P2,26,e292fe71b74a220f,STATUS,PORTABLE_V2_FULL72,RX,0,1,65d06ddc\r\n'


def verify_crc_and_identity():
    body,crc=VALID.strip().rsplit(b',',1)
    assert (zlib.crc32(body)&0xffffffff)==int(crc,16)
    assert b'PORTABLE_V2_FULL72,RX,0,1' in body
    assert (zlib.crc32(body+b'X')&0xffffffff)!=int(crc,16)
    print('PASS: genuine RX STATUS sample CRC/profile/role and corruption rejection')


class FakeSerial:
    def __init__(self,sequence,**kwargs):
        self.kwargs=kwargs
        self.sequence=[bytearray(c) for c in sequence]
        self.is_open=False
        self.opens=0
        self.closes=0
        self.calls=[]
        self.writes=[]
    def open(self):
        self.opens+=1
        self.is_open=True
    @property
    def in_waiting(self):
        return len(self.sequence[0]) if self.sequence else 0
    def read(self,n):
        self.calls.append(n)
        if not self.sequence:return b''
        block=self.sequence[0]
        out=bytes(block[:n])
        del block[:n]
        if not block:self.sequence.pop(0)
        return out
    def write(self,b):
        self.writes.append(b)
        raise AssertionError('read-only regression must not write')
    def close(self):
        self.closes+=1
        self.is_open=False


class FakeEngine:
    def __init__(self):
        self.status=None
        self.buffer=bytearray()
        self.chunks=[]
        self.closed=False
        self.events=[]
    def feed_chunk(self,data,now):
        self.chunks.append(data)
        self.buffer.extend(data)
        while b'\n' in self.buffer:
            line,_,remain=bytes(self.buffer).partition(b'\n')
            self.buffer=bytearray(remain)
            line=line.rstrip(b'\r')
            if line.startswith(b'P2,'):
                try:
                    body,crc=line.rsplit(b',',1)
                    if int(crc,16)==zlib.crc32(body)&0xffffffff and b'STATUS,PORTABLE_V2_FULL72,RX,0,1' in body:
                        self.status={'profile':'PORTABLE_V2_FULL72','role':'RX','armed':False,'config':1}
                except ValueError:pass
    def censor(self,msg):self.events.append(('censor',msg))
    def log(self,msg,**fields):self.events.append((msg,fields))
    def close(self):self.closed=True


def trial(chunks,expect_error=False):
    Live=run_only()
    ser=FakeSerial(chunks)
    app=Live()
    app.scope=types.SimpleNamespace(domain='LIVE')
    app.factory=lambda **kwargs:(ser.kwargs.update(kwargs) or ser)
    app.lock=contextlib.nullcontext()
    app.engine=FakeEngine()
    app.started=time.monotonic()
    app.args=types.SimpleNamespace(rx='COM3',seconds=1)
    app.stop_event=types.SimpleNamespace(is_set=lambda:False)
    app.serial=None
    app.phase='OPENING'
    app.error=None
    app.commission=None
    app.armed_sent=False
    app.tick=lambda: app.stop_event.__setattr__('is_set',lambda:True) if app.engine.status is not None else None
    app.run()
    assert ser.opens==ser.closes==1,(ser.opens,ser.closes)
    assert not ser.is_open and app.serial is None
    assert ser.writes==[]
    assert ser.calls and all(1<=n<=512 for n in ser.calls),set(ser.calls)
    assert ser.kwargs['baudrate']==115200 and ser.kwargs['timeout']==.2
    assert ser.calls[0] == min(512, len(chunks[0]) or 1),ser.calls[:2]
    assert all(ser.kwargs[x] is False for x in ('rtscts','dsrdtr','xonxoff'))
    assert app.engine.closed
    if expect_error:
        assert app.phase=='STOPPED_ON_ERROR' and '64 KiB' in app.error,app.error
        assert 'First bytes hex' in app.error
    else:
        assert app.phase=='CLOSED' and app.engine.status is not None,(app.phase,app.error)
    return app


def main():
    verify_crc_and_identity()
    app=trial([VALID[:12],VALID[12:42],VALID[42:]])
    print('PASS: valid P2 STATUS through miniterm-style variable reads; one COM open/close; zero writes')
    app=trial([b'e0\r\n'*128]*130,expect_error=True)
    print('PASS: invalid e0 flood halts at bounded 64KiB, reports raw bytes, closes, no retry or writes')
    app=trial([b'\r\n'*256]*130,expect_error=True)
    print('PASS: blank CRLF flood halts at bounded 64KiB without accepting false STATUS')
    print('MINITERM_READER_OFFLINE_PASS (4 tests; no hardware/real DB accessed)')


if __name__=='__main__':main()
