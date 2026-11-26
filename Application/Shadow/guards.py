"""Fail closed at entry points, without opening or enumerating a device."""
from contextlib import contextmanager,ExitStack
from unittest.mock import patch

@contextmanager
def offline_guard():
    attempts=[]
    def reject(*args,**kwargs):
        attempts.append('PROHIBITED_OPERATION');raise AssertionError('Phase8A: offline frozen inference only')
    with ExitStack() as stack:
        for name in ['serial.Serial.open','serial.Serial.write','serial.tools.list_ports.comports','serial.tools.list_ports.grep',
                     'Application.Learning.q_learning.QLearner.__init__','Application.Learning.q_learning.QLearner.update',
                     'Application.Bandits.discounted_beta.DiscountedBeta.__init__','Application.Bandits.discounted_beta.DiscountedBeta.update',
                     'random.Random.betavariate','subprocess.Popen','os.system']:
            stack.enter_context(patch(name,reject))
        try: yield attempts
        finally:
            if attempts: raise AssertionError('Prohibited operation recorded in Phase8A')
