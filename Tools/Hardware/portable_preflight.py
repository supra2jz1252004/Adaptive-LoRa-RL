"""Fresh identity and artifact evidence only; no bootloader or flash operations."""
from pathlib import Path
import hashlib
import json
import time
import zlib
import argparse
from datetime import datetime, timezone
import serial
from serial.tools.list_ports import comports

ROOT = Path(r"C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project")
MANIFEST = ROOT / "Results/Portable72_20261020/verification_manifest.json"
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--ports", nargs=2, required=True)
parser.add_argument("--execute", action="store_true")
args = parser.parse_args()
if len(set(args.ports)) != 2:
    raise ValueError("Two distinct current COM ports required")
if not args.execute:
    print("Preview: artifact checks and one <=8-second STATUS-only session per specified port. No reset, flash or RF.")
    raise SystemExit(0)
OUT = ROOT / "Results/Portable72_20261020/Physical_Backups" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
OUT.mkdir(parents=True, exist_ok=False)


def save(name, obj):
    with (OUT / name).open("x", encoding="utf-8") as f:
        json.dump(obj, f, indent=2)


manifest = json.loads(MANIFEST.read_text())
checked = []
for name, digest in manifest["source_files"].items():
    assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
for item in manifest["binaries"]:
    data = (ROOT / item["path"]).read_bytes()
    assert len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"], item["path"]
    checked.append(item)
save("artifact_verification.json", dict(success=True, sources=manifest["source_files"], binaries=checked,
     manifest_sha256=hashlib.sha256(MANIFEST.read_bytes()).hexdigest()))
inventory = [dict(port=p.device, vid=p.vid, pid=p.pid, serial=p.serial_number, location=p.location)
             for p in comports()]
save("usb_inventory.json", inventory)
print("EVIDENCE", OUT, flush=True)
print("INVENTORY", json.dumps(inventory), flush=True)

for name in args.ports:
    info = next((i for i in inventory if i["port"] == name), None)
    assert info and (info["vid"], info["pid"]) == (0x10C4, 0xEA60), "Unexpected/missing USB device; stop"
    result = dict(port=name, metadata=info, opens=0, status_queries=0, statuses=[], chunks=[],
                  success=False, error=None, automatic_reset=False, automatic_retry=False)
    p = serial.Serial(port=None, baudrate=115200, bytesize=8, parity="N", stopbits=1,
                      timeout=.1, write_timeout=1, rtscts=False, dsrdtr=False)
    p.dtr = False
    p.rts = False
    p.port = name
    start = time.monotonic()
    buf = b""
    try:
        p.open()
        result["opens"] = 1
        while time.monotonic() - start < 8:
            data = p.read(1024)
            if data:
                result["chunks"].append(dict(utc=time.time(), raw_hex=data.hex()))
                buf += data
                while b"\n" in buf:
                    line, _, buf = buf.partition(b"\n")
                    line = line.rstrip(b"\r")
                    if not line.startswith(b"P2,"):
                        continue
                    body, crc = line.rsplit(b",", 1)
                    assert zlib.crc32(body) == int(crc, 16), "Telemetry CRC failure"
                    fields = body.decode("ascii").split(",")
                    if len(fields) == 8 and fields[3] == "STATUS":
                        status = dict(profile=fields[4], role=fields[5], armed=int(fields[6]),
                                      config=int(fields[7]), boot=fields[2], raw=line.decode())
                        result["statuses"].append(status)
                        assert status["role"] in ("TX", "RX"), "Unrecognized role"
                        assert status["profile"] == "PORTABLE_V2", "Unexpected installed profile"
                        assert status["armed"] == 0 and status["config"] == 1, "Not disarmed configuration 1"
                assert len(buf) <= 4096, "Oversized serial fragment"
            if result["statuses"]:
                break
            if not result["status_queries"] and time.monotonic() - start >= 1:
                result["status_queries"] = 1
                assert p.write(b"STATUS\n") == 7, "Short STATUS write"
        assert result["statuses"], "No valid STATUS; do not proceed"
        result["success"] = True
    except BaseException as e:
        result["error"] = f"{type(e).__name__}: {e}"
        raise
    finally:
        p.close()
        result["serial_closed"] = not p.is_open
        result["elapsed_seconds"] = time.monotonic() - start
        save(name + "_identity.json", result)
        print(json.dumps({k: v for k, v in result.items() if k != "chunks"}), flush=True)

roles = {json.loads((OUT / (p + "_identity.json")).read_text())["statuses"][-1]["role"]: p
         for p in args.ports}
assert set(roles) == {"RX", "TX"}, "Two distinct roles required"
save("confirmed_roles.json", roles)
print("CONFIRMED", json.dumps(roles), flush=True)
