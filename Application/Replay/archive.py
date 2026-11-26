"""Pinned Phase 2/3 publications, typed CSV decoding and encounter-order checks."""
from copy import deepcopy
import csv
import io
import json
from pathlib import Path
from Application.Data_Pipeline.core import digest, strict_json
from Application.Data_Pipeline.schemas import TABLES, validate
from Application.Environment import PHASE2_BUILD, PHASE3_BUILD, window_size

PHASE2_MANIFEST_SHA = '9dc4efadd5f2efd1ac1d2aa9992abccac1cf7108b8d1003bb9fdd68e48feef7d'
PHASE3_MANIFEST_SHA = '4c0c0af6b076190511a1349841cd48075e176b46a6b402ae979da3f57dd39708'


class ArchiveError(ValueError):
    pass


def decode_csv(raw, table):
    reader = csv.DictReader(io.StringIO(raw.decode('utf-8-sig'), newline=''))
    if reader.fieldnames != list(TABLES[table]):
        raise ArchiveError('Unexpected columns: ' + table)
    result = []
    for cells in reader:
        row = {}
        for key, spec in TABLES[table].items():
            value = cells[key]
            if value == '' and spec['nullable']:
                value = None
            elif spec['type'] != 'str':
                value = strict_json(value)
            row[key] = value
        validate(table, row)
        result.append(row)
    return result


class Phase2Archive:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.inputs = {}
        self._bytes = {}
        derived = f'Data/Derived/phase2_{PHASE2_BUILD}/'
        self.manifest = strict_json(self._read(derived+'data_pipeline_manifest.json', PHASE2_MANIFEST_SHA))
        for entry in self.manifest['artifacts']:
            self._read(entry['path'], entry['sha256'])
        for entry in self.manifest['sources']:
            self._read(entry['source_file'], entry['sha256'])
        phy_root = f'Results/Phase3/{PHASE3_BUILD}/'
        self.phy_manifest = strict_json(self._read(phy_root+'manifest.json', PHASE3_MANIFEST_SHA))
        for name, sha in self.phy_manifest['artifact_sha256'].items():
            self._read(phy_root+name, sha)
        # Check the reused calculation code, without republishing any old result.
        for name, sha in self.phy_manifest['inputs'].items():
            self._read(name, sha)
        files = dict(attempt_evidence='evidence_records.csv', boundary='boundaries.csv',
                     run='runs.csv', session='sessions.csv', run_quality='run_quality_v2.csv',
                     split_metadata='split_metadata.csv', transport_event='transport_events.csv')
        self._tables = {table: decode_csv(self._bytes[derived+file], table) for table, file in files.items()}
        self._windows = {size: decode_csv(self._bytes[derived+f'decision_windows_{size}.csv'], 'decision_window') for size in (5, 10, 20)}
        records = self._tables['attempt_evidence']
        self._by_id = {row['record_id']: row for row in records}
        if len(self._by_id) != len(records):
            raise ArchiveError('Duplicate evidence ID')
        clean = decode_csv(self._bytes[f'Data/Clean/phase2_{PHASE2_BUILD}/clean_attempts.csv'], 'attempt_evidence')
        if clean != [r for r in records if r['is_attempt']]:
            raise ArchiveError('Clean/evidence disagreement')
        admitted = [r['record_id'] for r in records if r['window_admissible']]
        for size, windows in self._windows.items():
            ids = [identifier for w in windows for identifier in w['attempt_ids']]
            if ids != admitted:
                raise ArchiveError('Windows changed chronology or attempt coverage')
            for w in windows:
                rows = self.attempts(w)
                for row in rows:
                    if any(row[key] != w[key] for key in ('source_session_id', 'source_run_id', 'segment_id', 'config_id', 'floor', 'place')):
                        raise ArchiveError('Window crosses a boundary')
                if sum(r['evidence_type']=='DIRECT_RECEIVED' for r in rows) != w['received']:
                    raise ArchiveError('Window count disagreement')

    def _read(self, relative, expected):
        path = (self.root/relative).resolve()
        if not path.is_relative_to(self.root):
            raise ArchiveError('Input path escapes project')
        raw = self._bytes.get(relative)
        if raw is None:
            raw = path.read_bytes()
        if digest(raw) != expected:
            raise ArchiveError('SHA-256 mismatch: ' + relative)
        self.inputs[relative] = expected
        self._bytes[relative] = raw
        return raw

    def table(self, name, domain=None):
        return deepcopy([r for r in self._tables[name] if domain is None or r['evidence_domain']==domain])

    def windows(self, size=10, domain='HISTORICAL', run_id=None, session_id=None):
        return deepcopy([w for w in self._windows[window_size(size)] if w['evidence_domain']==domain
                         and (run_id is None or w['source_run_id']==run_id)
                         and (session_id is None or w['source_session_id']==session_id)])

    def attempts(self, window):
        return deepcopy([self._by_id[i] for i in window['attempt_ids']])
