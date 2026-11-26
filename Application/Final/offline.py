"""Deterministic synthetic experiments through the real parser and measurement gate."""
from dataclasses import replace
from pathlib import Path
import json, time
from . import SYNTHETIC
from .controller import Controller
from .evidence import Telemetry, encode_line
from .protocol import Frame,Kind,MASK10
from .safety import Qualification

TEST_KEY=bytes(range(32))  # synthetic fixture only, never a firmware pairing key


def fixture_qualification():
    return Qualification(SYNTHETIC,(1,25),25,1,2,101,202,'synthetic-only',float('inf'),.08,433920000,10000)


def window_lines(config=25,received=10,session=1,transaction=1,sequence=1,uptime=1000,
                 first=1,rx_boot=1,tx_boot=1,flags=7,summary=True,duplicate=False):
    f=Frame(Kind.WINDOW_START,session,1,tx_boot,rx_boot,transaction,first,config=config,count=10,firmware=101)
    frames=[f]
    for index in range(received):
        frames.append(replace(f,kind=Kind.DATA,attempt=first+index,sequence=index+1))
        if duplicate and index==0:frames.append(frames[-1])
    if summary:frames.append(replace(f,kind=Kind.SUMMARY,started=MASK10,completed=MASK10,flags=1))
    regs=bytes([0x85,0x72,(7 if config==1 else 9)*16+4,4,0x88,4,0x6c,0x7a,0xe1])
    return [encode_line(Telemetry(sequence+i,2,rx_boot,uptime+i*1000,config,flags,-80,28,202,regs,frame,''),TEST_KEY)
            for i,frame in enumerate(frames)]


def feed_window(controller,config,received,session,transaction,**kwargs):
    previous=controller.gate.last
    lines=window_lines(config,received,session,transaction,
        sequence=previous.sequence+1 if previous else 1,uptime=previous.uptime_ms+2000 if previous else 1000,**kwargs)
    for line in lines:controller.ingest(line)


def run(controller):
    """No physical store, no transport creation, no serial module needed."""
    if controller.q.domain!=SYNTHETIC:raise PermissionError('Synthetic fixture requires isolated store')
    results=[];transaction=len(controller.learner.records)+100
    session_base=max([int(r['session_id']) for r in controller.learner.records]+[0])+1
    scenarios=[('Strong indoor link',10,10),('Moderate link',8,10),('Weak outdoor link',3,10),
        ('Interference increase',4,9),('Sudden link degradation',0,5),('Recovery after degradation',10,10),
        ('Changing conditions',6,10),('Repeated familiar scenario',10,10),('New unfamiliar scenario',7,9),
        ('Communication outage',0,0)]
    for label,cheap,robust in scenarios:
        controller.scenario=label;controller.previous=None
        from .learning import context
        controller.ctx=context(None,label)
        before=controller.recommend()
        for session in (session_base,session_base+1):
            for config,count in ((25,robust),(1,cheap)):
                for _ in range(7):
                    transaction+=1;feed_window(controller,config,count,session,transaction)
        controller.dwell=10
        decision=controller.recommend()
        results.append(dict(scenario=label,domain=SYNTHETIC,before=before,after=decision))
    controller.scenario='Invalid packet-accounting coverage';controller.ctx='Invalid packet-accounting coverage|START'
    updates=len(controller.learner.records);transaction+=1
    feed_window(controller,1,10,session_base+2,transaction,flags=1)
    results.append(dict(scenario=controller.scenario,domain=SYNTHETIC,updates_before=updates,updates_after=len(controller.learner.records),result=controller.result))
    from .coordination import Node
    rx=Node('RX',2,1,1,1,1);tx=Node('TX',1,1,1,2,1)
    rx.arm(0,300);tx.arm(0,300);proposal=rx.propose(1,1,0,180)
    tx.receive(proposal,0)  # ACK deliberately lost
    rx.tick(13);tx.tick(13)
    results.append(dict(scenario='Failed configuration switch',domain=SYNTHETIC,rx=rx.state,tx=tx.state,updates=0))
    controller.scenario='Strong indoor link';controller.ctx='Strong indoor link|P3B0';controller.dwell=10
    checkpoint=controller.store.checkpoint(controller.folder/'checkpoints')
    report=dict(label='SYNTHETIC SOFTWARE VALIDATION — NOT PHYSICAL PERFORMANCE',scenarios=results,
        updates=len(controller.learner.records),checkpoint=checkpoint,serial_opens=0)
    path=controller.folder/f'offline-results-{time.time_ns()}.json'
    with path.open('x',encoding='utf-8') as file:json.dump(report,file,indent=2)
    return report
