"""Reject and record any serial open/enumeration attempt, including swallowed errors."""
from contextlib import contextmanager, ExitStack
from unittest.mock import patch

@contextmanager
def offline_guard():
    attempts=[]
    def reject(*args,**kwargs):
        attempts.append('BLOCKED_SERIAL_OPEN_OR_ENUMERATION')
        raise AssertionError('PHASE6B OFFLINE ONLY: serial access prohibited')
    with ExitStack() as stack:
        for name in ('serial.Serial.open','serial.tools.list_ports.comports','serial.tools.list_ports.grep'):
            stack.enter_context(patch(name,reject))
        try: yield attempts
        finally:
            if attempts: raise AssertionError('Phase6B acceptance failed: hardware access attempted')
