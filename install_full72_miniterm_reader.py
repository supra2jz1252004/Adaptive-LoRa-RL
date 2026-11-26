"""Apply a precisely matched, host-only miniterm-style serial reader adjustment with backup.

No ESP32 access, firmware writes, RF activation, database modification or dependency installs.
"""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import sys
from datetime import datetime, timezone

ORIGINAL_SHA = "160a37877a0c8565c3b9fca98af5ab7c2a1a403ebccf45aa5df848eaa17817af"
PATCH_SHA = "63aac8c6ce3af4e93de23ec51042e38f13e02144f0ead4cae0fa303d1be2114a"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument('--check', action='store_true')
    group.add_argument('--apply', action='store_true')
    args=ap.parse_args()
    root=Path(__file__).resolve().parent
    target=root/'Application'/'Final'/'portable_live.py'
    patch=root/'patch'/'portable_live.py'
    if not target.is_file() or not patch.is_file():
        print('STOP: Project root or patch missing; run script from extracted project root.')
        return 2
    if sha(patch)!=PATCH_SHA:
        print('STOP: Patch SHA256 mismatch; no files changed.')
        return 2
    current=sha(target)
    print('TARGET:',target)
    print('TARGET_SHA256:',current)
    print('EXPECTED_ORIGINAL_SHA256:',ORIGINAL_SHA)
    if current==PATCH_SHA:
        print('ALREADY_PATCHED: no change needed')
        return 0
    if current!=ORIGINAL_SHA:
        print('STOP: Existing source differs from the confirmed FIRST serial patch. No files changed. Share file before patching.')
        return 2
    print('VERIFIED: installed serial-patch baseline matches; firmware and data directories untouched.')
    if args.check:
        print('CHECK_PASS: run --apply only if you choose to update the PC serial reader.')
        return 0
    timestamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    backup=target.with_name('portable_live.py.before_miniterm_reader_'+timestamp+'.bak')
    if backup.exists():
        print('STOP: backup name collision')
        return 2
    shutil.copy2(target,backup)
    if sha(backup)!=ORIGINAL_SHA:
        print('STOP: backup readback mismatch; source not replaced.')
        return 2
    temp=target.with_name('portable_live.py.miniterm_reader_tmp')
    if temp.exists():
        print('STOP: temp already exists, leaving source untouched.')
        return 2
    try:
        shutil.copyfile(patch,temp)
        if sha(temp)!=PATCH_SHA:
            print('STOP: temporary copy mismatch; original untouched.')
            return 2
        os.replace(temp,target)
    finally:
        if temp.exists():temp.unlink()
    print('PATCH_APPLIED:',target)
    print('BACKUP:',backup)
    print('READBACK_MATCH:',sha(target)==PATCH_SHA)
    return 0 if sha(target)==PATCH_SHA else 2

if __name__=='__main__':
    sys.exit(main())
