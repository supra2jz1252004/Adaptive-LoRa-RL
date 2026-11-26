"""Run all regression tests; keep Phase 0/1 reports intact."""
import argparse, io, json, os, sys, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT));os.chdir(ROOT)
from Application.Utilities.models import environment_record, utc_now

class Result(unittest.TextTestResult):
    def __init__(self,*a,**kw):super().__init__(*a,**kw);self.passed=[]
    def addSuccess(self,test):self.passed.append(str(test));super().addSuccess(test)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--environment',choices=['workspace','desktop'],default='workspace');args=parser.parse_args()
    suite=unittest.defaultTestLoader.discover(str(ROOT/'Tests'),pattern='test_*.py',top_level_dir=str(ROOT))
    stream=io.StringIO();result=unittest.TextTestRunner(stream=stream,verbosity=2,resultclass=Result).run(suite)
    report=dict(schema_version='2.0',pipeline_version='0.2.0',generated_utc=utc_now(),tests_run=result.testsRun,passed=len(result.passed),
                passed_tests=result.passed,failures=[{'test':str(t),'traceback':s} for t,s in result.failures],
                errors=[{'test':str(t),'traceback':s} for t,s in result.errors],expected_legacy_failures=[str(t) for t,_ in result.expectedFailures],
                unexpected_successes=[str(t) for t in result.unexpectedSuccesses],skipped=[str(t) for t,_ in result.skipped],
                success=result.wasSuccessful(),hardware_io_performed=False,environment=environment_record())
    # Execution-stamped reports preserve earlier verification attempts.
    stamp=report['generated_utc'].replace(':','').replace('-','').replace('.','').replace('+','_')
    stem=ROOT/'Results/Reports'/('phase2_tests_'+args.environment+'_'+stamp)
    stem.with_suffix('.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    stem.with_suffix('.txt').write_text(stream.getvalue(),encoding='utf-8')
    print(stream.getvalue());print(json.dumps({k:report[k] for k in ('tests_run','passed','success')}));print('Report:',stem.with_suffix('.json'))
    return 0 if report['success'] else 1
if __name__=='__main__':raise SystemExit(main())
