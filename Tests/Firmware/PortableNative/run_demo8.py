"""Exercise both actual DEMO8 radio headers with existing native SPI/LoRa stubs."""
import json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from Application.Final.portable import registers_ok,catalog
from Application.Final.profiles import DEMO8
from Application.Final.timing import interval_seconds,recovery_seconds

NATIVE=Path(__file__).parent
OUT=ROOT/'Results/DEMO8_20261021/Native';OUT.mkdir(parents=True,exist_ok=True)
source=(NATIVE/'radio.cpp').read_text()
source=source.replace('LoRa.power==10','LoRa.power==c.power')
source=source.replace('<=3000000','<=BUDGET_CAP_US')
source=source.replace('s.tick(90006)','s.tick(recoveryMs(target)+6)').replace('s.tick(90007)','s.tick(recoveryMs(target)+7)')
source=source.replace('lost.tick(90001)','lost.tick(recoveryMs(target)+1)')
source=source.replace('assert(count==16&&pairs==240)','assert(count==8&&pairs==56)')
source=source.replace('16 mappings/register/ToA/send cases, 240','8 mappings/register/ToA/send cases, 56')
source=source.replace('for(unsigned id=1;', '''assert(PAIR==0x56495438 && CONTROL_CONFIG==6);
 Frame crc;crc.boot=1;seal(crc);assert(valid(crc));crc.pair=0x56495434;seal(crc);assert(!valid(crc));
 crc.pair=PAIR;crc.config=9;seal(crc);assert(!valid(crc));crc.config=1;seal(crc);crc.crc^=1;assert(!valid(crc));
 for(unsigned id=1;''',1)
(OUT/'radio_demo8.cpp').write_text(source)
results=[]
for role,name in [('TX','Transmitter'),('RX','Receiver')]:
    exe=OUT/(role+'.exe')
    cmd=['C:/MinGW/bin/g++.exe','-std=c++17',*(['-DTEST_TX'] if role=='TX' else []),
        '-I',str(NATIVE),'-I',str(ROOT/f'Firmware/WirelessConfig_Portable_DEMO8/{role}/{name}_Portable'),str(OUT/'radio_demo8.cpp'),'-o',str(exe)]
    r=subprocess.run(cmd,capture_output=True,text=True,timeout=60)
    (OUT/(role+'-compile.log')).write_text(r.stdout+r.stderr)
    if r.returncode:raise RuntimeError(r.stderr)
    r=subprocess.run([str(exe)],capture_output=True,text=True,timeout=30)
    (OUT/(role+'-run.log')).write_text(r.stdout+r.stderr)
    if r.returncode:raise RuntimeError(r.stderr)
    rows=[]
    for line in r.stdout.splitlines():
        ident,toa,regs=line.split(',');ident=int(ident)
        assert registers_ok(ident,bytes.fromhex(regs),DEMO8)
        assert abs(int(toa)/1000-catalog(DEMO8)[ident-1]['airtime_60_bytes_ms'])<.002
        rows.append(dict(config=ident,airtime_us=int(toa),registers=regs))
    assert len(rows)==8
    results.append(dict(role=role,checks=8,directed_pairs=56,rows=rows))
    print(role,r.stderr.strip())
(OUT/'results.json').write_text(json.dumps(results,indent=2)+'\n')
