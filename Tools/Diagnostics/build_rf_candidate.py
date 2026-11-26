"""Offline build/manifest only: no port discovery, flash tool or upload invocation."""
from pathlib import Path
import hashlib,json,struct,subprocess
ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'Firmware/WirelessConfig_RF_Candidate_1'
CLI=Path('C:/Program Files/Arduino IDE/resources/app/lib/backend/resources/arduino-cli.exe')
CONFIG=Path.home()/'.arduinoIDE/arduino-cli.yaml'
FQBN='esp32:esp32:esp32:FlashSize=4M,PartitionScheme=default'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    originals=json.loads((SOURCE/'baseline_sha256.json').read_text())
    for name,h in originals.items():
        if sha(ROOT/name)!=h:raise ValueError('Original firmware hash changed: '+name)
    headers=[SOURCE/role/(name+'_RF_Candidate')/'CandidateRadio.h' for role,name in [('TX','Transmitter'),('RX','Receiver')]]
    if sha(headers[0])!=sha(headers[1]):raise ValueError('TX/RX shared profile differs')
    manifest=dict(profile='RF433920_V1',regulatory_compliance_verified=False,hardware_access=False,
        fqbn=FQBN,arduino_cli='1.5.1',esp32_core='3.3.11',LoRa='0.8.0 (installed, unchanged)',TinyGPSPlus='1.0.3',
        original_sha256=originals,source_sha256={},host_sha256={},builds=[],
        flash_compatibility='Compiled 4MiB default OTA map only; neither physical flash layout was read or verified',
        rf_budget='5% refill, empty at boot, 1500ms cap; reserves full watchdog including all control frames',
        rf_conditions='ERP <=9dBm engineering target requires verified antenna <=2.15dBi, output error <=2dB, total feed attenuation >=3dB; not measured',
        boot='DISARMED; explicit per-board ARM with 30..1800 second lease required')
    for role in ('TX','RX'):
        for p in (SOURCE/role).glob('*/*'):
            if p.suffix in ('.ino','.h'):manifest['source_sha256'][str(p.relative_to(SOURCE))]=sha(p)
    for rel in ('Application/Final/candidate_serial.py','Application/Final/legacy_live.py','Application/Final/legacy_switch.py',
                'Application/Final/static/legacy_live.html','Application/Final/legacy_adapter.py','Application/Final/learning.py',
                'Application/Final/store.py','Configuration/final_settings.json'):
        manifest['host_sha256'][rel]=sha(ROOT/rel)
    for role,name in [('TX','Transmitter'),('RX','Receiver')]:
        build=SOURCE/'Builds'/role;build.mkdir(parents=True,exist_ok=True)
        cmd=[str(CLI),'compile','--config-file',str(CONFIG),'--fqbn',FQBN,'--warnings','all',
             '--build-path',str(build),str(SOURCE/role/(name+'_RF_Candidate'))]
        with (SOURCE/'Builds'/(role+'.log')).open('w') as log:
            run=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,timeout=600)
        if run.returncode:raise RuntimeError(role+' compile failed; see build log')
        partition=build/(name+'_RF_Candidate.ino.partitions.bin')
        parts=[]
        raw=partition.read_bytes()
        for n in range(0,len(raw),32):
            magic,kind,sub,offset,size,label,flags=struct.unpack('<HBBII16sI',raw[n:n+32])
            if magic!=0x50aa:break
            parts.append(dict(label=label.split(b'\0')[0].decode(),type=kind,subtype=sub,offset=hex(offset),size=size))
        app=build/(name+'_RF_Candidate.ino.bin');app0=next(p for p in parts if p['label']=='app0')
        if app.stat().st_size>app0['size']:raise ValueError(role+' app exceeds built app0')
        binaries={p.name:dict(bytes=p.stat().st_size,sha256=sha(p)) for p in build.glob('*.bin')}
        manifest['builds'].append(dict(role=role,command=cmd,returncode=0,binaries=binaries,partitions=parts))
        print(role+' offline compile passed; app '+str(app.stat().st_size)+' bytes; no upload',flush=True)
    library=Path.home()/'OneDrive/Documents/Arduino/libraries/LoRa'
    manifest['installed_lora_sha256']={str(p.relative_to(library)):sha(p) for p in [library/'src/LoRa.cpp',library/'src/LoRa.h',library/'library.properties']}
    (SOURCE/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
if __name__=='__main__':main()
