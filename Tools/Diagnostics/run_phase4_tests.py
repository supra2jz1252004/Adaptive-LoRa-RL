"""Offline regression runner; real serial open and port enumeration are blocked."""
import argparse
from contextlib import ExitStack
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from Application.Environment.publication import source_hashes, environment_details


class Result(unittest.TextTestResult):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.passed=[]

    def addSuccess(self,test):
        self.passed.append(test.id())
        super().addSuccess(test)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--environment',choices=['workspace','desktop'],default='workspace')
    args=parser.parse_args()
    os.chdir(ROOT)
    blocked=[]
    def reject(*args,**kwargs):
        blocked.append('Hardware I/O attempted and blocked')
        raise AssertionError('PHASE 4 OFFLINE ONLY: no serial open or enumeration')
    with ExitStack() as guard:
        guard.enter_context(patch('serial.Serial.open',reject))
        guard.enter_context(patch('serial.tools.list_ports.comports',reject))
        guard.enter_context(patch('serial.tools.list_ports.grep',reject))
        suite=unittest.defaultTestLoader.discover(str(ROOT/'Tests'),pattern='test_*.py',top_level_dir=str(ROOT))
        stream=io.StringIO()
        result=unittest.TextTestRunner(stream=stream,verbosity=2,resultclass=Result).run(suite)
    expected=[t.id() for t,_ in result.expectedFailures]
    report=dict(schema_version='4.0',generated_utc=datetime.now(timezone.utc).isoformat(),
                tests_run=result.testsRun,passed=len(result.passed),passed_tests=result.passed,
                phase4_passed=sum(t.startswith('Tests.Phase4.') for t in result.passed),
                prior_passed=sum(not t.startswith('Tests.Phase4.') for t in result.passed),
                expected_legacy_failures=expected,
                failures=[{'test':t.id(),'traceback':s} for t,s in result.failures],
                errors=[{'test':t.id(),'traceback':s} for t,s in result.errors],
                unexpected_successes=[t.id() for t in result.unexpectedSuccesses],
                skipped=[t.id() for t,_ in result.skipped],
                blocked_hardware_attempts=blocked,hardware_io_performed=False,esp32_compilation_performed=False,
                success=result.wasSuccessful() and not blocked and len(expected)==3 and not result.skipped,
                source_sha256=source_hashes(ROOT),environment=environment_details(),
                interpreter=sys.executable,prefix=sys.prefix,base_prefix=sys.base_prefix,
                command=[sys.executable,'-B','Tools/Diagnostics/run_phase4_tests.py','--environment',args.environment],
                cwd=str(ROOT),note='Existing PHY tests compile host C++ stubs/oracle only; no Arduino or ESP32 build.')
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    stem=ROOT/'Results/Reports'/f'phase4_tests_{args.environment}_{stamp}'
    with stem.with_suffix('.json').open('x',encoding='utf-8') as f:
        json.dump(report,f,indent=2);f.write('\n')
    with stem.with_suffix('.txt').open('x',encoding='utf-8') as f:f.write(stream.getvalue())
    print(stream.getvalue())
    print(json.dumps({k:report[k] for k in ('tests_run','passed','phase4_passed','prior_passed','success')}))
    print('REPORT:',stem.with_suffix('.json'))
    return 0 if report['success'] else 1


if __name__=='__main__':raise SystemExit(main())
