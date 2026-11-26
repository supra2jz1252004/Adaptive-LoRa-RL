from pathlib import Path
import subprocess,sys,json
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from Application.Final.portable import registers_ok,catalog
NATIVE=Path(__file__).parent
OUT=ROOT/'Results/Portable16_20261019/Native';OUT.mkdir(parents=True,exist_ok=True)
results=[]
for role,name in [('TX','Transmitter'),('RX','Receiver')]:
 exe=OUT/(role+'.exe')
 cmd=['C:/MinGW/bin/g++.exe','-std=c++17',*(['-DTEST_TX'] if role=='TX' else []),'-I',str(NATIVE),'-I',str(ROOT/f'Firmware/WirelessConfig_Portable_2/{role}/{name}_Portable'),str(NATIVE/'radio.cpp'),'-o',str(exe)]
 r=subprocess.run(cmd,capture_output=True,text=True,timeout=60);(OUT/(role+'-compile.log')).write_text(r.stdout+r.stderr)
 if r.returncode:raise RuntimeError(r.stderr)
 r=subprocess.run([str(exe)],capture_output=True,text=True,timeout=30);(OUT/(role+'-run.log')).write_text(r.stdout+r.stderr)
 if r.returncode:raise RuntimeError(r.stderr)
 rows=[]
 for line in r.stdout.splitlines():
  ident,toa,regs=line.split(',');ident=int(ident)
  assert registers_ok(ident,bytes.fromhex(regs)),line
  assert abs(int(toa)/1000-catalog()[ident-1]['airtime_60_bytes_ms'])<.002,line
  rows.append(dict(config=ident,airtime_us=int(toa),registers_hex=regs))
 assert len(rows)==16
 results.append(dict(role=role,actual_header_checks=16,directed_protocol_pairs=240,rows=rows));print(role,r.stderr.strip())
(OUT/'results.json').write_text(json.dumps(results,indent=2)+'\n')
