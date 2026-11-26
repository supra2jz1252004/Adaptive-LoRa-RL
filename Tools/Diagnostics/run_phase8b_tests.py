"""All Phase0-8A regressions plus Phase8B Stage A; no serial/firmware operation permitted."""
import argparse
from contextlib import ExitStack
from datetime import datetime,timezone
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from Application.Shadow.receiver_integrity import source_hashes
from Application.Environment.publication import environment_details

class Result(unittest.TextTestResult):
    def __init__(self,*args,**kwargs): super().__init__(*args,**kwargs);self.passed=[]
    def addSuccess(self,test): self.passed.append(test.id());super().addSuccess(test)

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--environment',choices=['workspace','desktop'],default='workspace')
    parser.add_argument('--temp-root',help='Optional writable directory for isolated test fixtures');args=parser.parse_args()
    if args.temp_root:
        temporary=Path(args.temp_root).resolve();temporary.mkdir(parents=True,exist_ok=True);tempfile.tempdir=str(temporary)
    os.chdir(ROOT);blocked=[]
    def reject(*args,**kwargs):
        blocked.append('Real serial open/enumeration attempted and blocked')
        raise AssertionError('PHASE8B OFFLINE ONLY')
    with ExitStack() as stack:
        for name in ('serial.Serial.open','serial.Serial.write','serial.tools.list_ports.comports','serial.tools.list_ports.grep'): stack.enter_context(patch(name,reject))
        suite=unittest.defaultTestLoader.discover(str(ROOT/'Tests'),pattern='test_*.py',top_level_dir=str(ROOT))
        stream=io.StringIO();result=unittest.TextTestRunner(stream=stream,verbosity=2,resultclass=Result).run(suite)
    expected=[t.id() for t,_ in result.expectedFailures]
    report=dict(schema_version='8B.0',generated_utc=datetime.now(timezone.utc).isoformat(),tests_run=result.testsRun,
        passed=len(result.passed),passed_tests=result.passed,phase8b_passed=sum(t.startswith('Tests.Phase8B.') for t in result.passed),
        prior_passed=sum(not t.startswith('Tests.Phase8B.') for t in result.passed),expected_legacy_failures=expected,
        failures=[dict(test=t.id(),traceback=s) for t,s in result.failures],errors=[dict(test=t.id(),traceback=s) for t,s in result.errors],
        unexpected_successes=[t.id() for t in result.unexpectedSuccesses],skipped=[t.id() for t,_ in result.skipped],
        blocked_hardware_attempts=blocked,success=result.wasSuccessful() and not blocked and len(expected)==3 and not result.skipped,
        source_sha256=source_hashes(ROOT),environment=environment_details(),hardware_access=False,
        simulated_q_and_bandit_unit_training=True,full_benchmark_training=False,
        command=[sys.executable,'-B',*sys.argv],cwd=str(ROOT),temporary_root=tempfile.gettempdir(),
        interpreter=sys.executable,prefix=sys.prefix,base_prefix=sys.base_prefix,
        note='Existing host C++ oracle/stub tests are not Arduino/ESP32 firmware compilation; no hardware access.')
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ');stem=ROOT/'Results/Reports'/f'phase8b_tests_{args.environment}_{stamp}'
    with stem.with_suffix('.json').open('x',encoding='utf-8') as f: json.dump(report,f,indent=2);f.write('\n')
    with stem.with_suffix('.txt').open('x',encoding='utf-8') as f: f.write(stream.getvalue())
    if not report['success']: print(stream.getvalue())
    print(json.dumps({k:report[k] for k in ('tests_run','passed','phase8b_passed','prior_passed','success')},indent=2))
    print('REPORT:',stem.with_suffix('.json'))
    return 0 if report['success'] else 1

if __name__=='__main__': raise SystemExit(main())
