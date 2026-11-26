"""Deterministic synthetic serial input. No real receiver evidence in this file."""
from .receiver_transport import ReadResult

BOOT_A='a'*32
BOOT_B='b'*32
DEVICE='0123456789ab'


def rx(uptime=1000000, *, boot=BOOT_A, config=1, rssi=-80, snr='7.25', payload='5050'):
    return f'RX,{boot},{config},{uptime},{len(payload)//2},{rssi},{snr},HEX={payload}'.encode()


def boot(identity=BOOT_A):
    return f'BOOT,phase3-probe-0.1.1,{DEVICE},{identity},RAM_ONLY,IDLE,NOT_A_DURABLE_LEDGER'.encode()


def state(identity=BOOT_A):
    return f'STATE,{DEVICE},{identity},1,1,7,125,5,10,ROLE=1'.encode()


def demonstration():
    return (
        ReadResult('DATA',0, b'REG,01,81\n'),  # No known boot/config yet.
        ReadResult('DATA',1,boot()+b'\n'+state()+b'\n'),
        ReadResult('DATA',2,rx()+b'\n'),
        ReadResult('DATA',3,rx()+b'\n'),  # Exact duplicate serial notification.
        ReadResult('DATA',4,rx(3000000,rssi=-91,snr='-2.50')[:40]),
        ReadResult('DATA',5,rx(3000000,rssi=-91,snr='-2.50')[40:]+b'\r\n'),
        ReadResult('TIMEOUT',20,detail='Mock serial silence; no RF-loss inference'),
        ReadResult('DATA',65,rx(64000000,rssi=-115,snr='-12.25')+b'\n'),
        ReadResult('DATA',66,b'RX,incomplete\n'),
        ReadResult('DATA',67,b'\xff\xfe\n'),
        ReadResult('DATA',68,b'DATA,17,legacy-format-not-enabled\n'),
        ReadResult('DATA',69,rx(68000000).replace(b',1,68000000',b',,68000000')+b'\n'),
        ReadResult('DATA',70,b'BOOT,phase3-probe-0.1.1,missing\n'),
        ReadResult('DATA',71,b'RX,unfinished'),
        ReadResult('DISCONNECTED',72,detail='Simulated USB disconnect'),
        ReadResult('RECONNECTED',75,detail='Simulation only; never reopen a real port'),
        ReadResult('DATA',76,boot(BOOT_B)+b'\n'+state(BOOT_B)+b'\n'),
        ReadResult('DATA',77,rx(1000000,boot=BOOT_B,rssi=-75,snr='9.00')+b'\n'),
        ReadResult('DATA',78,b'ERROR,RADIO_INIT_FAILED\n'),
        ReadResult('DATA',79,b'STOPPED,USER\n'),
        ReadResult('TIMEOUT',95,detail='No new usable receiver telemetry'),
        ReadResult('END',96,detail='End of deterministic mock fixture'),
    )
