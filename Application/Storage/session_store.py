from dataclasses import asdict
import json
import logging
import os
from pathlib import Path
import re

from Application.Utilities.errors import StorageError
from Application.Utilities.models import json_value, utc_now


class SessionStore:
    """Own new files only; never append to an existing session or historical CSV."""
    def __init__(self, root, metadata):
        self.root = Path(root).resolve()
        self.metadata = metadata
        self.events = self.logs = None
        self.closed = False
        if not re.fullmatch(r'session_[a-f0-9]{32}', metadata.session_id):
            raise StorageError('Invalid session identifier')
        base = self.root / 'Data/Sessions'
        if not base.resolve().is_relative_to(self.root) or any(p.is_symlink() or p.is_junction() for p in [self.root/'Data', base] if p.exists()):
            raise StorageError('Session storage must not traverse a link/junction outside the project')
        self.path = base / metadata.session_id
        try:
            base.mkdir(parents=True, exist_ok=True)
            self.path.mkdir(exist_ok=False)
            self.events = (self.path/'events.jsonl').open('x', encoding='utf-8', newline='\n')
            self.logs = (self.path/'logs.jsonl').open('x', encoding='utf-8', newline='\n')
            self.write_document('session.json', asdict(metadata))
        except (OSError, StorageError) as exc:
            self.close()
            raise StorageError(f'Cannot create new session storage: {exc}') from exc

    def _append(self, stream, payload):
        if self.closed or stream is None:
            raise StorageError('Session storage is closed')
        try:
            text = json.dumps(json_value(payload), ensure_ascii=True, allow_nan=False, sort_keys=True)
            stream.write(text + '\n')
            stream.flush()
            os.fsync(stream.fileno())
        except (OSError, ValueError, TypeError) as exc:
            raise StorageError(f'Cannot durably append session record: {exc}') from exc

    def event(self, kind, at, payload, *, run_id=None, epoch_id=None):
        self._append(self.events, {'schema_version': 1, 'session_id': self.metadata.session_id,
                     'run_id': run_id, 'epoch_id': epoch_id, 'observed_utc': utc_now(),
                     'observed_monotonic': at, 'evidence': self.metadata.evidence,
                     'kind': kind, 'payload': payload})

    def write_document(self, name, value):
        if self.closed or not re.fullmatch(r'[a-z0-9_-]+\.json', name):
            raise StorageError('Invalid document name or closed store')
        try:
            text = json.dumps(json_value(value), indent=2, sort_keys=True, allow_nan=False)
            with (self.path/name).open('x', encoding='utf-8', newline='\n') as stream:
                stream.write(text + '\n')
                stream.flush()
                os.fsync(stream.fileno())
        except (OSError, ValueError, TypeError) as exc:
            raise StorageError(f'Cannot write exclusive session document {name}: {exc}') from exc

    def close(self):
        for stream in (self.events, self.logs):
            if stream is not None and not stream.closed:
                stream.close()
        self.closed = True


class StructuredLogHandler(logging.Handler):
    def __init__(self, store):
        super().__init__()
        self.store = store

    def emit(self, record):
        # Propagate storage failures. logging's default silent fallback would
        # let an experiment continue after its evidence stopped being saved.
        self.store._append(self.store.logs, {
            'utc': utc_now(), 'session_id': self.store.metadata.session_id,
            'evidence': self.store.metadata.evidence, 'level': record.levelname,
            'event': getattr(record, 'event', 'message'), 'message': record.getMessage(),
            'exception': logging.Formatter().formatException(record.exc_info) if record.exc_info else None,
        })


def session_logger(store):
    logger = logging.Logger('adaptive_lora.' + store.metadata.session_id, level=logging.INFO)
    logger.propagate = False
    logger.addHandler(StructuredLogHandler(store))
    return logger
