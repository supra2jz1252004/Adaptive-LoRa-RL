"""All prior regression tests + offline PHY tests; append execution-stamped reports."""
import argparse
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT));os.chdir(ROOT)
from Application.Utilities.models import environment_record,utc_now

class Result(unittest.TextTestResult):
    def __init__(self,*a,**kw):super().__init__(*a,**kw);self.passed=[]
    def addSuccess(self,test):self.passed.append(str(test));super().addSuccess(test)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--environment',choices=['workspace','desktop'],default='workspace');args=parser.parse_args()
    suite=unittest.defaultTestLoader.discover(str(ROOT/'Tests'),pattern='test_*.py',top_level_dir=str(ROOT))
    stream=io.StringIO();result=unittest.TextTestRunner(stream=stream,verbosity=2,resultclass=Result).run(suite)
    compiler=shutil.which('g++')
    compiler_version=None if not compiler else subprocess.check_output([compiler,'--version'],text=True).splitlines()[0]
    report=dict(schema_version='3.0',phy_model_version='0.3.0',generated_utc=utc_now(),tests_run=result.testsRun,passed=len(result.passed),
                passed_tests=result.passed,failures=[{'test':str(t),'traceback':s} for t,s in result.failures],
                errors=[{'test':str(t),'traceback':s} for t,s in result.errors],expected_legacy_failures=[str(t) for t,_ in result.expectedFailures],
                unexpected_successes=[str(t) for t in result.unexpectedSuccesses],skipped=[str(t) for t,_ in result.skipped],
                success=result.wasSuccessful(),hardware_io_performed=False,esp32_compilation_performed=False,
                independent_oracle_cases=48960,host_library_configurations_per_variant=72,environment=environment_record(),
                host_compiler=dict(path=compiler,version=compiler_version),
                interpretation='Oracle/register cases are assertions inside tests, not additional unit-test counts. Host SPI is simulated.')
    stamp=report['generated_utc'].replace(':','').replace('-','').replace('.','').replace('+','_')
    stem=ROOT/'Results/Reports'/('phase3_tests_'+args.environment+'_'+stamp)
    with stem.with_suffix('.json').open('x',encoding='utf-8') as f:json.dump(report,f,indent=2);f.write('\n')
    with stem.with_suffix('.txt').open('x',encoding='utf-8') as f:f.write(stream.getvalue())
    print(stream.getvalue());print(json.dumps({k:report[k] for k in ('tests_run','passed','success')}));print('Report:',stem.with_suffix('.json'))
    return 0 if result.wasSuccessful() else 1
if __name__=='__main__':raise SystemExit(main())
