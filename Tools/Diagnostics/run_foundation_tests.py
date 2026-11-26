"""Run offline tests and record actual unittest results, including legacy xfails."""
import io
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
os.chdir(ROOT)

from Application.Utilities.models import environment_record, utc_now
from Application.Utilities.settings import load_settings

class RecordedResult(unittest.TextTestResult):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.passed_tests=[]

    def addSuccess(self,test):
        self.passed_tests.append(str(test))
        super().addSuccess(test)


stream=io.StringIO()
suite=unittest.defaultTestLoader.discover(str(ROOT/'Tests'),pattern='test_*.py',top_level_dir=str(ROOT))
result=unittest.TextTestRunner(stream=stream,verbosity=2,resultclass=RecordedResult).run(suite)
output=stream.getvalue()
report={
    'utc':utc_now(),'tests_run':result.testsRun,
    'passed':len(result.passed_tests),
    'passed_tests':result.passed_tests,
    'failures':[{'test':str(t),'traceback':s} for t,s in result.failures],
    'errors':[{'test':str(t),'traceback':s} for t,s in result.errors],
    'expected_legacy_failures':[str(t) for t,_ in result.expectedFailures],
    'unexpected_successes':[str(t) for t in result.unexpectedSuccesses],
    'skipped':[{'test':str(t),'reason':s} for t,s in result.skipped],
    'success':result.wasSuccessful(),'hardware_io_performed':False,
    'environment':environment_record(load_settings()),
}
(ROOT/'Results/Reports/phase1_test_results.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
(ROOT/'Results/Reports/phase1_test_results.txt').write_text(output,encoding='utf-8')
sys.stdout.reconfigure(encoding='utf-8',errors='backslashreplace')
print(output)
print(json.dumps({k:report[k] for k in ['tests_run','passed','success']}))
raise SystemExit(0 if result.wasSuccessful() else 1)
