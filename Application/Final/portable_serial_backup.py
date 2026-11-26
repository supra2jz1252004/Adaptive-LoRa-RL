"""Bounded Portable RX reads; keep pySerial's open/settings/close unchanged."""
import sys


def read_chunk(port):
    if sys.platform == 'win32':
        from serial.serialwin32 import Serial
        if isinstance(port, Serial):
            return _windows_read(port, 512)
    # Existing non-Windows and injected/mock transport contract.
    return port.read(min(512, port.in_waiting or 1))


def _windows_read(port, size):
    """ReadFile with the existing .2s timeout, without ClearCommError polling.

    COM3/CP210x driver 6.7.0.0 reproduced stale-byte floods through pySerial's
    in_waiting/read polling. Direct reads, as used by Arduino Monitor, did not.
    Do not filter, flush, synthesize bytes, change control lines, or retry errors.
    """
    import ctypes
    from serial import win32, SerialException, PortNotOpenError

    if not port.is_open:
        raise PortNotOpenError()
    if not 1 <= size <= 512:
        raise ValueError('Serial read must be bounded to 1..512 bytes')
    if not win32.ResetEvent(port._overlapped_read.hEvent):
        raise SerialException(f'ResetEvent failed: {ctypes.WinError()}')
    buffer = ctypes.create_string_buffer(size)
    count = win32.DWORD()
    ok = win32.ReadFile(port._port_handle, buffer, size, ctypes.byref(count),
                        ctypes.byref(port._overlapped_read))
    if not ok and win32.GetLastError() not in (win32.ERROR_SUCCESS, win32.ERROR_IO_PENDING):
        raise SerialException(f'ReadFile failed: {ctypes.WinError()}')
    if not win32.GetOverlappedResult(port._port_handle, ctypes.byref(port._overlapped_read),
                                   ctypes.byref(count), True):
        raise SerialException(f'GetOverlappedResult failed: {ctypes.WinError()}')
    if count.value > size:
        raise SerialException('Windows returned more bytes than requested')
    return buffer.raw[:count.value]
