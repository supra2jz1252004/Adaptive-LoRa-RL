"""Fail the entire run if a serial-open or enumeration call is attempted."""
from contextlib import contextmanager,ExitStack
from unittest.mock import patch

@contextmanager
def offline_guard():
    attempts=[]
    def reject(*args,**kwargs):
        attempts.append('BLOCKED_SERIAL_OR_ENUMERATION')
        raise AssertionError('PHASE6 OFFLINE ONLY: serial access prohibited')
    with ExitStack() as stack:
        for name in ('serial.Serial.open','serial.tools.list_ports.comports','serial.tools.list_ports.grep'):
            stack.enter_context(patch(name,reject))
        try:yield attempts
        finally:
            if attempts:raise AssertionError('Phase6 acceptance failed: a serial access attempt occurred')
