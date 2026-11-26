"""Entry-point guard: record prohibited serial operations and computation paths."""
from contextlib import contextmanager,ExitStack
from unittest.mock import patch

@contextmanager
def offline_guard():
    attempts=[]
    def reject(*args,**kwargs):
        attempts.append('PROHIBITED_SERIAL_ACCESS');raise AssertionError('Phase7 is strictly offline')
    # Only patch serial APIs; analysis modules never import learner/simulator execution.
    with ExitStack() as stack:
        for name in ['serial.Serial.open','serial.tools.list_ports.comports','serial.tools.list_ports.grep']:
            stack.enter_context(patch(name,reject))
        try:yield attempts
        finally:
            if attempts:raise AssertionError('Phase7 hardware-access attempt recorded')
