from pathlib import Path
import json,subprocess,sys
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from Application.Final.portable import registers_ok,catalog
from Application.Final.profiles import POWER
NATIVE=Path(__file__).parent;OUT=ROOT/'Results/Adaptive_20261020/NativePower';OUT.mkdir(parents=True,exist_ok=True)
source=(NATIVE/'radio.cpp').read_text().replace('LoRa.power==10','LoRa.power==c.power').replace('assert(count==16&&pairs==240)','assert(count==48&&pairs==2256)').replace('16 mappings/register/ToA/send cases, 240','48 mappings/register/ToA/send cases, 2256')
(OUT/'radio_power.cpp').write_text(source)
results=[]
for role,name in [('TX','Transmitter'),('RX','Receiver')]:
    exe=OUT/(role+'.exe');cmd=['C:/MinGW/bin/g++.exe','-std=c++17',*(['-DTEST_TX'] if role=='TX' else []),'-I',str(NATIVE),'-I',str(ROOT/f'Firmware/WirelessConfig_Portable_Power_Candidate/{role}/{name}_Portable'),str(OUT/'radio_power.cpp'),'-o',str(exe)]
    r=subprocess.run(cmd,capture_output=True,text=True,timeout=60);(OUT/(role+'-compile.log')).write_text(r.stdout+r.stderr);assert r.returncode==0,r.stderr
    r=subprocess.run([str(exe)],capture_output=True,text=True,timeout=30);(OUT/(role+'-run.log')).write_text(r.stdout+r.stderr);assert r.returncode==0,r.stderr
    rows=[]
    for line in r.stdout.splitlines():
        i,toa,regs=line.split(',');i=int(i);assert registers_ok(i,bytes.fromhex(regs));assert abs(int(toa)/1000-catalog(POWER)[i-1]['airtime_60_bytes_ms'])<.002
        rows.append(dict(config=i,airtime_us=int(toa),registers=regs))
    assert len(rows)==48;results.append(dict(role=role,checks=48,directed_pairs=2256,rows=rows));print(role,r.stderr.strip())
(OUT/'results.json').write_text(json.dumps(results,indent=2))
