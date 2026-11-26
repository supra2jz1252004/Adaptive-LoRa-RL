"""Runnable, bounded WirelessConfig observer and persistent contextual-bandit dashboard."""
import argparse
from dataclasses import asdict
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import platform
import secrets
import threading
import time
import uuid
import webbrowser

from . import LEGACY, LEGACY_SAMPLE, MODEL_VERSION
from .legacy_adapter import LegacySketchBridge
from .legacy_serial import SerialPairReader, port_inventory, port_name, verify_selected
from .legacy_switch import SupervisedSwitch, SwitchFailure, RECOVERY
from .candidate_serial import CandidateSerialReader, PROFILE
from .learning import Parameters, cost, wilson
from .store import encoded
from Application.Configuration_Control.catalog import by_id

ROOT = Path(__file__).resolve().parents[2]
TERMINAL_WINDOW_REASONS = {
    'PHY_CHANGED_WITHIN_WINDOW', 'RX_CONFIGURATION_NOT_CONFIRMED_AT_WINDOW_START',
    'RX_CONFIGURATION_UNCERTAIN_OR_CHANGED', 'RX_CONFIGURATION_TRANSITION_OVERLAPS_WINDOW',
    'DUPLICATE_RX_PACKET_ID', 'TX_RX_PHY_DISAGREEMENT',
}


class LiveApplication:
    def __init__(self, output, *, sample=False, scenario='UNLABELLED', seconds=120,
                 reader=None, identities=None, parameters=None, supervised=None, candidate=False):
        self.lock = threading.RLock()
        self.stop_event, self.done = threading.Event(), threading.Event()
        self.sample, self.reader, self.seconds = sample, reader, seconds
        self.supervised = supervised
        self.candidate = candidate
        if candidate and not sample and not isinstance(reader, CandidateSerialReader):
            raise PermissionError("Candidate mode requires its explicit transport authority")
        if supervised and (supervised.sample != sample or not sample and
                (reader is None or reader.switch_target != supervised.target or not reader.switch_approved)):
            raise PermissionError('Supervisor and transport authority must match the exact run/target')
        self.epoch, self.monotonic_epoch = time.time(), time.monotonic()
        self.phase, self.error, self.wait_reason = 'READY', None, 'WAITING_FOR_STREAMS'
        self.scenario = scenario
        self.outcomes, self.events = [], []
        self.byte_counts = {'RX': 0, 'TX': 0}
        self.last_byte_time = {'RX': None, 'TX': None}
        self.finished_utc = None
        self.thread = None
        self.output = Path(output).resolve()
        run_id = time.strftime('%Y%m%dT%H%M%S', time.gmtime()) + '-' + uuid.uuid4().hex[:12]
        domain = LEGACY_SAMPLE if sample else LEGACY
        base = self.output / ('samples' if sample else 'candidate-rf433920-v1' if candidate else 'live')
        store_path = base / run_id / 'sample.sqlite3' if sample else base / 'learner.sqlite3'
        self.bridge = LegacySketchBridge(store_path, parameters, wall=self.utc, domain=domain)
        self.initial_updates = len(self.bridge.learner.records)
        self.session = self.bridge.start_session(base / 'sessions', scenario, run_id)
        self.folder = self.session.folder
        if supervised or candidate:
            self.session.line_observer = self._observe_switch_line
        metadata = json.loads(self.session.metadata_path.read_text(encoding='utf-8'))
        metadata.update(command_writes=False if not reader or not reader.status_approved else 'OPTIONAL_RX_STATUS_ONLY',
                        status_query_authorized=bool(reader and reader.status_approved))
        if supervised:
            metadata.update(command_writes='SIMULATED_ONLY' if sample else 'ONE_APPROVED_SET_AND_STATUS',
                            supervised_target=supervised.target, rf_control=not sample,
                            automatic_radio_control=False)
        if candidate:
            metadata.update(firmware_profile=PROFILE, command_writes='SIMULATED_ONLY' if sample else 'APPROVED_CANDIDATE_STATUS_ARM_DISARM',
                            tx_firmware_source='Firmware/WirelessConfig_RF_Candidate_1/TX/Transmitter_RF_Candidate/Transmitter_RF_Candidate.ino',
                            rx_firmware_source='Firmware/WirelessConfig_RF_Candidate_1/RX/Receiver_RF_Candidate/Receiver_RF_Candidate.ino',
                            rf_control=not sample, profile_attestation=False)
        self.session.metadata_path.write_text(encoded(metadata) + '\n', encoding='utf-8')
        self.chunks = (self.folder / 'serial_chunks.jsonl').open('x', encoding='utf-8')
        self.windows = (self.folder / 'windows.jsonl').open('x', encoding='utf-8')
        sources = ['Application/Final/legacy_adapter.py', 'Application/Final/legacy_live.py',
                   'Application/Final/legacy_serial.py', 'Application/Final/learning.py',
                   'Application/Final/legacy_switch.py',
                   'Application/Final/store.py', 'Application/Shadow/receiver_parser.py',
                   'Firmware/Known_Working_20261016/RX/Receiver_WirelessConfig/Receiver_WirelessConfig.ino',
                   'Firmware/Known_Working_20261016/TX/Transmitter_WirelessConfig/Transmitter_WirelessConfig.ino']
        if candidate:
            sources.append('Application/Final/candidate_serial.py')
            for role, name in [('TX', 'Transmitter'), ('RX', 'Receiver')]:
                base_source = f'Firmware/WirelessConfig_RF_Candidate_1/{role}/{name}_RF_Candidate/'
                sources += [base_source + name + '_RF_Candidate.ino', base_source + 'CandidateRadio.h']
        hashes = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in sources}
        from importlib.metadata import version
        manifest = dict(schema='legacy-live-run-1', domain=domain, scenario=scenario,
                        python=platform.python_version(), pyserial=version('pyserial'),
                        model=MODEL_VERSION, parameters=asdict(self.bridge.learner.p),
                        selected_ports=reader.ports if reader else {}, usb_metadata=identities or {},
                        baud=115200, framing='8N1', maximum_seconds=seconds,
                        radio_control=bool((supervised or candidate) and not sample), automatic_radio_control=False,
                        status_query_authorized=bool(reader and reader.status_approved),
                        clock='UTC anchored once to time.monotonic; timestamps are host receipt times',
                        host_utc_anchor=self.epoch, monotonic_anchor=self.monotonic_epoch,
                        source_sha256=hashes, synthetic_sample=sample)
        manifest['firmware_profile'] = PROFILE if candidate else 'ORIGINAL_WIRELESSCONFIG'
        manifest['candidate_activation_authorized'] = bool(candidate and not sample)
        manifest['supervised_switch'] = supervised.snapshot() if supervised else None
        (self.folder / 'run.json').write_text(encoded(manifest) + '\n', encoding='utf-8')

    def utc(self):
        return self.epoch + time.monotonic() - self.monotonic_epoch

    def event(self, kind, **fields):
        row = dict(host_utc=self.utc(), event=kind, **fields)
        self.events.append(row)
        self.bridge.store.audit(row)

    def ingest(self, side, raw, mono=None):
        mono = time.monotonic() if mono is None else mono
        stamp = self.epoch + mono - self.monotonic_epoch
        with self.lock:
            self.chunks.write(encoded(dict(side=side, host_utc=stamp,
                                           monotonic_s=mono-self.monotonic_epoch, raw_hex=raw.hex())) + '\n')
            self.chunks.flush()
            self.byte_counts[side] += len(raw)
            self.last_byte_time[side] = stamp
            self.session.feed_chunk(side, raw, stamp)
            if self.session.faults:
                raise ValueError('; '.join(self.session.faults[-3:]))
            if self.supervised and self.supervised.state == 'RECOVERY_REQUIRED':
                raise SwitchFailure(self.supervised.reason + '. ' + self.supervised.recovery)

    def _observe_switch_line(self, side, raw, timestamp):
        try:
            if self.candidate and not self.sample:
                self.reader.observe_candidate(side, raw)
            if self.supervised:
                self.supervised.observe(side, raw, timestamp)
        except SwitchFailure:
            pass  # Finish journalling this bounded chunk; ingest then stops the run.

    def _retain_boundary(self, reason):
        row = self.session.censor_unsealed(reason)
        row['closed_utc'] = self.utc()
        self.outcomes.append(row)
        self.windows.write(encoded(row) + '\n')
        self.windows.flush()
        self.event('SUPERVISED_TRANSITION_CENSORED', **row)

    def switch_readiness(self):
        if not self.supervised or self.done.is_set() or self.stop_event.is_set():
            return False, 'No active supervised switch authorization'
        remaining = self.seconds - (self.utc()-self.epoch) if self.sample else (
            self.reader.deadline-self.reader.clock() if self.reader.deadline is not None and not self.reader.finished else 0)
        return self.supervised.ready(self.session, self.utc(), remaining)

    def request_switch(self):
        with self.lock:
            ready, reason = self.switch_readiness()
            if not ready:
                raise PermissionError(reason)
            remaining = self.seconds-(self.utc()-self.epoch) if self.sample else self.reader.deadline-self.reader.clock()
            self.supervised.request(self.session, self.utc(), remaining)
            self.event('OPERATOR_REQUESTED_ONE_SWITCH', target=self.supervised.target,
                       recommendation=self.bridge.recommendation(self.supervised.source, self.scenario))

    def _switch_tick(self):
        if not self.supervised:
            return
        sw = self.supervised
        with self.lock:
            if self.stop_event.is_set():
                sw.requested = False
                if sw.state == 'VERIFYING':
                    sw.fail('Operator stopped collection during verification')
                return
            if sw.requested and sw.sent_at is None:
                remaining = self.seconds-(self.utc()-self.epoch) if self.sample else self.reader.deadline-self.reader.clock()
                good, reason = sw.ready(self.session, self.utc(), remaining)
                if not good:
                    sw.requested = False
                    self.event('SWITCH_REQUEST_REJECTED_BEFORE_WRITE', reason=reason)
                    return
                self.event('ONE_SET_ATTEMPT', target=sw.target, simulated=self.sample)
                mode = 'SIMULATED' if self.sample else 'SUPERVISED'
                print(f'{mode} SET #{sw.target}: {sw.verify_seconds}-second verification limit. On alarm: {sw.recovery}', flush=True)
                writer = (lambda target: None) if self.sample else self.reader.set_config_once
                sw.begin(self.session, self.utc(), remaining, writer)
                self._retain_boundary('UNSEALED_SOURCE_TAIL_BEFORE_SUPERVISED_SWITCH')
                self.phase = 'SIMULATED SWITCH VERIFYING' if self.sample else 'SUPERVISED SWITCH VERIFYING'
            if sw.state == 'VERIFYING':
                query = (lambda: None) if self.sample else self.reader.verify_switch_status_once
                before = sw.status_requested_at
                verified = sw.tick(self.session, self.utc(), query)
                if before is None and sw.status_requested_at is not None:
                    self.event('POST_SWITCH_STATUS_ONCE', simulated=self.sample)
                if verified:
                    self._retain_boundary('SUPERVISED_SWITCH_VERIFICATION_PACKETS')
                    self.event('SUPERVISED_SWITCH_VERIFIED', evidence=sw.snapshot())
                    self.phase = 'OFFLINE SAMPLE' if self.sample else 'LIVE — SWITCH VERIFIED; OBSERVE ONLY'
            elif sw.state == 'VERIFIED' and (self.session._rx_config_at(self.utc()) != sw.target or
                    self.session.tx.attempts and self.session.tx.attempts[-1].config_id != sw.target):
                sw.fail('Configuration changed after verified target')

    def seal_ready(self):
        with self.lock:
            if self.supervised and self.supervised.sent_at is not None and self.supervised.state != 'VERIFIED':
                self.wait_reason = 'SUPERVISED_TRANSITION_NOT_VERIFIED'
                return
            while True:
                before = self.session.cursor
                result = self.session.seal_window(self.utc())
                if not result['valid']:
                    self.wait_reason = result['reason']
                    if result['reason'] in TERMINAL_WINDOW_REASONS:
                        result = self.session.discard_window(result['reason'])
                    else:
                        break
                if self.session.cursor == before:
                    raise RuntimeError('Window did not advance; stopped to prevent duplicate updates')
                result['closed_utc'] = self.utc()
                self.outcomes.append(result)
                self.windows.write(encoded(result) + '\n')
                self.windows.flush()
                self.event('WINDOW_LEARNED' if result.get('learning_update') else 'WINDOW_RETAINED',
                           valid=result['valid'], reason=result.get('reason'),
                           attempts=result.get('attempts'), received=result.get('received'))

    def start(self):
        if self.thread is not None:
            raise PermissionError('One run only; launch again for a separately authorized session')
        self.thread = threading.Thread(target=self.run, name='legacy-collector', daemon=True)
        self.thread.start()

    def sample_stream(self):
        # Deliberately synthetic serial chunks. No serial imports, enumeration, or handles.
        self.ingest('RX', b'LoRa GPS Receiver Starting...\r\nCONFIG_STATUS,1,7,125,5,10\r\n')
        self.ingest('TX', b'\xffstartup-tail\r\n' + b'-' * 1349 + b'\r\n'
                    b'Bandwidth: 125 kHz\r\nPacket sent successfully.\r\n')
        config = 1
        limit = 222 if self.supervised else 182
        for number in range(101, limit):
            if self.stop_event.wait(.075) or time.monotonic() - self.monotonic_epoch >= self.seconds:
                break
            sf = by_id(config).sf
            lines = (f'\r\nSending Packet: {number}\r\nSF: {sf}\r\nBandwidth: 125 kHz\r\n'
                     'Coding Rate: 4/5\r\nTX Power: 10 dBm\r\nGPS Status: NO FIX\r\n')
            self.ingest('TX', lines.encode())
            if number not in {101, 117, 139, 140, 159}:
                snr = (34 + number % 7) / 4
                data = f'DATA,{number},{sf},125,5,10,0,NA,NA,0,{-57-number%6},{snr:.2f}\r\n'.encode()
                self.ingest('RX', data[:17])
                self.ingest('RX', data[17:])
            self.ingest('TX', b'Packet sent successfully.\r\n')
            self._switch_tick()
            self.seal_ready()
            if self.supervised and self.supervised.sent_at is None and self.bridge.dwell_windows >= 4:
                self.request_switch()  # Explicitly synthetic demonstration, never a live auto-request.
                self._switch_tick()
                config = self.supervised.target
                sf = by_id(config).sf
                self.ingest('RX', f'CONFIG_QUEUED,{config},{sf},125,5,10\nCONFIG_SENT,1\n'.encode())
                self.ingest('TX', f'Configuration request received: CFG,1,{sf},125,5,10\nSF={sf} BW=125 CR=4/5 P=10 dBm\n'.encode())
                self.ingest('RX', f'CONFIG_SYNCED,{config},{sf},125,5,10\n'.encode())
                self._switch_tick()
                self.ingest('RX', f'CONFIG_STATUS,{config},{sf},125,5,10\n'.encode())

    def run(self):
        try:
            with self.lock:
                self.phase = 'OFFLINE SAMPLE' if self.sample else 'OPENING SELECTED PORTS'
                self.event('STARTING', sample=self.sample)
            if self.sample:
                self.sample_stream()
            else:
                if self.reader is None:
                    raise PermissionError('Explicit serial reader and live approval required')
                self.reader.open()
                with self.lock:
                    self.phase = 'LIVE CANDIDATE — VERIFYING PROFILE / BOUNDED ARM' if self.candidate else 'LIVE — OBSERVE ONLY'
                    self.event('PORTS_OPENED_ONCE', ports=self.reader.ports)
                while not self.stop_event.is_set() and not self.reader.finished:
                    chunks, drained = self.reader.read_available()
                    for side, raw, mono in chunks:
                        self.ingest(side, raw, mono)
                    if drained:
                        if self.candidate:
                            with self.lock:
                                if not self.stop_event.is_set():
                                    self.reader.service_candidate()
                                    if self.reader.arm_acks == {'RX', 'TX'} and self.phase == 'LIVE CANDIDATE — VERIFYING PROFILE / BOUNDED ARM':
                                        self.phase = 'LIVE CANDIDATE — RF LEASE ACTIVE' 
                        self._switch_tick()
                        self.seal_ready()
                    elif self.supervised and self.supervised.state == 'VERIFYING' and self.utc() >= self.supervised.deadline:
                        self.supervised.fail('Verification deadline reached while serial data was not drained')
                    if (self.reader.status_approved and not self.reader.status_attempted
                            and not self.reader.finished and not self.session.rx_config_events
                            and self.session.rx_records and time.monotonic() - self.reader.started >= 2):
                        self.reader.query_status_once()
                        with self.lock:
                            self.event('SEPARATELY_AUTHORIZED_STATUS_QUERY', port=self.reader.ports['RX'], bytes=7)
                    self.stop_event.wait(.02)
            with self.lock:
                if self.supervised and self.supervised.state == 'VERIFYING':
                    self.supervised.fail('Collection stopped before switch verification')
                self.phase = 'STOPPED' if self.stop_event.is_set() else 'COMPLETE'
        except Exception as error:
            with self.lock:
                if self.supervised and self.supervised.sent_at is not None:
                    self.supervised.abort(str(error))
                    print(self.supervised.recovery, flush=True)
                self.phase, self.error = 'STOPPED ON ERROR', f'{type(error).__name__}: {error}'
                self.event('ERROR_NO_RETRY', detail=self.error)
        finally:
            if self.reader:
                try:
                    self.reader.close()
                except Exception as error:
                    with self.lock:
                        self.phase = 'CLOSE ERROR'
                        self.error = (self.error or '') + f'; {error}'
            with self.lock:
                try:
                    self.finished_utc = self.utc()
                    self.session.close()
                    self.chunks.close()
                    self.windows.close()
                    self.event('CLOSED', serial_writes=self.reader.serial_writes if self.reader else 0,
                               unsealed_tx_completions=len(self.session.tx.attempts)-self.session.cursor,
                               protocol_faults=self.session.faults)
                    if self.candidate and self.reader:
                        (self.folder/'candidate.json').write_text(encoded(self.reader.candidate_snapshot()) + '\n', encoding='utf-8')
                    if self.supervised:
                        (self.folder/'switch.json').write_text(encoded(self.supervised.snapshot()) + '\n', encoding='utf-8')
                    self.bridge.store.checkpoint(self.folder / 'checkpoints')
                    state = self.snapshot()
                    (self.folder / 'result.json').write_text(encoded(state) + '\n', encoding='utf-8')
                    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                              for p in self.folder.iterdir() if p.is_file()}
                    (self.folder / 'sha256.json').write_text(encoded(hashes) + '\n', encoding='utf-8')
                except Exception as error:
                    self.phase, self.error = 'EVIDENCE SAVE ERROR', f'{type(error).__name__}: {error}'
                finally:
                    self.done.set()
            print('COLLECTION CLOSED | ' + self.phase + ' | ' + str(self.folder), flush=True)

    def snapshot(self):
        with self.lock:
            s = self.session
            latest = s.rx_records[-1] if s.rx_records else None
            tx_config = s.tx.attempts[-1].config_id if s.tx.attempts else None
            rx_config = s._rx_config_at(self.utc())
            accepted = [o for o in self.outcomes if o['valid']]
            n = sum(o['attempts'] for o in accepted)
            received = sum(o['received'] for o in accepted)
            interval = wilson(received, n) if n else (None, None)
            recommendation = self.bridge.recommendation(tx_config, self.scenario)
            current_rows = [o for o in accepted if o.get('config_id') == tx_config]
            cn = sum(o['attempts'] for o in current_rows)
            cr = sum(o['received'] for o in current_rows)
            proxy = cost(tx_config, received_fraction=cr/cn)['value'] if tx_config and cn and cr else None
            payload_airtime = (cost(latest['config_id'], payload_bytes=latest['reported_payload_bytes'])['packet_airtime_ms']
                               if latest else None)
            actual_cost = (payload_airtime/(cr/cn) if payload_airtime is not None and cn and cr
                           and latest['config_id'] == tx_config else None)
            if rx_config is None:
                status_note = ('RX CONFIG_STATUS has not been observed, or its state is uncertain. '
                               'Metrics continue; affected windows cannot train the learner. '
                               'STATUS is a non-mutating query but writes 7 serial bytes and needs separate approval.')
            else:
                status_note = 'RX settings are reported by the sketch; no register readback or authenticated identity.'
            now = self.finished_utc or self.utc()
            return dict(domain=self.bridge.domain, sample=self.sample, phase=self.phase, error=self.error,
                        scenario=self.scenario, elapsed_seconds=max(0, now-self.epoch), limit_seconds=self.seconds,
                        ports=self.reader.ports if self.reader else {'RX': 'OFFLINE SAMPLE', 'TX': 'OFFLINE SAMPLE'},
                        session_id=s.session_id, folder=str(self.folder), store=str(self.bridge.store.path),
                        serial_writes=self.reader.serial_writes if self.reader else 0,
                        serial_opens=self.reader.opens if self.reader else {'RX': 0, 'TX': 0},
                        serial_closes=self.reader.closes if self.reader else {'RX': 0, 'TX': 0},
                        radio_control=bool((self.supervised or self.candidate) and not self.sample), automatic_radio_control=False,
                        byte_counts=dict(self.byte_counts),
                        candidate_profile=PROFILE if self.candidate else None,
                        candidate_state=self.reader.candidate_snapshot() if self.candidate and self.reader else None,
                        supervised_switch=self.supervised.snapshot() if self.supervised else None,
                        switch_ready=self.switch_readiness()[0], switch_ready_reason=self.switch_readiness()[1],
                        dwell_windows=self.bridge.dwell_windows,
                        tx_completed=len(s.tx.attempts), tx_in_progress=s.tx.pending is not None,
                        tx_startup_unattributed_completions=s.tx.startup_unattributed_completions,
                        tx_startup_unattributed_fields=s.tx.startup_unattributed_fields,
                        tx_startup_fragments=s.tx.startup_fragments,
                        tx_startup_other_lines=s.tx.startup_other_lines,
                        tx_nonpacket_lines=s.tx.nonpacket_lines,
                        rx_lines=len(s.rx_records), rx_unique_ids=len(s.rx),
                        duplicate_rx_lines=sum(len(rows)-1 for rows in s.rx.values()),
                        pending_tx=len(s.tx.attempts)-s.cursor,
                        withheld_attempts=sum(o.get('attempts', 0) for o in self.outcomes if not o['valid']),
                        closed_windows=len(accepted), closed_attempts=n, closed_received=received,
                        observed_delivery_fraction=received/n if n else None, wilson_95=list(interval),
                        reliability_note='Descriptive matched serial observations. Correlation, censoring and unobserved serial loss limit inference; not final hardware qualification.',
                        tx_reported_config=tx_config, rx_status_config=rx_config,
                        rx_payload_reported_config=latest['config_id'] if latest else None,
                        status_note=status_note, wait_reason=self.wait_reason,
                        rssi_dbm=latest['rssi_dbm'] if latest else None,
                        snr_db=latest['snr_db'] if latest else None,
                        packet_id=latest['packet_id'] if latest else None,
                        seconds_since_rx=max(0, now-latest['timestamp']) if latest else None,
                        estimated_payload_bytes=latest['reported_payload_bytes'] if latest else None,
                        estimated_packet_airtime_ms=payload_airtime,
                        estimated_delivery_airtime_ms=actual_cost,
                        learner_standard_108_byte_delivery_proxy_ms=proxy,
                        cost_note='Theoretical airtime only. Learner retains its standard 108-byte proxy; displayed packet estimate uses reconstructed legacy payload length. No measured joules.',
                        ldro_uncertain=bool(latest and by_id(latest['config_id']).ldro_review_required),
                        model=MODEL_VERSION, parameters=asdict(self.bridge.learner.p),
                        persistent_updates=len(self.bridge.learner.records),
                        session_updates=len(self.bridge.learner.records)-self.initial_updates,
                        recommendation=recommendation, faults=list(s.faults),
                        recent_windows=[{k: o.get(k) for k in ('valid', 'attempts', 'received', 'config_id', 'reason', 'closed_utc', 'learning_update')}
                                        for o in self.outcomes[-12:]],
                        events=self.events[-12:])

    def stop(self):
        with self.lock:
            self.stop_event.set()
            if self.supervised and self.supervised.sent_at is None:
                self.supervised.requested = False

    def close(self):
        self.stop()
        if self.thread:
            self.thread.join(timeout=3)
            if self.thread.is_alive():
                raise RuntimeError('Collector has not closed; do not start another session')
        else:
            self.session.close()
            self.chunks.close()
            self.windows.close()
        self.bridge.close()


def make_server(app, port=0):
    token = secrets.token_urlsafe(32)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, code, body, content_type='application/json'):
            self.send_response(code)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            self.wfile.write(body)

        def authorized(self):
            return self.headers.get('Host') == f'127.0.0.1:{self.server.server_port}'

        def do_GET(self):
            if not self.authorized():
                return self.reply(403, b'{}')
            if self.path == '/':
                html = (Path(__file__).parent/'static'/'legacy_live.html').read_text(encoding='utf-8')
                return self.reply(200, html.replace('__SESSION_TOKEN__', token).encode(), 'text/html; charset=utf-8')
            if self.path == '/state':
                return self.reply(200, encoded(app.snapshot()).encode())
            return self.reply(404, b'{}')

        def do_POST(self):
            origin = self.headers.get('Origin')
            if (not self.authorized() or self.headers.get('X-Session-Token') != token
                    or origin not in (None, f'http://127.0.0.1:{self.server.server_port}')):
                return self.reply(403, b'{}')
            if self.path == '/switch-once':
                try:
                    app.request_switch()
                except PermissionError as error:
                    return self.reply(409, encoded({'message': str(error)}).encode())
                return self.reply(202, b'{"message":"One request queued for revalidation by collector; no automatic retry."}')
            if self.path != '/stop':
                return self.reply(404, b'{}')
            app.stop()
            return self.reply(200, b'{"message":"Closing both serial handles; no radio commands."}')
    return ThreadingHTTPServer(('127.0.0.1', port), Handler)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--sample', action='store_true', help='Offline sample; never enumerate or open serial devices')
    mode.add_argument('--live', action='store_true')
    parser.add_argument('--rx', help='Physically confirmed receiver COM port')
    parser.add_argument('--tx', help='Physically confirmed transmitter COM port')
    parser.add_argument('--seconds', type=int, default=120)
    parser.add_argument('--scenario', default='UNLABELLED')
    parser.add_argument('--approve-read-only', action='store_true', help='Use only AFTER explicit approval for both named ports, duration and incidental reset risk')
    parser.add_argument('--status-once', action='store_true', help='Optional 7-byte RX STATUS query; needs separate authorization')
    parser.add_argument('--approve-status-once', action='store_true', help='Use only AFTER separate approval for one RX STATUS write')
    parser.add_argument('--candidate-profile', action='store_true', help='RF433920_V1 only; separate paired STATUS/ARM/DISARM approval, bounded RF lease and isolated live store')
    parser.add_argument('--supervised-target', type=int, choices=(1, 25), help='One separately approved SET, triggered by operator in dashboard; default disabled')
    parser.add_argument('--switch-policy', choices=('comparison', 'learner'), default='comparison')
    parser.add_argument('--data-period-seconds', type=int, default=2, help='Expected installed TX interval; affects watchdog only, NEVER writes radio settings')
    parser.add_argument('--rf-basis', default='', help='Actual applicable RF permit/test-arrangement reference; faculty project permission alone is insufficient')
    parser.add_argument('--recovery-ready', action='store_true', help='Operator is present and able to remove RX then TX power on any alarm')
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--exit-after-run', action='store_true')
    parser.add_argument('--http-port', type=int, default=0)
    parser.add_argument('--output', default=str(ROOT/'Runtime'/'LegacyLive'))
    args = parser.parse_args(argv)
    if not 1 <= args.seconds <= 1800:
        parser.error('Duration must be 1..1800 seconds')
    if not 0 <= args.http_port <= 65535:
        parser.error('Invalid loopback HTTP port')
    if not args.sample and not args.live:
        choice = input('1 = live serial observation | 2 = offline sample (no hardware) [2]: ').strip()
        if choice not in ('', '1', '2'):
            parser.error('Choose 1 or 2')
        args.sample, args.live = choice != '1', choice == '1'
    if args.sample and (args.rx or args.tx or args.approve_read_only or args.status_once or args.approve_status_once):
        parser.error('Offline sample cannot accept hardware ports or authority')
    if args.approve_status_once and not args.status_once:
        parser.error('--approve-status-once also requires --status-once')
    if args.candidate_profile:
        args.data_period_seconds = 12
        if args.status_once or args.approve_status_once:
            parser.error('Candidate approval includes initial STATUS on BOTH boards; omit --status-once')
        if args.seconds < 60:
            parser.error('Candidate mode needs at least 60 seconds')
        if not args.sample and (not args.rf_basis.strip() or not args.recovery_ready):
            parser.error('Candidate RF conditions and explicit activation approval required before opening ports')
    if args.supervised_target is not None:
        if not 2 <= args.data_period_seconds <= 30:
            parser.error('Expected data period must be 2..30 seconds')
        minimum = max(300, 122*args.data_period_seconds + max(20,10+3*args.data_period_seconds) + 30)
        if args.seconds < minimum:
            parser.error(f'Supervised demonstration needs at least --seconds {minimum} for the expected interval')
        if args.sample and (args.supervised_target != 25 or args.switch_policy != 'comparison'):
            parser.error('The offline switch sample demonstrates comparison from #1 to #25 only')
        if not args.sample and (not args.rf_basis.strip() or not args.recovery_ready):
            parser.error('RF scope must match the installed profile. Supply an actual verified RF basis and manual power-cut readiness BEFORE opening devices')
    elif not args.candidate_profile and (args.rf_basis or args.recovery_ready or args.switch_policy != 'comparison'):
        parser.error('Switch options require an explicitly selected supervised target')
    if args.sample and (args.rf_basis or args.recovery_ready):
        parser.error('Offline sample cannot accept hardware authority')
    reader, selected = None, {}
    supervised = SupervisedSwitch(25, sample=True, data_period_seconds=args.data_period_seconds, candidate=args.candidate_profile) if args.sample and args.supervised_target else None
    if not args.sample:
        inventory = port_inventory()
        for p in inventory:
            print(f"{p['port']}: {p['description']} | USB serial={p['serial_number']} | location={p['location']}")
        try:
            rx = port_name(args.rx or input('Receiver COM port (physically verified): '))
            tx = port_name(args.tx or input('Transmitter COM port (physically verified): '))
        except ValueError as error:
            parser.error(str(error))
        if rx == tx:
            parser.error('RX and TX cannot use the same port')
        by_port = {p['port']: p for p in inventory}
        if rx not in by_port or tx not in by_port:
            parser.error('Both explicitly selected ports must be currently present')
        selected = {'RX': by_port[rx], 'TX': by_port[tx]}
        print(f'Proposed: RX {rx} + TX {tx}, 115200 8N1, one open each, {args.seconds} seconds, no retries.')
        print('Close Arduino Serial Monitor/Plotter for both ports. Verify both antennas and wiring.')
        print('No reset is commanded. Opening/closing a USB serial port can still pulse reset; existing sketches may restart.')
        if not args.approve_read_only:
            phrase = f'READ RX {rx} TX {tx} {args.seconds} SECONDS'
            if input(f'Type "{phrase}" to authorize this operation and accept that reset risk: ').strip() != phrase:
                parser.error('Live operation not approved; no ports opened')
        if args.status_once and not args.approve_status_once:
            phrase = f'STATUS RX {rx} ONCE'
            print('STATUS is a non-mutating query but sends 7 bytes to RX. This is additional serial-write authority.')
            if input(f'If separately authorized, type "{phrase}": ').strip() != phrase:
                parser.error('STATUS not approved; no ports opened')
        if args.candidate_profile:
            print('Candidate scope: one STATUS, one bounded ARM lease and at most one safety DISARM on EACH board. This enables RF DATA; it is not read-only.')
            phrase = f'ARM CANDIDATE RX {rx} TX {tx} {args.seconds} SECONDS WITH DISARM'
            if input(f'Only after RF verification and specific authorization, type "{phrase}": ').strip() != phrase:
                parser.error('Candidate activation not approved; no ports opened')
        if args.supervised_target is not None:
            print('Additional proposed operation: one RX SET to the selected target and one post-switch STATUS.')
            print('Candidate: 433.920 MHz, bounded 10 dBm data/control; verified ERP and equipment conditions required.' if args.candidate_profile else 'Legacy RF: 433.000 MHz, 17 dBm controls; RF basis must cover this scope.')
            print('Candidate: one bounded transaction; Stop attempts DISARM on both boards. Remove power if uncertain.' if args.candidate_profile else 'Legacy RX may retry RF after host stops; remove RX then TX power on error.')
            phrase = f'SWITCH RX {rx} TX {tx} TO {args.supervised_target} ONCE WITH MANUAL RECOVERY'
            if input(f'Only after specific approval and RF clearance, type "{phrase}": ').strip() != phrase:
                parser.error('Switch not approved; no ports opened')
            supervised = SupervisedSwitch(args.supervised_target, approved=True, rf_basis=args.rf_basis,
                                           recovery_ready=args.recovery_ready, policy=args.switch_policy,
                                           data_period_seconds=args.data_period_seconds, candidate=args.candidate_profile)
        reader_class = CandidateSerialReader if args.candidate_profile else SerialPairReader
        reader_options = {'candidate_approved': True} if args.candidate_profile else {}
        reader = reader_class(rx, tx, args.seconds, approved=True, status_approved=args.status_once,
                                  switch_target=args.supervised_target, switch_approved=supervised is not None,
                                  rf_basis=args.rf_basis, recovery_ready=args.recovery_ready,
                                  identity_check=lambda: verify_selected({'RX': rx, 'TX': tx}, selected), **reader_options)
    settings = json.loads((ROOT/'Configuration'/'final_settings.json').read_text())
    app = LiveApplication(args.output, sample=args.sample, scenario=args.scenario, seconds=args.seconds,
                          reader=reader, identities=selected, parameters=Parameters(**settings), supervised=supervised, candidate=args.candidate_profile)
    server = None
    try:
        server = make_server(app, args.http_port)
        thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .1}, daemon=True)
        thread.start()
        url = f'http://127.0.0.1:{server.server_port}/'
        print(f'DASHBOARD {url} | {app.bridge.domain}', flush=True)
        print(f'EVIDENCE {app.folder}', flush=True)
        app.start()
        if not args.no_browser:
            webbrowser.open(url)
        if args.exit_after_run:
            app.done.wait()
        else:
            print('Dashboard remains available after collection. Ctrl+C exits. Candidate Stop attempts one DISARM per armed board before closing; legacy Stop closes serial.', flush=True)
            while True:
                time.sleep(.3)
    except KeyboardInterrupt:
        print('Closing collector and dashboard.', flush=True)
    finally:
        app.close()
        if server:
            server.shutdown()
            server.server_close()
    if app.error:
        print(app.error, flush=True)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
