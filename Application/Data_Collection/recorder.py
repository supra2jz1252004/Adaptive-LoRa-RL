"""Coordinate observation, metadata and storage; contains no radio commands."""
from Application.Communication.parser import PacketParser
from Application.Data_Collection.accounting import RunTracker
from Application.Storage.session_store import SessionStore, session_logger
from Application.Utilities.errors import PacketParseError, TransportError
from Application.Utilities.models import (BootEvent, ConfigEvent, DataPacket, SessionMetadata,
                                          environment_record, new_id, utc_now, json_value)


class FoundationRecorder:
    def __init__(self, root, settings, *, evidence='SIMULATED'):
        self.settings = settings
        self.tracker = RunTracker(new_id('session'), settings, evidence)
        metadata = SessionMetadata(self.tracker.session_id, utc_now(), evidence, settings.as_dict(), environment_record(settings))
        self.store = SessionStore(root, metadata)
        self.log = session_logger(self.store)
        self.parser = PacketParser(settings.max_line_bytes)
        self.rejected_lines = 0
        self.finished = False
        self.log.info('Session created; no RF control implemented', extra={'event': 'session_started'})

    def _event(self, kind, at, payload):
        self.store.event(kind, at, payload,
                         run_id=self.tracker.run.run_id if self.tracker.run else None,
                         epoch_id=self.tracker.epoch.epoch_id)

    def start_run(self, at, config, **labels):
        metadata = self.tracker.start(at, config, **labels)
        # Additive Phase 2 provenance; existing journals remain unchanged/readable.
        metadata['requested_config'] = json_value(config)
        metadata['attempt_anchor'] = json_value(self.tracker.start_anchor)
        metadata['expected_first'] = self.tracker.expected_first
        self._event('run_started', at, metadata)
        return metadata

    def receive(self, item):
        self.tracker._time(item.at)
        self._event('transport_' + item.kind, item.at, item)
        if item.kind in {'timeout', 'eof'}:
            return None
        if item.kind == 'mock_loss':
            if self.tracker.evidence != 'SIMULATED':
                raise TransportError('Simulator truth cannot enter a live session')
            return None
        if item.kind in {'connected', 'reconnected', 'disconnected'}:
            result = self.tracker.connection(item.kind != 'disconnected', item.at)
            self._event('observation_boundary', item.at, result)
            return result
        if item.kind == 'boot':
            if self.tracker.evidence != 'SIMULATED' or item.node not in {'tx', 'rx'}:
                raise TransportError('Explicit mock boot requires a simulated session and valid node')
            result = self.tracker.boundary('SIMULATED_' + item.node.upper() + '_REBOOT', item.at, node=item.node, confirmed=True)
            self._event('boot_observed', item.at, result)
            return result
        if item.kind == 'framing_error':
            self.tracker.boundary('FRAMING_ERROR_OBSERVATION_GAP', item.at)
            self.rejected_lines += 1
            self.log.warning(item.detail, extra={'event': 'framing_error'})
            return None
        if item.kind != 'line':
            raise TransportError('Unknown transport event')
        try:
            parsed = self.parser.parse(item.raw)
        except PacketParseError as exc:
            self.rejected_lines += 1
            self.tracker.boundary('REJECTED_LINE_OBSERVATION_GAP', item.at)
            self._event('parse_rejected', item.at, {'reason': str(exc), 'raw': item.raw})
            self.log.warning(str(exc), extra={'event': 'parse_rejected'})
            return None
        self._event('parsed_event', item.at, parsed)
        if isinstance(parsed, DataPacket):
            outcome = self.tracker.accept(parsed, item.at)
            self._event('packet_accounting', item.at, outcome)
            return outcome
        if isinstance(parsed, BootEvent):
            boundary = self.tracker.boundary(parsed.evidence, item.at, node=parsed.node)
            self._event('boot_observed', item.at, boundary)
        if isinstance(parsed, ConfigEvent):
            if parsed.index_matches_tuple is False:
                self.log.warning('Legacy configuration index differs from reported tuple; no peer verification', extra={'event': 'config_index_mismatch'})
                if self.tracker.run:
                    self.tracker.run.flags.add('CONFIG_INDEX_TUPLE_MISMATCH')
            if parsed.name in {'CONFIG_QUEUED', 'CONFIG_SENT', 'CONFIG_SYNCED', 'CONFIG_APPLIED_UNCONFIRMED', 'CONFIG_WARNING'}:
                self.tracker.boundary(parsed.name + '_TIMING_UNKNOWN', item.at)
            elif (parsed.name == 'CONFIG_STATUS' and self.tracker.anchor
                    and parsed.config != self.tracker.anchor.config):
                self.tracker.boundary('STATUS_TUPLE_CHANGED', item.at)
        return parsed

    def stop_run(self, at, boundary=None):
        summary = self.tracker.stop(at, boundary)
        summary['attempt_boundary'] = json_value(boundary)
        run_id = summary['metadata']['run_id']
        self.store.event('run_stopped', at, summary, run_id=run_id, epoch_id=self.tracker.epoch.epoch_id)
        self.store.write_document(run_id + '.json', summary)
        return summary

    def finish(self, status='completed'):
        if self.finished:
            return
        try:
            if self.tracker.run:
                self.stop_run(self.tracker.last_time)
            self.log.info('Session ' + status, extra={'event': 'session_finished'})
            self.store.write_document('completion.json', {'ended_utc': utc_now(), 'status': status,
                                      'rejected_lines': self.rejected_lines,
                                      'device_io_performed': False if self.tracker.evidence == 'SIMULATED' else None,
                                      'device_io_note': 'Mock sessions perform no device I/O; callers own live transport I/O accounting.'})
        finally:
            self.store.close()
            self.finished = True

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.finish('interrupted' if exc_type is KeyboardInterrupt else ('failed' if exc_type else 'completed'))
