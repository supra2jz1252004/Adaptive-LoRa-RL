"""Offline Arduino builds only. No port discovery, reset, upload or flash APIs."""
import hashlib,json,struct,subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'Firmware/WirelessConfig_Portable_DEMO8'
OUT=ROOT/'Results/DEMO8_20261021/Builds'
CLI=Path('C:/Program Files/Arduino IDE/resources/app/lib/backend/resources/arduino-cli.exe')
FQBN='esp32:esp32:esp32:FlashSize=4M,PartitionScheme=default'

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    headers=[SOURCE/r/(n+'_Portable')/'PortableProtocol.h' for r,n in [('TX','Transmitter'),('RX','Receiver')]]
    if sha(headers[0])!=sha(headers[1]):raise ValueError('Protocol headers differ')
    manifest=dict(profile='PORTABLE_V2_DEMO8',fqbn=FQBN,hardware_operations=0,
        installed=False,rf_qualification=False,source_sha256={},builds=[])
    for p in SOURCE.rglob('*'):
        if p.suffix in ('.ino','.h'):manifest['source_sha256'][str(p.relative_to(SOURCE))]=sha(p)
    for role,name in [('RX','Receiver'),('TX','Transmitter')]:
        folder=OUT/role;folder.mkdir(exist_ok=True)
        cmd=[str(CLI),'compile','--config-file',str(Path.home()/'.arduinoIDE/arduino-cli.yaml'),
            '--fqbn',FQBN,'--warnings','all','--build-path',str(folder),str(SOURCE/role/(name+'_Portable'))]
        with (OUT/(role+'.log')).open('w') as log:
            result=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,timeout=600)
        if result.returncode:raise RuntimeError(role+' compile failed; see '+str(OUT/(role+'.log')))
        parts=[]
        raw=(folder/(name+'_Portable.ino.partitions.bin')).read_bytes()
        for n in range(0,len(raw),32):
            magic,kind,sub,offset,size,label,flags=struct.unpack('<HBBII16sI',raw[n:n+32])
            if magic!=0x50aa:break
            parts.append(dict(label=label.split(b'\0')[0].decode(),type=kind,subtype=sub,offset=offset,size=size))
        app=folder/(name+'_Portable.ino.bin');app0=next(p for p in parts if p['label']=='app0')
        if app.stat().st_size>app0['size']:raise ValueError('App exceeds app0')
        manifest['builds'].append(dict(role=role,command=cmd,partitions=parts,application=str(app),
            bytes=app.stat().st_size,sha256=sha(app),partitions_sha256=sha(folder/(name+'_Portable.ino.partitions.bin'))))
        print(role+' DEMO8 compile PASS: '+str(app.stat().st_size)+' bytes; no upload',flush=True)
    (OUT/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')

if __name__=='__main__':main()
