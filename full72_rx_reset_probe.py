"""Read-only ESP32 RX reset-stream probe. Does not write to serial or flash.

Operator presses and releases the ESP32 EN/RST button as instructed; do not
press BOOT. Only RX USB should be connected. TX must be off.
"""
import argparse
import re
import time
import zlib

BAUD = 115200
DURATION = 16


def classify(line):
    line = line.strip(b'\r')
    if line == b'e0':
        return 'e0'
    if line.startswith(b'P2,'):
        try:
            body, crc_bytes = line.rsplit(b',', 1)
            good = bool(re.fullmatch(rb'[0-9a-fA-F]{8}', crc_bytes)) and ((zlib.crc32(body) & 0xffffffff) == int(crc_bytes, 16))
        except ValueError:
            good = False
        return 'P2_VALID' if good else 'P2_BAD_CRC'
    if line.startswith((b'rst:', b'boot:', b'ets ', b'ESP-ROM:')) or b'SPI_FAST_FLASH_BOOT' in line:
        return 'BOOT_LOG'
    if line:
        return 'OTHER'
    return 'EMPTY'


def self_test():
    assert classify(b'e0\r') == 'e0'
    ok = b'P2,1,b1460c3c6882403d,STATUS,PORTABLE_V2_FULL72,RX,0,1,4abd9295'
    assert classify(ok) == 'P2_VALID'
    assert classify(ok[:-8] + b'00000000') == 'P2_BAD_CRC'
    assert classify(b'rst:0x1 (POWERON_RESET)') == 'BOOT_LOG'
    assert classify(b'random data') == 'OTHER'
    print('SELF_TEST_PASS: e0, boot logs, P2 CRC and other lines')


def main():
    parser = argparse.ArgumentParser(description='Observe RX serial while pressing EN, no serial writes')
    parser.add_argument('--port', default='COM8')
    parser.add_argument('--self-test', action='store_true')
    a = parser.parse_args()
    if a.self_test:
        self_test()
        return 0
    if not re.fullmatch(r'COM[1-9][0-9]*', a.port.upper()):
        parser.error('Expected a COM port like COM8')
    try:
        import serial
    except ImportError:
        print('ERROR: pyserial not found; use project .venv')
        return 2
    print('READ-ONLY. TX OFF. RX ONLY. Close Serial Monitor and all other COM users.', flush=True)
    print('Use the RX EN/RST button ONLY; do NOT press BOOT. No commands sent.', flush=True)
    print('This tests whether the e0 stream pauses while the RX chip is held in reset.', flush=True)
    print('Opening COM may toggle reset lines on some adapters. Recording begins in 2 seconds.', flush=True)
    time.sleep(2)
    port = serial.Serial(port=None, baudrate=BAUD, timeout=0.10, write_timeout=0.1,
                         rtscts=False, dsrdtr=False, xonxoff=False)
    port.dtr = False
    port.rts = False
    port.port = a.port.upper()
    fragment = b''
    line_types = ('e0', 'P2_VALID', 'P2_BAD_CRC', 'BOOT_LOG', 'OTHER', 'EMPTY')
    total = dict.fromkeys(line_types, 0)
    examples = []
    samples = []
    try:
        port.open()
        start = time.monotonic()
        last_tick = 0
        second_counts = dict.fromkeys(line_types, 0)
        second_bytes = 0
        print('\n0–3 sec: Leave EN alone (baseline)', flush=True)
        while True:
            elapsed = time.monotonic() - start
            if elapsed >= DURATION:
                break
            tick = min(int(elapsed), DURATION - 1)
            if tick != last_tick:
                print(f'{last_tick:2d}–{last_tick+1:2d}s | ' +
                      f'bytes={second_bytes:5d} e0={second_counts["e0"]:5d} ' +
                      f'P2={second_counts["P2_VALID"]} boot={second_counts["BOOT_LOG"]} ' +
                      f'other={second_counts["OTHER"]}', flush=True)
                samples.append((last_tick, second_bytes, dict(second_counts)))
                last_tick = tick
                second_counts = dict.fromkeys(line_types, 0)
                second_bytes = 0
                if tick == 3:
                    print('>>> NOW HOLD RX EN/RST DOWN until the RELEASE prompt at 7s.', flush=True)
                if tick == 7:
                    print('>>> NOW RELEASE RX EN/RST. Watch for boot log / P2 STATUS.', flush=True)
            part = port.read(min(max(port.in_waiting, 1), 4096))
            if not part:
                continue
            second_bytes += len(part)
            fragment += part
            if len(fragment) > 20000 and b'\n' not in fragment:
                fragment = fragment[-256:]
            while b'\n' in fragment:
                line, fragment = fragment.split(b'\n', 1)
                kind = classify(line)
                total[kind] += 1
                second_counts[kind] += 1
                if kind in ('P2_VALID', 'P2_BAD_CRC', 'BOOT_LOG', 'OTHER') and len(examples) < 18:
                    examples.append((int(elapsed), kind, repr(line[:160])))
        print(f'{last_tick:2d}–{DURATION:2d}s | ' +
              f'bytes={second_bytes:5d} e0={second_counts["e0"]:5d} ' +
              f'P2={second_counts["P2_VALID"]} boot={second_counts["BOOT_LOG"]} ' +
              f'other={second_counts["OTHER"]}', flush=True)
        samples.append((last_tick, second_bytes, dict(second_counts)))
    except (Exception, KeyboardInterrupt) as exc:
        print('ERROR:', type(exc).__name__, str(exc)[:240], flush=True)
        return 2
    finally:
        if port.is_open:
            port.close()
        print('SERIAL_CLOSED:', not port.is_open, flush=True)
    print('TOTAL_LINES:', {k: v for k, v in total.items() if v})
    print('FIRST_NON_E0_LINES:', examples)
    baseline = sum(x[2]['e0'] for x in samples if x[0] < 3)
    during_hold = sum(x[2]['e0'] for x in samples if 4 <= x[0] < 7)
    after_release = sum(x[2]['e0'] for x in samples if x[0] >= 9)
    print('E0_BY_PHASE: before=', baseline, 'while_EN_held=', during_hold, 'after_release=', after_release)
    if total['P2_VALID']:
        print('RESULT: CRC_VALID_P2_SEEN; review lines and confirm RX profile/state.')
    elif total['BOOT_LOG']:
        print('RESULT: BOOT_LOG_SEEN_BUT_NO_VALID_P2; investigate application startup.')
    elif baseline > 100 and during_hold < max(5, baseline // 20):
        print('RESULT: E0_PAUSED_DURING_EN; RX hardware/firmware was the likely source.')
    elif baseline > 100:
        print('RESULT: E0_NOT_CLEARED; inspect reset timing and COM adapter/source.')
    else:
        print('RESULT: INCONCLUSIVE; inspect counts above.')
    print('Share complete output. No firmware changes were made.')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
