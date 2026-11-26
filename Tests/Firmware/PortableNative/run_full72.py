from pathlib import Path
import sys,subprocess,json,time
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
OUT=ROOT/'Results'/('Portable72Native_'+time.strftime('%Y%m%dT%H%M%S'));OUT.mkdir(exist_ok=False)
from Application.Final.portable import registers_ok,catalog
from Application.Final.profiles import FULL
from Application.Final.timing import interval_seconds,packet_fresh_seconds,link_timeout_seconds,recovery_seconds,verification_seconds
native=ROOT/'Tests/Firmware/PortableNative';out=OUT/'Native';out.mkdir(exist_ok=True)
source=(native/'radio.cpp').read_text()
for a,b in [
    ('LoRa.power==10','LoRa.power==c.power'),('3000000','BUDGET_CAP_US'),
    ('assert(count==16&&pairs==240)','assert(count==72&&pairs==5112)'),
    ('16 mappings/register/ToA/send cases, 240','72 mappings/register/ToA/send cases, 5112'),
    ('assert(!s.tick(90006));assert(s.tick(90007)==(target!=1))','assert(!s.tick(recoveryMs(target)+6));assert(s.tick(recoveryMs(target)+7)==(target!=1))'),
    ('lost.tick(90001)','lost.tick(recoveryMs(target)+1)'),
    ('std::cout<<std::dec<<"\\n";','std::cout<<std::dec<<","<<packetIntervalMs(id)<<","<<packetFreshMs(id)<<","<<linkTimeoutMs(id)<<","<<recoveryMs(id)<<","<<verificationMs(1,id)<<"\\n";'),
]:
    assert a in source,a;source=source.replace(a,b)
source=source.replace('Budget b;assert', '''// Regression: SF12/125/4/7 DATA + two controls exceeded the old 3-second cap.
 assert(reservationUs(64)+2*reservationUs(CONTROL_CONFIG)>3000000);
 for(unsigned id=1;id<=72;++id){
   Budget slow; uint32_t need=reservationUs(id)+2*reservationUs(CONTROL_CONFIG);
   slow.refill(uint64_t(packetIntervalMs(id))*1000);
   assert(slow.credit>=need);assert(slow.take(uint64_t(packetIntervalMs(id))*1000,reservationUs(id)));
   assert(slow.credit>=2*reservationUs(CONTROL_CONFIG));
   assert(recoveryMs(id)>3*packetIntervalMs(id));assert(linkTimeoutMs(id)>2*packetIntervalMs(id));
 }
 Frame mixed;mixed.boot=1;mixed.pair=0x56495432;seal(mixed);assert(!valid(mixed));
 Budget b;assert''')
(out/'radio72.cpp').write_text(source)
results=[]
for role,name in [('TX','Transmitter'),('RX','Receiver')]:
    exe=out/(role+'.exe')
    cmd=['C:/MinGW/bin/g++.exe','-std=c++17',*(['-DTEST_TX'] if role=='TX' else []),'-I',str(native),'-I',str(ROOT/f'Firmware/WirelessConfig_Portable_72_Candidate/{role}/{name}_Portable'),str(out/'radio72.cpp'),'-o',str(exe)]
    r=subprocess.run(cmd,capture_output=True,text=True,timeout=60);(out/(role+'-compile.log')).write_text(r.stdout+r.stderr);assert r.returncode==0,r.stderr
    r=subprocess.run([str(exe)],capture_output=True,text=True,timeout=30);(out/(role+'-run.log')).write_text(r.stdout+r.stderr);assert r.returncode==0,r.stderr
    rows=[]
    for line in r.stdout.splitlines():
        i,toa,regs,*timing=line.split(',');i=int(i)
        assert registers_ok(i,bytes.fromhex(regs))
        assert abs(int(toa)/1000-catalog(FULL)[i-1]['airtime_60_bytes_ms'])<.002
        expected=[interval_seconds(FULL,i),packet_fresh_seconds(FULL,i),link_timeout_seconds(FULL,i),recovery_seconds(FULL,i),verification_seconds(FULL,1,i)]
        assert list(map(int,timing))==[x*1000 for x in expected],(i,timing,expected)
        rows.append(dict(config=i,airtime_us=int(toa),registers=regs,timing_seconds=expected))
    assert len(rows)==72
    results.append(dict(role=role,cases=72,directed_pairs=5112,rows=rows));print(role,r.stderr.strip())
(out/'results.json').write_text(json.dumps(results,indent=2))
