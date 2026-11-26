"""Reproducible offline publication. Prior files are verified, never repaired."""
import argparse,csv,io,json,re
from pathlib import Path
from . import VERSION,DOMAIN,LABEL
from .events import canonical,digest,schema_documents
from .forensics import analyze,source_findings,sha,CAPTURES
from .fixtures import cases
from .ledger import account,validity_rules
from .demo import render_demo
from Application.Learning.q_persistence import atomic_versioned
from Application.Shadow.guards import offline_guard

ROOT=Path(__file__).resolve().parents[2]


def preservation(root=ROOT):
    root=Path(root);baseline=json.loads((root/'Documentation/Phase8C_Baseline_Manifest.json').read_text())
    checked={}
    for rel,h in baseline['files'].items():
        target=('Documentation/History/Phase8B_Live_Before_Phase8C/'+rel) if rel in baseline['living'] else rel
        if sha((root/target).read_bytes())!=h:raise ValueError('Preservation failed: '+rel)
        checked[target]=h
    return dict(status='PASS',protected_files=len(baseline['files'])-len(baseline['living']),
        archived_living_files=len(baseline['living']),baseline_sha256=sha((root/'Documentation/Phase8C_Baseline_Manifest.json').read_bytes()),
        checked_sha256=checked,canonical_catalog_entries=72,original_dataset_rows=1752,quarantined_runs_retained=7,
        previous_source_tests_firmware_models_results_unchanged=True)


def sources(root=ROOT):
    root=Path(root)
    paths=[p for folder in ['Application/Accounting','Tests/Phase8C'] for p in (root/folder).glob('*.py')]
    paths += [root/p for p in ['Configuration/phase8c.json','Tools/Diagnostics/run_phase8c_tests.py','Run_Phase8C_Accounting_Demo.bat']]
    return {p.relative_to(root).as_posix():sha(p.read_bytes()) for p in sorted(paths)}


def table(headers,rows):
    return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |']+
        ['| '+' | '.join(str(x).replace('|','\\|').replace('\n',' ') for x in row)+' |' for row in rows])+'\n'


def documents(build,analyses,findings,fixtures,test_report,helper,preserved):
    earlier,later=analyses['earlier'],analyses['live_8b1']
    artifact='Results/Phase8C/'+build+'/'
    serial=f'''# Phase 8C — serial anomaly investigation

Status: offline investigation PASS; physical root cause UNRESOLVED. Build `{build}`.

## Correction to the earlier summary

**Neither capture contains a standalone literal `125` line.** The later capture contains 13,197 complete lines beginning with `125,`. Parser 8B.1 reports the first comma-delimited token in its unsupported-message text. The old report counted this error bucket as if it were a complete literal line. This derived correction leaves the old report, raw bytes and parser semantics unchanged.

Of those 13,197 lines, 12,686 are exactly `125,5,10,0,NA,NA,0,-46,9.75`; 432 are exactly `125,5,10,0,NA,NA125,5,10,0,NA,NA,0,-46,9.75`; the other 79 are variations. These resemble the bandwidth-through-SNR suffix of receiver CSV. They lack the DATA prefix, packet ID and SF and remain rejected. No synthetic packet is reconstructed from them.

## Preserved evidence

{table(['Capture','Bytes','Lines','Read journal entries','Complete DATA','Packet IDs','RSSI mean dBm','SNR mean dB'],[[n,r['byte_count'],r['line_count'],r['read_count'],15,f"{r['metrics']['packet_ids'][0]}–{r['metrics']['packet_ids'][-1]}",f"{r['metrics']['mean_rssi_dbm']:.6f}",f"{r['metrics']['mean_snr_db']:.6f}"] for n,r in analyses.items()])}
Both streams reconstruct byte-for-byte by concatenating their timestamped journal `raw_hex` fields. The later 925 journal outcomes include a final close record; its audit recorded 924 read calls and 90 timeouts. A timeout is not an RF-loss observation.

{table(['Capture','Raw SHA-256','Location'],[[n,'`'+r['sha256']+'`',r['source_directory']] for n,r in analyses.items()])}
All byte offsets below are zero-based `[start,end)`. Host timestamps mark read completion, not UART generation or reception at the antenna.

## Full line census

{table(['Class','Earlier','Later'],[[c,earlier['line_classes'].get(c,0),later['line_classes'].get(c,0)] for c in sorted(set(earlier['line_classes'])|set(later['line_classes']))])}
Earlier ignored empty/separator total: 1,367; unsupported nonempty: 298. Later ignored total: 13,315; unsupported nonempty: 13,464. Neither has an unterminated final record. A partial diagnostic *content* fragment may still be line-terminated. Full line-frequency and byte/character-frequency tables are in `serial_capture_analysis.json`; JSON preserves all observed variants without flooding this report.

## Timing, boundaries and examples

The later CSV suffix burst occupies byte range `[0,417702)` and host elapsed 0.000447–1.473620 s. It is followed by repeated packet headings and partial diagnostic headers. The first complete DATA begins at byte 418741, elapsed 1.7382695 s. About {100*later['bytes_before_first_data']/later['byte_count']:.2f}% of its bytes precede that first complete reception. The suffix burst disappears after startup in this saved interval; it is not sustained across the full 30 seconds.

Earlier `--- TRA====` fragments: 44, between bytes 2634 and 4023, elapsed 0.0675792–0.0722509 s. Later: 23, between 417721 and 418438, elapsed 1.473620–1.7382695 s. Both patterns cluster before the first complete DATA, but only the later capture contains the huge CSV-tail burst. Each capture has 23 classified fragments within 1024 bytes of a DATA start; zero earlier and five later fragments complete in host reads within 100 ms of DATA. These are host-delivery proximity observations, not proof of causal radio timing.

{table(['Capture/class','Content start:end','Exact content','Completing host read / elapsed s'],[[n+'/'+c,str(e['start_byte'])+':'+str(e['content_end_byte']),'`'+e['text']+'`',str(e['last_read'])+' / '+format(e['elapsed_s'],'.7f')] for n,r in analyses.items() for c in ['CSV_TAIL_STARTING_125','PACKET_HEADING','PARTIAL_DIAGNOSTIC_HEADER','ACCEPTED_DATA'] if c in r['examples'] for e in r['examples'][c][:1]])}
The first reported packet heading repeats 45 times for ID 1283 and 24 times for ID 1950. Later IDs have one heading each. These are repetitions concerning the same reported ID; they do not establish distinct RF receptions, attempts or retransmissions. Exactly 15 complete DATA records per capture are retained as reception evidence.

Six earlier lines and 796 later lines cross host read boundaries; zero earlier DATA and one later DATA cross reads. Eighteen later CRLF pairs split across reads. Such fragmentation is normal at the read API and requires carry-over framing. The anomalies already exist in the raw bytes and reconstruct from the journals, so downstream line framing/parser classification did not create them. This does not eliminate upstream capture-code, driver, device or buffer problems. UTC-versus-elapsed disagreement is under 0.001 s in both journals, subject to their host clock precision. The artifact records every read offset, timestamp and per-second count.

## Throughput and logging cost

115200 baud with 8N1 provides at most 11520 data bytes/s (10 wire bits/byte). Earlier host delivery averaged {earlier['host_observed_bytes_per_s']:.3f} bytes/s over {earlier['observed_duration_s']:.9f} s. Later averaged {later['host_observed_bytes_per_s']:.3f} bytes/s over {later['observed_duration_s']:.9f} s, {later['host_bytes_over_nominal_capacity_ratio']:.3f} times nominal capacity. Its bytes would need {later['serial_time_required_at_115200_8n1_s']:.3f} seconds on that UART. Fresh bytes generated exclusively during those 30 seconds cannot explain this under the stated framing/rate alone. Pre-existing buffering or a delivery/duplication fault is possible; actual UART rate, buffer history and device output were not independently measured.

As arithmetic only, 100 bytes consume about 8.68 ms and 400 bytes 34.72 ms at this rate, excluding formatting and scheduling. Verbose prints may fill buffers, delay the polling loop and reduce opportunities to process arriving packets; formatting costs CPU time and fragment floods obscure useful diagnostics. None of CPU use, UART overflow, RF loss or firmware latency has been measured here. We cannot turn these risks into observed losses.

## Source and causal findings

{table(['Classification','Finding / limit'],[[c['classification'],c['claim']+' '+c['scope']] for c in findings['claims']])}
Saved receiver source polls `LoRa.parsePacket()`, reads the payload into a String, extracts PKT fields and prints a human diagnostic block followed by comma-by-comma DATA fields. It prints bandwidth in both formats. GPS fields, RSSI and SNR match the observed order. No receive callback or interrupt-driven Serial print path is used by this sketch; no deliberate bare-125 repeat loop was found. Its payload extraction is permissive. The saved LoRa 0.8.0 source contains no Serial print statements. The TX source increments a RAM packet number after `endPacket()`, has no durable attempt ledger and ignores relevant transmit return values. A pre-call message and a success sentence are insufficient for exact eligible attempts or coverage.

Both working legacy sketches are byte-identical to their Stable_Backup copies. Source hash/line references are in `firmware_source_findings.json`. Phase 3 separately compiled original/candidate diagnostic 0.1.1 binaries and recorded verified flashing at that time. Its last accepted hardware state was candidate diagnostic firmware, role OFF/disarmed. A production restoration was documented as NOT EXECUTED. The later legacy DATA format cannot establish a new binary identity or restoration chain. **Exact currently installed TX/RX firmware is UNKNOWN.** No board was inspected in Phase 8C.

## Proposed later changes and unresolved questions

In a separately reviewed firmware phase: replace repetitive diagnostics with one bounded structured event per transition; disable routine human print blocks; rate-limit diagnostics; include boot ID, event sequence, payload identity, checksum, queue-overrun/drop counters and explicit gap events; separate logging from the receive loop without silently dropping evidence; record actual PHY state and firmware/build identity. Establish bounded buffer behavior and durable journals before treating missing RX as loss. A checksum detects corruption; it does not authenticate records or prove emission.

Unresolved: the early-byte production/delivery mechanism, firmware/binary identity, pre-open buffer contents, independent UART generation timing, event completeness, verified TX starts, receiver availability and actual packet-loss rate. No fix to firmware, parser 8B.1 or installed libraries is claimed. The LDRO finding and limited Phase 3 diagnostic correction remain prior evidence, not general production qualification.
'''
    design=f'''# Phase 8C — reliable packet accounting design

Build `{build}`. Proposed protocol `lora-accounting-proposed-1`. **Offline synthetic implementation only; not deployed firmware.**

## Metric and trust boundary

Delivery fraction = unique matched receptions / verified eligible TX attempts over a bounded, covered interval. The proposed denominator is **local-radio-start-confirmed attempts**. It is not scheduled work, merely a function call, or independently observed RF energy. A mode-register write acknowledgement is TX_REQUESTED; qualified readback of TX mode supplies TX_STARTED; a correctly associated TxDone IRQ supplies TX_COMPLETED. Neither SPI readback nor TxDone alone proves antenna emission. Future qualification must establish exactly what those signals mean on this hardware, including stale IRQ clearing and attempt association.

Only a durable complete transition chain and validated coverage permit a numeric interval. All local-start-confirmed attempts remain candidates, including failures after start. Confirmed prestart aborts are excluded; reserved-only, scheduled-only and uncertain transitions are UNKNOWN. Excluding unknown starts from a numeric denominator would bias results, so the affected bounded interval is withheld instead.

The prototype accepts only `{DOMAIN}`. Every fixture and output carries `{LABEL}`. `accounting_pdr` is a synthetic arithmetic result; `verified_physical_pdr` is always null. The schema's true coverage flags are fixture truth assertions, not a mechanism for self-certifying future physical evidence. Physical admission does not exist.

## Event contracts

JSON Schemas in `{artifact}` prohibit extra fields and reject missing fields. Decimal-string uint64 counters avoid JSON/JavaScript precision loss; the runtime also enforces the custom `x-uint64` upper bound. Do not rely on an external JSON Schema implementation to enforce that custom keyword. CRC32 covers canonical JSON excluding `checksum`; it is corruption detection, not cryptographic authenticity. SHA-256 binds complete canonical ledgers and actual payload bytes. Unknown versions are rejected without coercion.

TX fields: protocol/domain, immutable node ID, 128-bit boot/session identity, monotonically ordered event sequence and attempt ID, event type/status, payload packet ID, full canonical config ID/revision/SF/BW/CR/TX-power tuple, payload length/hash, device monotonic microseconds, firmware/build digest, canonical catalog digest and checksum. Packet ID is diagnostic and may repeat across boots; it is never the join key or denominator.

{table(['TX event','Required meaning','Denominator consequence'],[['SCHEDULED / INTENT','Optional plan; may never run','Not eligible'],['ATTEMPT_RESERVED / RESERVED','Durable identity and payload/config reservation committed before action','Not eligible by itself'],['TX_REQUESTED / MODE_TX_WRITE_ACK','Local software/register command acknowledged','Not eligible by itself'],['TX_STARTED / MODE_TX_READBACK','Qualified local-radio state observation tied to reservation','Eligible candidate; disposition and coverage still required'],['TX_COMPLETED / TX_DONE_IRQ','Associated completion indication durably recorded','Keep candidate in denominator'],['TX_FAILED / BEFORE_START','Explicit evidence of cancellation before request/start','Exclude only when chain proves no start'],['TX_FAILED / AFTER_START','Failure after confirmed local start','Keep candidate; do not call it RF channel loss'],['UNKNOWN_AFTER_RESET / OUTCOME_UNCERTAIN','Reservation or transition outcome cannot be reconstructed','Withhold interval, never silently exclude']])}
The minimal prototype's accepted prestart-abort chain is reservation → failure. A failure after a request but before confirmed start remains uncertain and is rejected conservatively. An optional SCHEDULED event may precede a complete chain. Event sequence chronology takes precedence over import order, with immutable attempt metadata across all stages.

RX fields: protocol/domain, firmware/catalog digest, RX node/boot/event identity, sender node/boot/attempt carried in a validated payload, packet ID, payload length/hash, payload-reported config, independently verified receiver config/PHY flag, RSSI, SNR, RX monotonic time, payload/parser validity and checksum. Finite quarter-dB SNR and SX127x-scale signal limits are enforced. Receiver settings and payload-reported TX power are separate assertions; no receiver register proves actual remote power. The receiver config tuple uses the catalog for proposed link identity; matching independently checks receiver SF/BW/CR. A future physical schema should retain explicit configuration provenance and actual register readbacks.

Existing DATA records do not contain these durable identities, transition proofs or coverage fields. Keep parser 8B.1 support for exploratory receptions. Do not backfill absent identity fields or label legacy history physically verified.

## Durable identity and reset strategy

Minimal feasible proposal: provision an immutable node identity; before enabling measurement, commit a monotonically increasing boot epoch in a checksummed dual-slot append journal, verify the new slot, and bind it to a unique campaign/session token. Compose the 128-bit boot identity from the provisioned/session identity and durable epoch with an explicit collision policy. RNG alone is not proof of uniqueness. Commit attempt reservations and a monotonic event sequence before touching the radio. Durably append start and terminal evidence before reporting an interval complete. Persist exact source events so duplicate host exports can be recognized.

Use append records with length/version/sequence/CRC and a commit marker; recover only fully committed records, scan for torn writes, reconcile both slots, expose every gap and never quietly truncate an uncertain attempt. Power failure between reservation and start, or between radio action and durable start logging, leaves UNKNOWN. Do not reuse the ID after restart. UNKNOWN_AFTER_RESET is a host reconciliation classification for the old boot's incomplete reservation; a future new-boot reconciliation event must reference that old identity and cannot retroactively invent an old-boot observation. The synthetic marker demonstrates the uncertainty rule, not a deployable reconciliation wire record.

Reserve ID blocks ahead of use to reduce allocation writes; retain a separate issued-attempt journal so unused reserved numbers never imply RF attempts. At uint64 exhaustion, close the segment and provision a new verified boot/epoch before reuse. Same-boot rollover, backwards clocks, reused event IDs, conflicting duplicates or firmware changes within a boot fail the gate. Explicit boot changes split windows even when the radio config is unchanged.

Flash wear and buffered-output loss are real design concerns, not measured failures here. At a hypothetical 2-second schedule, four journal stage records per attempt mean 172800 records/day before RX logging; bytes, erase cycles and life depend on chosen storage/record sizes. ESP32 NVS alone may be unsuitable for durable per-transition throughput. Measure write latency/endurance and reserve capacity, use wear leveling, journal compaction with verifiable checkpoints, brownout-safe commits and explicit overflow behavior. Committing only every N records makes the uncommitted tail UNKNOWN; a host receipt cannot prove data buffered on the board survived.

More robust alternative: external FRAM or an independent powered logger records event transitions and, where useful, IRQ lines. Hardware timestamping/clock synchronization and an independent RF detector/sniffer can distinguish local software action from emission. Trade-offs are added hardware, synchronization, storage verification and independent logger coverage. A sniffer may miss a real emission; it needs its own qualification. Two-phase records improve crash accounting but never prove RF energy by themselves.

## Coverage, joins and validity

Coverage segments declare their TX/RX node and boot identities, exact issued-attempt list from the TX manifest, TX/RX event-sequence bounds, firmware/catalog identity, config revision, receiver monotonic start/end, TX→RX clock offset with bounded uncertainty, hashes of ledgers/supporting evidence and explicit validity flags. RX event sequence increments only for actual reception events: nine consecutive RX event IDs can legitimately match nine of ten TX attempts. Removing an already issued RX record instead creates a journal gap and fails the gate.

An empty RX journal is valid only with independent receiver-alive/listening and logging-completeness evidence across the interval. Future coverage must incorporate durable start/end checkpoints, queue/drop counters, boot/gap/config/control-state events and liveness observations with justified bounds. Sparse heartbeats alone do not prove continuous receiver availability. The host serial port remaining open, a line timeout or packet IDs alone cannot supply coverage. A control-channel handshake or radio retune ends measurement coverage unless independently accounted for.

Join on `(tx_node, tx_boot, attempt_id)` and verify payload identity, length/hash, configs, firmware/catalog, validity and a qualified time mapping. Host read-completion time is not a device TX/RX clock. This prototype tests explicit synthetic offsets/uncertainties only. Future instrumentation must bound interrupt/telemetry timestamp delay and radio processing latency; its capture guard interval must include those bounds. If uncertainty overlaps the capture boundary, censor the attempt instead of guessing. The prototype conservatively requires RX time inside the mapped start-to-terminal interval plus uncertainty; this is not a measured physical timing allowance.

{table(['Classification','Meaning'],[['RECEIVED','Unambiguous TX/RX match within an otherwise valid segment'],['ELIGIBLE_ATTEMPT_NOT_RECEIVED_WITH_VALID_COVERAGE','Known local start; complete covered RX ledger has no match; not a diagnosis of RF cause'],['DUPLICATE_RX_OBSERVATION','Identical journal repeat or additional validated RX event for same attempt; numerator counts once'],['UNKNOWN_TX_ATTEMPT','Missing/invalid transition or uncertain identity/outcome'],['UNKNOWN_CAPTURE_COVERAGE','Attempt candidate exists, but listening/logging/config/clock coverage is insufficient'],['CENSORED','Attempt or uncertainty overlaps start/end or lies outside declared coverage'],['UNMATCHED_RX','Sender attempt cannot be joined; never create a synthetic TX row'],['NOT_ELIGIBLE_CONFIRMED_PRESTART_FAILURE','Proved cancellation before start; excluded without hiding uncertainty']])}
Required gate: trusted identities and durability; complete/bounded journals and unique canonical metadata; qualified local-start transitions with disposition; validated listening coverage; explicit start/end; no unexplained serial gap; exact matching and duplicate rules; verified clock/config/firmware/catalog; no unknown, censored, conflicting or orphan evidence in the admitted interval. Byte-identical duplicates are allowed and reported. Late records may be reconciled offline only against a still-unsealed ledger with valid device chronology; the host must seal a capture only after defined drain/end reconciliation. A late record cannot silently revise an immutable published result; it requires a new derived version.

Bad records are isolated and reported, but **their interval does not become valid by discarding them**. Orphans/conflicts invalidate aggregate, segment and window numbers. No valid subset is cherry-picked from an invalid interval. Closed independently covered segments may have a descriptive pooled fraction; pooled totals never construct a window across boots.

## Ten-attempt windows

Windows follow durable TX event chronology, with exactly ten eligible attempts of one config/coverage/boot segment. Carry trailing loss burst across adjacent complete windows in the same segment; reset at boot/config/coverage boundaries. Include zero-reception windows. Skip only a proved prestart cancellation. Unknown or censored rows interrupt admission. A six-attempt valid segment can have a descriptive interval fraction but its incomplete ten-attempt window stays UNKNOWN. Adjacent 5+5 boot segments never become a ten-attempt policy input. A 9/10 fraction meets the observed 90% target for that window, not a confidence guarantee of physical reliability.

## Synthetic validation

{table(['Fixture','Synthetic interval result','Purpose'],[[c['case_id'],'UNKNOWN' if c['expected_accounting_pdr'] is None else f"{c['expected_accounting_pdr']:.0%}",c['description']] for c in fixtures])}
All 26 fixtures match expected outcomes. Test report: {test_report['tests_run']} full-suite tests, {test_report['passed']} passed, three expected archived-recorder failures, no unexpected failures/errors/skips; {test_report['phase8c_passed']} Phase 8C checks; all 837 old passes retained. The earlier 12 helper tests separately pass with fake serial handles. JSON fixtures include explicit inputs, outputs, classifications, window state and gate reasons. All physical PDR fields remain null.

## Future SHADOW mapping — design only

First introduce a separately reviewed physical evidence adapter with its own provenance schema and qualification receipts. Preserve raw TX/RX journals and source hashes; pass only complete, uncensored verified physical windows into a recommendation-only layer. **Never relabel physical data SIMULATED to satisfy an old API.** Current rule/Q/bandit observation APIs intentionally admit simulated inputs only. They remain unchanged.

Fixed #27 remains the accepted SHADOW reference recommendation; a window observed under another action does not measure the counterfactual outcome of #27. Fixed #1 remains a historical benchmark and #63 an additional robust simulation reference. Rule hysteresis uses ladder `(1,27,63)`, target .90, downshift .95, two bad windows, three good windows, two-window dwell and at least 30 good attempts; zero-reception fallback is a recommendation only. State must reset/withhold on gaps and respect actually observed actions. The existing SHADOW adapter already preserves observed actions and observational streaks separately from proposals; retain that behavior when designing a qualified physical adapter. Do not use the simulation controller's automatic intended-action advance as an observed radio switch.

Frozen Q bins: PDR `[0,.5)`, `[.5,.9)`, `[.9,1)`, `{{1}}`; trailing burst `0`, `1..2`, `>=3`. Encoding `(pdr_bin*3 + burst_bin)*24 + current_action_index` gives 288 states. DCTS uses `pdr_bin*3 + burst_bin`, 12 contexts; current action remains metadata. No state exists before a full qualified window. RSSI/SNR remain diagnostics, not new policy features. Preserve frozen action membership, models, tie-breaking and read-only inference; no posterior, Q or policy update. Out-of-mask configs cannot be forced into the 24-action model.

DCTS's zero-feasible-arm limitation remains visible: show insufficient feasible support, not a claim of reliable selection. The full catalog has 72 safe legacy settings; 18 core + 6 contrast and the 24-action learned mask are provisional. A future physical window only measures the applied config, not every suggested alternative. Modeling assumptions, cost/energy proxies, unavailable counterfactuals, sparse action coverage, hardware/antenna differences, interference and dynamic channels remain sim-to-real limits. No physical algorithm superiority follows from a valid ledger or simulation ranking.

## Required later qualification

Review protocol and persistence feasibility; then separately authorize implementation in versioned firmware copies. Verify build/library/source identity, LDRO behavior on production paths, payload/airtime budget, durable write ordering, actual mode/IRQ evidence, reboot/brownout/torn-write recovery, ID exhaustion/reuse, RX liveness and drop indicators, logging overhead and clock uncertainty. Fault-inject known TX/RX/journal gaps and compare against independent evidence. Hardware actions need new exact board/port/action/duration/risk authorization. No firmware modification, compile for upload, upload, enumeration, serial open or RF activity is performed here.
'''
    faculty=f'''# Faculty review — what the project can claim

Build `{build}`. Phase 8C is an offline investigation and synthetic accounting demonstration.

Completed: preserved historical data and firmware; LoRa hardware/PHY diagnostic evidence; offline replay/simulation; fixed, rule, Q-learning and contextual-bandit comparison; SHADOW dashboard; genuine receiver telemetry displayed using corrected parser 8B.1.

Not yet demonstrated: a complete physical transmitter-attempt denominator; independently verified packet-loss rate; long-range field reliability; safe autonomous configuration switching/recovery; physical superiority of a learning algorithm.

## Why 15 received is not 100% PDR

The saved capture proves 15 complete reported receptions. It does not prove only 15 transmissions were attempted. **Hypothetical synthetic examples:** 15 matched receptions from 15 verified attempts gives 100%; 15 from 20 gives 75%. Neither denominator is present in the live captures, so their verified PDR is UNKNOWN. The two captures are separate: the ID gap between 1297 and 1950 is not counted as loss.

## What trustworthy accounting would add

TX durable identity + local start evidence → RX identity match → coverage gate → closed ten-attempt window → recommendation only.

{table(['Synthetic example','Eligible / received','Accounting result','Physical result'],[['All received','10 / 10','100%','UNKNOWN — synthetic'],['One not received, valid coverage','10 / 9','90%','UNKNOWN — synthetic'],['No reception, valid coverage','10 / 0','0%','UNKNOWN — synthetic'],['RX journal record missing','Denominator/coverage invalid','UNKNOWN','UNKNOWN'],['Reset before durable outcome','Outcome uncertain','UNKNOWN','UNKNOWN']])}
Run `Run_Phase8C_Accounting_Demo.bat` or `.venv\\Scripts\\python.exe -B -m Application.Accounting.demo`. It shows synthetic TX/RX rows and reasons for withheld intervals. It opens no port, starts no server and performs no learning or control. The existing SHADOW dashboard remains unchanged.

Main investigation result: “125” was an error-prefix bucket; full raw lines are mostly malformed CSV suffixes. The abnormal early burst is real in saved bytes, but its physical cause and current flashed firmware identity are unresolved.

Next decision: review the proposed instrumented durable ledger and its qualification plan before implementing any firmware or authorizing hardware work. A valid 90% observed window is not proof of long-term 90% reliability.
'''
    report=f'''# Phase 8C report

**PASS — software-only investigation, proposed packet accounting and synthetic validation. STOP FOR REVIEW.**

Immutable build: `{build}` under `{artifact}`. No physical accounting admission or serial anomaly fix is claimed.

Both capture hashes verify; raw journals reconstruct all bytes. Each has 15 complete DATA observations. The later 13,197 “125” errors are CSV-prefix fragments, not standalone numeric lines. Most bytes arrive before the first complete DATA and the 30-second host delivery exceeds nominal UART capacity. Source-format compatibility supports a suffix-fragment hypothesis; the repetition mechanism and current installed firmware identity remain UNKNOWN. See [serial investigation](PHASE_8C_SERIAL_ANOMALY_REPORT.md).

The synthetic prototype uses durable node/boot/attempt identity, staged local-start evidence, strict checksums/config/signal checks, explicit coverage and conservative censoring. Only valid synthetic intervals produce `accounting_pdr`; physical PDR is always null. Ten-attempt windows never bridge boots/config/coverage gaps. See [accounting design](PHASE_8C_PACKET_ACCOUNTING_DESIGN.md) and [faculty explanation](Documentation/Phase8C_Faculty_Demo.md).

26 fixtures pass: 10/10 = 100%, 9/10 = 90%, 0/10 = 0% when synthetic coverage is complete. Reserved-only attempts, missing event records, uncertain reset outcomes, serial gaps, conflicting configs, unverified clocks, rollout/reuse and truncated coverage return UNKNOWN. Legacy RX IDs never supply a TX denominator. Incomplete policy windows remain incomplete.

Full regression: **{test_report['tests_run']} tests; {test_report['passed']} passed; 3 expected archived-recorder failures; 0 unexpected failures, errors or skips.** {test_report['phase8c_passed']} new checks and all 837 old passes. Separate unchanged capture-helper checks: {helper['passed']}/{helper['tests_run']}. Those old unit tests exercise disposable learner objects; no new benchmark training, released model training/update or Phase 8C learning occurs. Existing host C++ oracle/stub tests run on the PC; they do not compile or upload ESP32 firmware. All device API guards report zero actual attempts.

Preservation: {preserved['protected_files']} protected prior files verified byte-for-byte; {preserved['archived_living_files']} living files archived before edits. Both captures, parser 8B.1, all firmware/backups, models/results, 1,752 exploratory historical rows, seven quarantined runs and the complete 72-entry catalog remain unchanged. The 18+6/24-action proposal remains provisional.

Environment: existing isolated Python 3.13.5 environment, pySerial 3.5, pip 25.1.1; no new dependency. The local MinGW compiler is used only by unchanged host tests. Exact interpreter/packages and commands are in the regression artifact. Sandbox Python emitted a base-interpreter location warning on some runs; those processes exited successfully. Full regressions executed on the host with device APIs blocked.

Created: `Application/Accounting/`, `Tests/Phase8C/`, `Configuration/phase8c.json`, diagnostics runner, console launcher, Phase 8C reports/schemas/rules/faculty guide, baseline/history, test receipts and immutable build. Modified only the eight archived living files listed in `Documentation/Phase8C_File_Changes.json`: status, manual, handoff, README, change log, architecture, testing manual and test launcher. The file inventory contains every exact path and hash.

Remaining limits: unresolved serial anomaly mechanism; unknown current firmware identity; no durable deployed TX/RX journal; no qualified listening/clock coverage or physical denominator; no production qualification of the full PHY/control/recovery path; no field-validated policy advantage. The prior LDRO issue/limited diagnostic correction must remain explicit in later production qualification.

COM12 is the user's current receiver-port report, unverified. COM3 is the reported transmitter. Saved COM11 provenance is retained. **Zero serial enumeration/open/read/write/reset, firmware modifications/upload, library modifications, new captures, RF initiation or autonomous control in Phase 8C.** Existing dashboards and model artifacts are unchanged.

Recommended next phase: separately reviewed firmware-instrumentation implementation in versioned copies, followed by a separately authorized hardware qualification protocol. Review protocol feasibility and measurement claims first. No later phase begins automatically; no hardware permission is requested or reused here.
'''
    schema_doc=f'''# Phase 8C proposed event schemas

Build `{build}`. Machine-readable schemas: `{artifact}tx_attempt_schema.json`, `rx_observation_schema.json`, `capture_coverage_schema.json` and `accounting_bundle_schema.json`.

All are proposed synthetic-only contracts, not descriptions of deployed firmware. The detailed field meanings, durability, clock and identity assumptions are in [the accounting design](../PHASE_8C_PACKET_ACCOUNTING_DESIGN.md). Records reject extra fields, unknown protocol/domain and inconsistent canonical configurations. Counter values are canonical unsigned decimal strings; runtime validation additionally enforces uint64 (`x-uint64`). CRC32 excludes the checksum field and detects accidental corruption only. SHA-256 binds canonical event arrays and raw payload bytes. No secret/authentication key exists.

`evidence_refs` and qualification flags are synthetic assertions in this version; they are not proof a physical prerequisite was verified. A separately designed physical admission adapter must validate referenced evidence and qualified firmware itself. Missing legacy fields stay absent/UNKNOWN.
'''
    validity_doc=f'''# Phase 8C validity rules

Build `{build}`. See `{artifact}pdr_validity_rules.json` for machine-readable required flags, structural checks, classifications and failure behavior.

The numerator counts unique exact TX node/boot/attempt joins. The denominator counts locally start-confirmed attempts, including post-start failures, only when bounded journal identity, disposition and receiver coverage are valid. Scheduled/reserved work does not suffice. Missing records, uncertain reset transitions, unverified clocks/listening, censored boundaries, counter reuse or conflicts withhold the interval. No legacy packet-ID span is substituted.

Every physical result is `VERIFIED PDR: UNKNOWN` in this prototype. Numeric `accounting_pdr` is labelled synthetic. Complete ten-attempt windows require one compatible TX boot, RX boot, configuration and coverage segment; partial windows are not policy inputs. Gates do not prove RF energy or physical algorithm superiority.
'''
    return {'PHASE_8C_SERIAL_ANOMALY_REPORT.md':serial,'PHASE_8C_PACKET_ACCOUNTING_DESIGN.md':design,
        'PHASE_8C_REPORT.md':report,'Documentation/Phase8C_Faculty_Demo.md':faculty,
        'Documentation/Phase8C_Event_Schemas.md':schema_doc,'Documentation/Phase8C_Validity_Rules.md':validity_doc}


def verify_build(root,identifier):
    if not isinstance(identifier,str) or not re.fullmatch('[0-9a-f]{24}',identifier):raise ValueError('Invalid immutable build ID')
    folder=Path(root).resolve()/'Results/Phase8C'/identifier
    manifest=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
    if digest(manifest['context'])!=manifest['context_sha256'] or manifest['context_sha256'][:24]!=identifier or manifest['build_id']!=identifier:
        raise ValueError('Build context identity mismatch')
    for name,entry in manifest['artifacts'].items():
        target=(folder/name).resolve()
        if not target.is_relative_to(folder.resolve()):raise ValueError('Unsafe manifest artifact path')
        raw=target.read_bytes()
        if sha(raw)!=entry['sha256'] or len(raw)!=entry['bytes']:raise ValueError('Immutable artifact mismatch: '+name)
    return dict(status='PASS',build_id=identifier,artifacts_checked=len(manifest['artifacts']),manifest_sha256=sha((folder/'manifest.json').read_bytes()))


def build(root,test_path,helper_path):
    root=Path(root).resolve();test_raw=Path(test_path).read_bytes();helper_raw=Path(helper_path).read_bytes()
    tests=json.loads(test_raw);helper=json.loads(helper_raw)
    if not tests['success'] or not helper['success'] or tests['prior_passed']!=837 or helper['passed']!=12:raise ValueError('Successful full prior regression and helper receipts required')
    for rel,h in tests['source_sha256'].items():
        if sha((root/rel).read_bytes())!=h:raise ValueError('Source changed since regression: '+rel)
    old_reports=sorted((root/'Results/Reports').glob('phase8b_legacy_tests_*.json'))
    old=next(json.loads(p.read_text()) for p in reversed(old_reports) if json.loads(p.read_text()).get('success') and json.loads(p.read_text()).get('passed')==837)
    if not set(old['passed_tests']).issubset(tests['passed_tests']) or set(old['expected_legacy_failures'])!=set(tests['expected_legacy_failures']):raise ValueError('Old test identities not retained')
    preserved=preservation(root);analyses={name:analyze(root,name) for name in CAPTURES};findings=source_findings(root)
    fixtures=cases();outputs=[dict(case_id=c['case_id'],expected_accounting_pdr=c['expected_accounting_pdr'],result=account(c['bundle'])) for c in fixtures]
    if any(o['result']['accounting_pdr']!=o['expected_accounting_pdr'] for o in outputs):raise ValueError('Synthetic fixture failed')
    cfg=json.loads((root/'Configuration/phase8c.json').read_text())
    if cfg!={'version':VERSION,'protocol':'lora-accounting-proposed-1','evidence_domain':DOMAIN,'window_eligible_attempts':10,**{k:False for k in ['physical_admission','hardware_access','serial_enumeration','radio_control','training','model_updates','firmware_changes']}}:raise ValueError('Unsafe or changed Phase8C configuration')
    context=dict(version=VERSION,source_sha256=sources(root),configuration=cfg,
        baseline_sha256=preserved['baseline_sha256'],capture_sha256={n:r['sha256'] for n,r in analyses.items()},
        journal_sha256={n:r['journal_sha256'] for n,r in analyses.items()},
        regression_sha256=sha(test_raw),helper_regression_sha256=sha(helper_raw),fixtures_sha256=digest(fixtures))
    identifier=digest(context)[:24];docs=documents(identifier,analyses,findings,fixtures,tests,helper,preserved)
    summary=dict(status='PASS',build_id=identifier,context=context,synthetic_cases=26,all_fixtures_pass=True,
        tests_run=tests['tests_run'],passed=tests['passed'],expected_archived_failures=3,helper_tests_passed=12,
        serial_cause='UNRESOLVED',current_deployed_binary_identity='UNKNOWN',verified_physical_pdr=None,
        hardware_access=False,firmware_changes=False,phase8c_learning=False,radio_control=False,stop_for_review=True)
    values={'serial_capture_analysis.json':analyses,'firmware_source_findings.json':findings,
        'pdr_validity_rules.json':validity_rules(),'synthetic_accounting_fixtures.json':fixtures,
        'synthetic_accounting_tests.json':outputs,'preservation_check.json':preserved,'summary.json':summary,
        **schema_documents()}
    artifacts={name:canonical(value)+b'\n' for name,value in values.items()}
    artifacts.update({'regression_tests.json':test_raw,'previous_helper_tests.json':helper_raw,
        'faculty_console.txt':render_demo().encode('utf-8')})
    artifacts.update({name:content.encode('utf-8') for name,content in docs.items()})
    stream=io.StringIO(newline='');writer=csv.writer(stream);writer.writerow(['capture','class','count','first_byte','last_end_byte','first_host_elapsed_s','last_host_elapsed_s'])
    for name,r in analyses.items():
        for cls,b in r['class_ranges'].items():writer.writerow([name,cls,b['count'],b['first_byte'],b['last_end_byte'],b['first_elapsed_s'],b['last_elapsed_s']])
    artifacts['serial_anomaly_summary.csv']=stream.getvalue().encode('utf-8')
    manifest=dict(version=VERSION,build_id=identifier,context_sha256=digest(context),context=context,
        artifacts={name:dict(sha256=sha(raw),bytes=len(raw)) for name,raw in sorted(artifacts.items())},hardware_access=False)
    artifacts['manifest.json']=canonical(manifest)+b'\n'
    folder=root/'Results/Phase8C'/identifier;states=[]
    for name,raw in artifacts.items():states.append(atomic_versioned(folder/name,raw))
    for name,content in docs.items():atomic_versioned(root/name,content.encode('utf-8'))
    verify_build(root,identifier)
    return dict(build_id=identifier,status='PASS',publication='VERIFIED_EXISTING' if all(s=='VERIFIED_EXISTING' for s in states) else 'CREATED',artifact_count=len(artifacts),folder=str(folder))


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--test-report',required=True);parser.add_argument('--helper-report',required=True);args=parser.parse_args()
    with offline_guard():result=build(ROOT,args.test_report,args.helper_report)
    print(json.dumps(result,indent=2));return 0


if __name__=='__main__':raise SystemExit(main())
