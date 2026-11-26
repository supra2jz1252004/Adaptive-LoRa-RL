"""All unchanged Phase0-8B software regressions plus Phase8C; actual device APIs blocked."""
import argparse
from contextlib import ExitStack
from datetime import datetime,timezone
import hashlib,io,json,os
from pathlib import Path
import subprocess,sys,tempfile,unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from Tools.Diagnostics.run_phase8b_tests import Result
from Application.Environment.publication import environment_details


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--environment',choices=['workspace','desktop'],default='workspace')
    parser.add_argument('--temp-root');args=parser.parse_args()
    if args.temp_root:
        path=Path(args.temp_root).resolve();path.mkdir(parents=True,exist_ok=True);tempfile.tempdir=str(path)
    os.chdir(ROOT);blocked=[];processes=[];real_popen=subprocess.Popen
    def reject(*a,**kw):
        blocked.append('DEVICE_API');raise AssertionError('PHASE8C: actual hardware operations forbidden')
    def host_process(command,*a,**kw):
        argv=list(command) if isinstance(command,(list,tuple)) else []
        strings=list(map(str,argv));name=Path(strings[0]).name.lower() if strings else ''
        cli=strings[1:5]==['-B','-m','Application.main',strings[-1]] and len(strings)==5 and strings[-1] in ('live','LEARN','flash') if strings else False
        host_cpp=name in ('g++','g++.exe') and '-std=c++11' in strings and '-O2' in strings and any(x.endswith(('vendor_oracle.cpp','library_probe.cpp')) for x in strings)
        host_exe=name in ('vendor.exe','original.exe','candidate.exe') and len(strings)==1 and Path(strings[0]).resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
        if kw.get('shell') or not (cli or host_cpp or host_exe):
            blocked.append('UNAPPROVED_SUBPROCESS');raise AssertionError('Only existing host oracle/stub and negative CLI regressions permitted: '+repr(strings))
        processes.append(dict(command=strings,purpose='HOST_CPP_ORACLE_OR_STUB' if host_cpp or host_exe else 'NEGATIVE_CLI_REJECTION'))
        return real_popen(command,*a,**kw)
    with ExitStack() as stack:
        for name in ['serial.Serial.open','serial.Serial.write','serial.tools.list_ports.comports','serial.tools.list_ports.grep','os.system']:
            stack.enter_context(patch(name,reject))
        stack.enter_context(patch('subprocess.Popen',host_process))
        suite=unittest.defaultTestLoader.discover(str(ROOT/'Tests'),pattern='test_*.py',top_level_dir=str(ROOT))
        stream=io.StringIO();result=unittest.TextTestRunner(stream=stream,verbosity=2,resultclass=Result).run(suite)
    expected=[t.id() for t,_ in result.expectedFailures]
    sources={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for folder in ['Application','Tests'] for p in (ROOT/folder).rglob('*.py')}
    report=dict(version='8C.0',generated_utc=datetime.now(timezone.utc).isoformat(),tests_run=result.testsRun,
        passed=len(result.passed),passed_tests=result.passed,phase8c_passed=sum(t.startswith('Tests.Phase8C.') for t in result.passed),
        prior_passed=sum(not t.startswith('Tests.Phase8C.') for t in result.passed),expected_legacy_failures=expected,
        failures=[dict(test=t.id(),traceback=s) for t,s in result.failures],errors=[dict(test=t.id(),traceback=s) for t,s in result.errors],
        unexpected_successes=[t.id() for t in result.unexpectedSuccesses],skipped=[t.id() for t,_ in result.skipped],
        blocked_hardware_attempts=blocked,host_test_processes=processes,
        success=result.wasSuccessful() and not blocked and len(expected)==3 and not result.skipped,
        source_sha256=sources,environment=environment_details(),hardware_access=False,firmware_compilation=False,
        phase8c_learning=False,benchmark_training=False,existing_disposable_learner_unit_tests=True,
        command=[sys.executable,'-B',*sys.argv],cwd=str(ROOT),temporary_root=tempfile.gettempdir(),
        interpreter=sys.executable,note='Existing isolated learner tests exercise disposable model objects; no released models or training publications updated. Host C++ checks do not compile ESP32 firmware.')
    stem=ROOT/'Results/Reports'/('phase8c_tests_'+args.environment+'_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
    with stem.with_suffix('.json').open('x',encoding='utf-8') as f:json.dump(report,f,indent=2);f.write('\n')
    with stem.with_suffix('.txt').open('x',encoding='utf-8') as f:f.write(stream.getvalue())
    if not report['success']:print(stream.getvalue())
    print(json.dumps({k:report[k] for k in ['tests_run','passed','phase8c_passed','prior_passed','success']},indent=2))
    print('REPORT:',stem.with_suffix('.json'))
    return 0 if report['success'] else 1


if __name__=='__main__':raise SystemExit(main())
