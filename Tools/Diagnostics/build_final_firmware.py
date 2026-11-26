"""Offline-only reproduction of the packaged source; never discovers or uploads devices."""
from pathlib import Path
import argparse,hashlib,json,subprocess
ROOT=Path(__file__).resolve().parents[2]
CLI=Path('C:/Program Files/Arduino IDE/resources/app/lib/backend/resources/arduino-cli.exe')
CONFIG=Path.home()/'.arduinoIDE/arduino-cli.yaml'

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True);args=p.parse_args()
    source=ROOT/'Firmware/Final_Demo_1_0_1';manifest=json.loads((source/'manifest.json').read_text())
    for name,sha in manifest['source_sha256'].items():
        if hashlib.sha256((source/name).read_bytes()).hexdigest()!=sha:raise ValueError('Packaged source changed; prepare a separate version and new qualification')
    folder=Path(args.output).resolve();folder.mkdir(parents=True,exist_ok=False)
    results=[]
    for role in ('TX','RX'):
        command=[str(CLI),'compile','--config-file',str(CONFIG),'--fqbn','esp32:esp32:esp32',
            '--library',str(ROOT/'Firmware/Phase3_Validation/LoRa_0.8.0_ldro1'),'--library',str(source/'Shared'),
            '--build-path',str(folder/role),'--warnings','all',str(source/role)]
        with (folder/(role+'.log')).open('x') as log:
            result=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,timeout=600)
        results.append(dict(role=role,command=command,returncode=result.returncode))
        (folder/'commands.json').write_text(json.dumps(results,indent=2))
        if result.returncode:raise SystemExit(result.returncode)
    print('Both offline builds complete. No hardware operation or qualification performed.')
if __name__=='__main__':main()
