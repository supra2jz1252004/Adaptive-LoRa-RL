"""Bounded, receive-only ESP32 RX USB diagnostic for FULL72.

Does NOT send STATUS/ARM/SET, flash, or access TX intentionally. Opening a
serial port can affect DTR/RTS on some USB drivers despite setting both low.
No file writes, reconnects, retries, or deliberate reset commands.
"""
import argparse
import re
import time
import zlib

MAX_CAPTURE = 65536
BAUD = 115200


def parse_status(raw):
    try:
        line = raw.decode('ascii').strip()
        if not line.startswith('P2,'):
            return None
        body, crc_text = line.rsplit(',', 1)
        if not re.fullmatch(r'[0-9a-fA-F]{8}', crc_text):
            return {'valid': False, 'reason': 'invalid CRC text', 'sample': repr(line[:120])}
        actual = zlib.crc32(body.encode('ascii')) & 0xFFFFFFFF
        if int(crc_text, 16) != actual:
            return {'valid': False, 'reason': 'CRC mismatch', 'sample': repr(line[:120])}
        parts = body.split(',')
        if len(parts) >= 8 and parts[3] == 'STATUS':
            return {'valid': True, 'kind': 'STATUS', 'role': parts[5],
                    'profile': parts[4], 'armed': parts[6],
                    'config': parts[7], 'sample': line[:160]}
        return {'valid': True, 'kind': parts[3] if len(parts) > 3 else 'UNKNOWN',
                'sample': line[:160]}
    except (ValueError, UnicodeDecodeError):
        return {'valid': False, 'reason': 'non-ASCII or malformed P2', 'sample': repr(raw[:80])}


def inspect(data):
    lines = data.split(b'\n')
    records = [parse_status(line.rstrip(b'\r')) for line in lines if line.startswith(b'P2,')]
    valid = [r for r in records if r and r.get('valid')]
    statuses = [r for r in valid if r.get('kind') == 'STATUS']
    print('BYTES_CAPTURED:', len(data))
    print('FIRST_128_HEX:', data[:128].hex(' '))
    print('FIRST_128_REPR:', repr(data[:128]))
    print('NEWLINE_COUNT:', data.count(b'\n'))
    print('P2_RECORDS:', len(records), 'CRC_VALID:', len(valid), 'STATUS_VALID:', len(statuses))
    print('FIRST_LINES_REPR:')
    for line in lines[:12]:
        if line:
            print(' ', repr(line[:160]))
    if len(lines) > 12:
        print('  ... additional lines omitted')
    if statuses:
        for s in statuses[:4]:
            print('VALID_STATUS:', s['sample'])
        boot_ids = {s['sample'].split(',')[2] for s in statuses}
        if len(boot_ids) > 1 or data.count(b'e0') > 10 or data.count(b'\xe0') > 10:
            print('RESULT: VALID STATUS BUT EXTRA BOOT IDs OR e0 FLOOD; STOP AND REVIEW')
            return 2
        good = any(s['role'] == 'RX' and s['profile'] == 'PORTABLE_V2_FULL72'
                   and s['armed'] == '0' and s['config'] == '1' for s in statuses)
        if good:
            print('RESULT: RX FULL72 valid CRC, DISARMED, config #1 OBSERVED')
            return 0
        print('RESULT: VALID STATUS, BUT WRONG ROLE/PROFILE/STATE; STOP')
        return 2
    if data.count(b'e0') > 10 or data.count(b'\xe0') > 10:
        print('RESULT: REPEATED e0 BYTES/TEXT WITH NO VALID RX STATUS; STOP')
    elif data:
        print('RESULT: DATA SEEN, BUT NO VALID RX STATUS; STOP')
    else:
        print('RESULT: NO DATA FROM RX DURING CAPTURE; STOP')
    print('Do not flash, arm TX, or retry automatically; share output for diagnosis.')
    return 2


def self_test():
    ok = b'P2,1,b1460c3c6882403d,STATUS,PORTABLE_V2_FULL72,RX,0,1,4abd9295'
    assert parse_status(ok)['valid']
    assert parse_status(ok)['role'] == 'RX'
    assert not parse_status(ok[:-8]+b'00000000')['valid']
    assert parse_status(b'e0') is None
    print('SELF_TEST_PASS: P2 CRC, RX identity, corrupted CRC and non-P2 rejection')


def main():
    a = argparse.ArgumentParser(description='Bounded RX-only USB capture; no commands sent')
    a.add_argument('--port', default='COM8', help='Confirmed receiver serial port, default COM8')
    a.add_argument('--seconds', type=float, default=20.0, help='Capture seconds, 5..30')
    a.add_argument('--self-test', action='store_true')
    args = a.parse_args()
    if args.self_test:
        self_test()
        return 0
    if not re.fullmatch(r'COM[1-9][0-9]*', args.port.upper()) or not 5 <= args.seconds <= 30:
        a.error('Requires an explicit Windows COM port and 5..30 seconds')
    try:
        import serial
    except ImportError:
        print('ERROR: pyserial missing. Use the existing project .venv Python. No port opened.')
        return 2
    print(f'READ_ONLY: {args.port.upper()} {BAUD} 8N1 for {args.seconds:g}s; one open; zero write calls')
    print('TX must be OFF; close Serial Monitor, dashboard and all COM-port users.')
    print('No deliberate reset. NOTE: USB driver port-open may still toggle ESP32 reset lines.')
    capture = bytearray()
    ser = serial.Serial(port=None, baudrate=BAUD, timeout=0.2,
                        write_timeout=0.2, rtscts=False, dsrdtr=False, xonxoff=False)
    try:
        ser.dtr = False
        ser.rts = False
        ser.port = args.port.upper()
        ser.open()
        end = time.monotonic() + args.seconds
        while time.monotonic() < end and len(capture) < MAX_CAPTURE:
            part = ser.read(min(512, MAX_CAPTURE - len(capture)))
            if part:
                capture.extend(part)
    except (Exception, KeyboardInterrupt) as err:
        print('SERIAL_ERROR:', type(err).__name__, str(err)[:280])
        if capture:
            inspect(bytes(capture))
        return 2
    finally:
        if ser.is_open:
            ser.close()
        print('SERIAL_CLOSED:', not ser.is_open)
    return inspect(bytes(capture))


if __name__ == '__main__':
    raise SystemExit(main())
