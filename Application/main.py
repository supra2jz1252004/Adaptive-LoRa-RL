"""Offline Phase 1 entry point. There is deliberately no live/control command."""
import argparse
import json
import sys

from Application.Communication.scenarios import foundation_scenario
from Application.Communication.transport import MockSerialTransport
from Application.Configuration_Control.catalog import CATALOG, by_id
from Application.Data_Collection.accounting import AttemptBoundary
from Application.Data_Collection.recorder import FoundationRecorder
from Application.Utilities.errors import FoundationError
from Application.Utilities.models import environment_record, json_value
from Application.Utilities.settings import PROJECT_ROOT, load_settings


def mock_demo(settings, root=PROJECT_ROOT):
    with FoundationRecorder(root, settings) as recorder, MockSerialTransport(foundation_scenario()) as transport:
        recorder.receive(transport.read_event())
        recorder.start_run(5.2, by_id(1), place='SIMULATED_PHASE1_FIXTURE')
        while True:
            item = transport.read_event()
            recorder.receive(item)
            if item.kind == 'eof':
                break
        # Simulator-only truth: final TX attempted ID 5 after received ID 4.
        boundary = AttemptBoundary(recorder.tracker.epoch.epoch_id, 1, 5, 'MOCK_GROUND_TRUTH')
        summary = recorder.stop_run(34, boundary)
        return {'session_directory': str(recorder.store.path), 'summary': json_value(summary),
                'rejected_lines': recorder.rejected_lines, 'evidence': 'SIMULATED', 'device_io_performed': False}


def main(argv=None):
    parser = argparse.ArgumentParser(description='Phase 1 foundation: offline checks, catalog and mock scenarios only')
    parser.add_argument('--settings', help='JSON settings path; defaults to project Configuration/settings.json')
    parser.add_argument('command', choices=['check', 'catalog', 'mock-demo'])
    args = parser.parse_args(argv)
    try:
        if sys.prefix == sys.base_prefix:
            raise FoundationError('Use .venv\\Scripts\\python.exe; run Setup_Environment.ps1 first')
        settings = load_settings(args.settings)
        if args.command == 'check':
            result = {'settings': settings.as_dict(), 'environment': environment_record(settings), 'legacy_catalog_count': len(CATALOG)}
        elif args.command == 'catalog':
            result = [{'id': c.config_id, 'tuple': c.as_tuple(), 'ldro_review_required': c.ldro_review_required} for c in CATALOG]
        else:
            result = mock_demo(settings)
        print(json.dumps(result, indent=2, allow_nan=False))
        return 0
    except FoundationError as exc:
        print(f'Phase 1 stopped: {exc}', file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print('Phase 1 interrupted; session was finalized where storage remained available.', file=sys.stderr)
        return 130


if __name__ == '__main__':
    raise SystemExit(main())
