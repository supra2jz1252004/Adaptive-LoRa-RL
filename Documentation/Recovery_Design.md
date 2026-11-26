# Proposed recovery protocol for review

Status: design only. Must be simulated, fault-injected, compiled and verified on both radios before LEARN or adaptive EVALUATE.

The invariant is eventual rendezvous independent of successful DATA reception. One SX1278 cannot receive on two PHYs simultaneously. Retain fast SF9 control for nearby/manual exchanges if useful, but add a common robust recovery PHY and periodic rendezvous independent of DATA. Proposed recovery is matrix #63: 433 MHz, SF12, BW125, CR4/5, 17 dBm, sync 0x12, CRC on, explicit header, eight programmed preamble symbols. This is a candidate requiring control-link range/airtime validation; it is not known-good merely because it is robust on paper.

## Roles, timing and persistent state

TX is the beacon initiator; RX is the listener. TX emits a recovery beacon at a bounded interval even when no application or DATA acknowledgment is available, then opens a bounded response window. RX uses scheduled recovery slots while synchronized and continuous recovery listening while unsynchronized. Continuous recovery listening must span more than the maximum interval between beacon starts plus beacon airtime and clock guard. This avoids two equal-period short windows that never overlap. All timers derive from maximum encoded control lengths and the selected PHY's airtime. Ten seconds between beacon starts is a provisional test value, not a deployed constant. Measure/adjust duty, RX listening cost, switch outage and scheduling feasibility first.

Every message must contain protocol version, network/node identities, TX boot epoch, RX boot epoch, transaction ID, committed revision, configuration hash, and message type. Use bounded binary fields or bounded ASCII; document compatibility before changing packet formats. Packet IDs remain, with boot/session identifiers added in a versioned successor format. Receiver diagnostics must report both actual and pending configurations. Use strict ranges and exact field counts. A sync word and CRC provide neither authentication nor duplicate protection; consider a shared-key message authenticator if unauthorized RF control is in scope.

ESP32 nonvolatile journals hold the last mutually verified configuration, transaction phase and proposed tuple. Use versioned records with checksums and two slots; retain the old slot until a new checkpoint is valid. Minimize NVS writes to transactions/verified promotion rather than every packet. Boot always begins on common recovery PHY. A stored data configuration does not bypass recovery negotiation. PC restarts cannot force hardware to assume an old policy's configuration.

## Transaction

1. Freeze adaptation and close the previous decision window. Record CONTROL_PAUSE separately from scheduled data attempts.
2. Reconcile boot epochs and committed revisions on recovery PHY. On disagreement, both stay in recovery and explicitly agree which verified tuple to restore.
3. RX sends PREPARE with target, previous tuple, probe budget and trial deadline. TX validates, durably records preparation and returns READY for the same transaction/hash.
4. RX durably records intent, sends COMMIT. TX acknowledges receipt. Retry the same transaction idempotently; never promote from an unacknowledged assumption.
5. Both trial the target at an agreed relative rendezvous boundary, with recovery beacons still mandatory. A local monotonic deadline makes the trial a lease: expiry restores recovery even without receiving another message.
6. Send, for example, five identified probe DATA packets under the candidate PHY and acknowledge successful probes under that same candidate PHY where bidirectional verification is needed. Distinguish DATA reception quality from reverse-link control quality. A proposed initial gate of at least four successful probes plus a matching reverse ACK verifies a usable trial, not a statistically established 90% PDR.
7. Exchange VERIFY/ACCEPT for the exact probe results and transaction on recovery PHY. Persist promotion only after that exchange; retain previous known-good for rollback and reconcile pending/committed revisions at later beacons.
8. Open a new normal decision window only after confirmed actual configuration and an attempt/timing anchor. Handshake/probe costs remain in system metrics, but control pauses do not become fictitious normal packet losses.

No finite acknowledgment exchange proves common knowledge over an arbitrarily lossy channel. The safety argument therefore relies on durable revisions, bounded trial leases and an always-recurring common recovery path. Even if the last ACCEPT is lost, the nodes continue rendezvous and reconcile. They never disable recovery because they believe promotion succeeded.

```mermaid
stateDiagram-v2
  [*] --> Recovery
  Recovery --> KnownGood: reconcile both boot epochs and revision
  KnownGood --> Prepared: validated target and READY
  Prepared --> Trial: COMMIT exchange
  Prepared --> Recovery: timeout or reset
  Trial --> Verify: candidate DATA probes and ACK
  Trial --> Recovery: lease expiry or failed probes
  Verify --> KnownGood: accept exact transaction and persist
  Verify --> Recovery: ambiguous result
  KnownGood --> Recovery: link timeout or reboot
```

## Fault cases and acceptance evidence

| Injected fault | Required response |
|---|---|
| Lost PREPARE/READY | No trial; repeat same transaction or expire |
| All COMMIT copies lost | Old tuple retained; prepared lease expires to recovery |
| COMMIT ACK/DONE lost | Trial uncertainty recorded; no unverified promotion; recover/reconcile |
| Candidate has zero DATA reception | Firmware lease expires; RX listens recovery; TX emits independent beacon |
| Last VERIFY/ACCEPT lost | Different journal revisions reconciled on recurring recovery channel |
| RX reboot/USB reset | Boot into recovery; identify new RX epoch; reject old transaction responses |
| TX reboot | Boot epoch changes; sequence restarted within new session, not a massive loss gap |
| Laptop crash or serial unplug | Firmware completes bounded trial/recovery autonomously; learning stays stopped |
| Both radios on different DATA PHYs | Recovery rendezvous remains reachable irrespective of those PHYs |
| RF completely unavailable | Stay in recoverable state, back off, display physical outage; resume on restored RF |
| Driver stuck/packet send timeout | Independent watchdog resets node into recovery |
| Corrupt NVS checkpoint | Use validated older slot; otherwise remain in common recovery |

Acceptance requires a timing trace and repeatable A→B→A tests plus fault injection for every row, across short/long payloads, SF/BW extremes, clock offsets and mid-transaction resets. A protocol simulator must explore all single-message losses and representative bursts, not just the happy path. Recovery latency must be bounded under a stated condition such as at least one successful bidirectional recovery exchange per K beacon periods. Unconditional recovery is impossible with permanent physical disconnection, interference or hardware failure.
