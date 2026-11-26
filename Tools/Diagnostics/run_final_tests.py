"""Run new regressions with device APIs blocked; optionally all unchanged old tests."""
from pathlib import Path
from contextlib import ExitStack
from unittest.mock import patch
import argparse,hashlib,io,json,subprocess,sys,tempfile,time,unittest
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--all',action='store_true');parser.add_argument('--temp-root');args=parser.parse_args()
    if args.temp_root:Path(args.temp_root).mkdir(parents=True,exist_ok=True);tempfile.tempdir=str(Path(args.temp_root).resolve())
    previous=0
    if args.all:
        previous=subprocess.call([sys.executable,'-B',str(ROOT/'Tools/Diagnostics/run_phase8c_tests.py'),'--temp-root',tempfile.gettempdir()],cwd=ROOT)
    blocked=[]
    def reject(*args,**kwargs):blocked.append('DEVICE_API');raise AssertionError('Actual hardware forbidden during software tests')
    stream=io.StringIO()
    with ExitStack() as stack:
        for name in ('serial.Serial.open','serial.Serial.write','serial.tools.list_ports.comports','serial.tools.list_ports.grep'):
            stack.enter_context(patch(name,reject))
        suite=unittest.defaultTestLoader.discover(str(ROOT/'FinalTests'),top_level_dir=str(ROOT))
        result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    host={}
    with tempfile.TemporaryDirectory() as temp:
        exe=Path(temp)/'final_protocol_host.exe'
        command=['C:/MinGW/bin/g++.exe','-std=c++11','-O2','-Wall','-Wextra','-I'+str(ROOT/'Firmware/Final_Demo_1_0_1/Shared/src'),str(ROOT/'FinalTests/protocol_host.cpp'),'-o',str(exe)]
        compile_result=subprocess.run(command,capture_output=True,text=True,timeout=60)
        host['compile_exit']=compile_result.returncode;host['compiler_output']=compile_result.stdout+compile_result.stderr
        if compile_result.returncode==0:
            executed=subprocess.run([str(exe)],capture_output=True,text=True,timeout=15)
            from Application.Final.protocol import Frame,Kind
            from Application.Final.offline import TEST_KEY
            expected=Frame(Kind.DATA,7,1,10,20,3,9,config=1,firmware=101).encode(TEST_KEY)[:92].hex()
            host.update(exit=executed.returncode,output=executed.stdout,wire_matches=executed.stdout.splitlines()[0]==expected if executed.stdout else False)
    report=dict(tests_run=result.testsRun,passed=result.testsRun-len(result.failures)-len(result.errors)-len(result.skipped),
        failures=[dict(test=t.id(),traceback=s) for t,s in result.failures],errors=[dict(test=t.id(),traceback=s) for t,s in result.errors],
        hardware_access=False,blocked_hardware_attempts=blocked,host=host,prior_suite_requested=args.all,prior_exit=previous,
        success=result.wasSuccessful() and not blocked and previous==0 and host.get('exit')==0 and host.get('wire_matches',False),
        sources={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for folder in ('Application/Final','Firmware/Final_Demo_1_0_1','FinalTests','Tools/Hardware') for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in str(p) and 'vendor' not in p.parts and p.suffix in ('.py','.h','.ino','.cpp','.js','.css')})
    folder=ROOT/'Results/Final';folder.mkdir(parents=True,exist_ok=True);stem=folder/f'tests-{time.time_ns()}'
    stem.with_suffix('.json').write_text(json.dumps(report,indent=2));stem.with_suffix('.txt').write_text(stream.getvalue())
    print(stream.getvalue() if not report['success'] else f"Final regressions: {report['passed']}/{result.testsRun}; shared firmware host checks: {host.get('exit')}; wire parity: {host.get('wire_matches')}")
    print('REPORT:',stem.with_suffix('.json'));return 0 if report['success'] else 1

if __name__=='__main__':raise SystemExit(main())
