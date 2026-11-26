"""Bounded RX-only ROM diagnostic; no flash access, RAM upload or RF commands."""
from pathlib import Path
import argparse
import json
import subprocess
import sys
import time
import zlib
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]


def run(port_name, output):
    import rx_flash_guard
    serial, loader, _, ROM, ClassicReset = rx_flash_guard.vendor_runtime()
    from esptool.reset import HardReset
    from esptool.util import FatalError
    result = dict(port=port_name, baud=115200, max_seconds=60, opens=0,
                  sync_attempts=[], reset_to_rom=0, reset_to_normal=0,
                  sync_verified=False, normal_verified=False, flash_access=False,
                  ram_upload=False, rf_commands=False, reconnects=0)
    start = time.monotonic()
    p = serial.Serial(port=None, baudrate=115200, bytesize=8, parity="N", stopbits=1,
                      timeout=.05, write_timeout=1, rtscts=False, dsrdtr=False, xonxoff=False)
    p.dtr = False
    p.rts = False
    p.port = port_name
    identified = False
    reset_started = False

    def read_status(seconds, key):
        end = min(start + 57, time.monotonic() + seconds)
        buf, raw, statuses = b"", bytearray(), []
        query_at = time.monotonic() + .5
        sent = False
        while time.monotonic() < end:
            data = p.read(2048)
            raw.extend(data)
            buf += data
            while b"\n" in buf:
                line, _, buf = buf.partition(b"\n")
                line = line.rstrip(b"\r")
                if not line.startswith(b"P2,"):
                    continue
                body, crc = line.rsplit(b",", 1)
                if zlib.crc32(body) != int(crc, 16):
                    raise ValueError("Invalid P2 CRC")
                f = body.decode("ascii").split(",")
                if f[3] == "STATUS":
                    if len(f) != 8 or f[4:8] != ["PORTABLE_V2", "RX", "0", "1"]:
                        raise ValueError("Expected BASE RX disarmed at #1; stop")
                    statuses.append(line.decode())
                if f[3] == "EVENT" and "FAILED" in f[4]:
                    raise ValueError("RX reported failure: " + line.decode())
            if len(buf) > 4096:
                raise ValueError("Oversized serial line")
            if not sent and time.monotonic() >= query_at:
                if p.write(b"STATUS\n") != 7:
                    raise IOError("Short STATUS write")
                sent = True
        result[key] = dict(statuses=statuses, raw=raw.decode("ascii", errors="backslashreplace"),
                           status_queries=int(sent))
        if not statuses:
            raise ValueError("No verified RX STATUS")
        if len({s.split(",")[2] for s in statuses}) != 1:
            raise ValueError("Multiple RX boots in one status check")
        print(key, statuses[-1], flush=True)

    # Permit only SYNC and ROM identity reads at the command boundary.
    original = loader.ESPLoader.command

    def diagnostic_command(self, op=None, *args, **kwargs):
        if time.monotonic() - start > 40:
            raise TimeoutError("ROM phase deadline; return to normal")
        if op not in (None, 0x08, 0x0A):
            raise PermissionError("Only SYNC / READ_REG authorized")
        return original(self, op, *args, **kwargs)

    loader.ESPLoader.command = diagnostic_command
    loader.SYNC_TIMEOUT = 3
    try:
        p.open()
        result["opens"] = 1
        read_status(6, "before")
        identified = True
        rom = ROM(p, baud=115200, trace_enabled=True)
        # Match stock reset behavior for this adapter; avoid reconnect wrapper.
        flow = rom.uses_hardware_flow_control()
        result["hardware_flow_control_adapter"] = flow
        reset_started = True
        result["reset_to_rom"] = 1
        ClassicReset(p, reset_delay=.05, flow_control=flow).reset()
        p.timeout = .05
        banner = bytearray()
        until = time.monotonic() + .3
        while time.monotonic() < until:
            banner.extend(p.read(2048))
        result["rom_banner"] = banner.decode("ascii", errors="backslashreplace")
        print("ROM", result["rom_banner"], flush=True)
        if b"waiting for download" not in banner:
            raise ValueError("ROM download mode not confirmed")
        for attempt in range(1, 6):
            if time.monotonic() - start > 35:
                raise TimeoutError("No time for another SYNC; return to normal")
            item = dict(attempt=attempt, success=False)
            result["sync_attempts"].append(item)
            rom.flush_input()
            try:
                rom.sync()
                if rom.sync_stub_detected:
                    raise ValueError("Unexpected resident helper")
                item["success"] = True
                result["sync_verified"] = True
                magic = rom.read_reg(rom.CHIP_DETECT_MAGIC_REG_ADDR)
                result["rom_magic"] = hex(magic)
                if magic != ROM.MAGIC_VALUE:
                    raise ValueError("Not expected ESP32 ROM")
                print("ROM SYNC AND IDENTITY VERIFIED", flush=True)
                break
            except FatalError as e:
                item["error"] = str(e)
                print(f"SYNC {attempt}/5: {e}", flush=True)
                # Continue only the documented bounded handshake on no response.
                # Corrupt responses or other errors stop; no connection/reset retry.
                if "No serial data received" not in str(e):
                    raise
                time.sleep(.05)
        if not result["sync_verified"]:
            result["diagnostic_error"] = "No response to five bounded ROM SYNC requests"
    except Exception as e:
        result["diagnostic_error"] = f"{type(e).__name__}: {e}"
        print(result["diagnostic_error"], flush=True)
    finally:
        if identified and reset_started and p.is_open:
            try:
                p.dtr = False
                result["reset_to_normal"] = 1
                HardReset(p, uses_usb=False, flow_control=False).reset()
                p.timeout = .05
                read_status(10, "after")
                result["normal_verified"] = True
            except Exception as e:
                result["return_error"] = f"{type(e).__name__}: {e}"
        p.close()
        result["serial_closed"] = not p.is_open
        result["elapsed_seconds"] = time.monotonic() - start
        (output / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(json.dumps(result, indent=2), flush=True)
    return 0 if result["sync_verified"] and result["normal_verified"] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--worker-output", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.port != "COM12":
        raise ValueError("This approved diagnostic is RX COM12 only")
    if args.worker_output:
        return run(args.port, args.worker_output)
    if not args.execute:
        print("Preview: COM12 only; one open; STATUS; one bootloader reset; <=5 SYNC; ROM ID; normal reset; STATUS; <=60s. No flash/RAM/RF.")
        return 0
    output = ROOT / "Results/Portable72_20261020" / ("RX_Diagnostic_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
    output.mkdir(exist_ok=False)
    print("Evidence:", output, flush=True)
    with (output / "operation.log").open("xb") as log:
        child = subprocess.Popen([sys.executable, "-B", str(Path(__file__).resolve()),
                                  "--port", args.port, "--worker-output", str(output)],
                                 stdout=log, stderr=subprocess.STDOUT)
        try:
            code = child.wait(timeout=60)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
            (output / "timeout.txt").write_text("60s limit; no reconnect. Normal state requires verification.")
            code = 1
    print((output / "operation.log").read_text(errors="replace"), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
