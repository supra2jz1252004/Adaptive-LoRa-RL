"""Compile and exercise actual candidate sketches against mocks; never accesses hardware."""
from pathlib import Path
import json,subprocess
ROOT=Path(__file__).resolve().parents[2]
CANDIDATE=ROOT/'Firmware/WirelessConfig_RF_Candidate_1'
HERE=Path(__file__).parent/'CandidateNative'
OUT=CANDIDATE/'Builds/NativeTests';OUT.mkdir(parents=True,exist_ok=True)
compiler=Path('C:/MinGW/bin/g++.exe')
results=[]
for role,name,cases in [
 ('TX','Transmitter',['boot','codec','budget','commands','lease','timeout','no_commit','no_confirm','success','return']),
 ('RX','Receiver',['boot','codec','budget','commands','lease','queue_timeout','no_ready','lost_done','target_timeout','no_accept','success','return'])]:
    executable=OUT/(role+'.exe')
    cmd=[str(compiler),'-std=c++11',*(['-DTEST_TX'] if role=='TX' else []),'-I',str(HERE),
         '-I',str(CANDIDATE/role/(name+'_RF_Candidate')),str(HERE/'protocol.cpp'),'-o',str(executable)]
    build=subprocess.run(cmd,capture_output=True,text=True,timeout=90)
    (OUT/(role+'-compile.log')).write_text(build.stdout+build.stderr)
    if build.returncode:raise RuntimeError(build.stderr)
    for case in cases:
        run=subprocess.run([str(executable),case],capture_output=True,text=True,timeout=15)
        (OUT/(role+'-'+case+'.log')).write_text(run.stdout+run.stderr)
        results.append(dict(role=role,case=case,returncode=run.returncode))
        (OUT/'results.json').write_text(json.dumps(results,indent=2)+'\n')
        if run.returncode:raise RuntimeError(f'{role}/{case}: {run.stderr}')
print(f'{len(results)} actual-sketch native tests passed; serial/SPI/LoRa are mocks, no physical evidence.')
