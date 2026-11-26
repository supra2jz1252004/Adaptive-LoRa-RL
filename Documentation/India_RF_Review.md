> **20 October 2026 clarification:** RF restrictions apply to transmissions, not software, USB diagnostics, backups or disarmed installation. Start with actual supplier/module/antenna documentation and conservative bounds; no blanket RF-lab or professional-engineer prerequisite. Earlier contained-lab alternatives were conditional options. See [practical B.Tech guide](BTECH_OPERATION.md).

## 17 October2026 — Candidate implemented, unqualified

Option2 now exists at `Firmware/WirelessConfig_RF_Candidate_1/README.md`. Its conditional power budget requires measured bounds: setting10dBm + output error<=2dB + antenna gain<=2.15dBi -2.15 - feed loss>=3dB, giving<=9dBm ERP. No antenna/feed assumptions have been physically verified. The shared airtime gate charges all DATA/control frames, with5% refill and1.5s cap; no automatic RF retries. Both images boot disarmed. Compilation and mock tests establish software behavior only. Do not activate or claim compliance until the report’s equipment, power and waveform conditions are verified.

---

## 17 October 2026 — Smallest candidate route for the legacy demonstration (not activated)

The user confirms faculty supervision but no separate RF authorization reference or documented shielded facility. Development proceeds offline. The original physical learning result remains genuine exploratory hardware evidence; its success does not establish RF compliance.

The 2022 DoT exemption's relevant wideband option is 433.05–434.79 MHz, <=10 mW ERP and <=10% duty cycle, with equipment/EN 300 220 conditions. [Official DoT notification](https://eservices.dot.gov.in/sites/default/files/circular-notifications/the-use-of-low-power-radio-frequency-devices-in-the-frequency-band-433.05-to-434.79-mhz-exemption-from-license-rules-2022.pdf). The current published NFAP-2025 states that allocation itself gives no right to use spectrum; WPC assignment or a valid exemption is needed. [Official NFAP, section 1.4 and Annexure 1](https://www.dot.gov.in/static/uploads/2026/02/b110cdc386d3a4e41c8483d7ffd7c410.pdf). This is an engineering reading of published constraints, not an equipment certification.

The smallest candidate radiated profile keeps #1 (SF7/125/4/5/10 dBm) and #25 (SF9/125/4/5/10 dBm), the existing learner and packet protocol, but requires a separately approved derivative of both sketches:

- Change the common data/control center from 433.000 to 433.920 MHz; 125 kHz nominal bandwidth then fits comfortably within the band. Existing SET/CFG cannot change frequency.
- Reduce CONTROL_POWER from 17 to 10 dBm or less, and verify total ERP including antenna gain and feed loss is <=10 mW. Preserve nominal candidate data power at 10 dBm only with verified ERP; use professionally selected/calibrated attenuation if necessary. A register setting alone is not an ERP measurement.
- Add an airtime budget <=8% per radio for margin below the published 10%, including all DATA/control/repeated frames, and impose a finite handshake-attempt limit. Use a conservative 12-second data period for this two-action demonstration, with an explicit packet-length ceiling and actual control-airtime accounting. At 108 bytes, modeled #25 airtime is 594.944 ms, or 4.958% data airtime at 12 seconds, leaving room for bounded controls; this alone is not proof of duty-cycle compliance. Verification must cover the applicable observation period, actual payload bounds, repeats and emissions.
- Verify the module/equipment approval, antenna/power budget and waveform conditions through the university lab. Preserve the original working sources unchanged, record derivative hashes/actual settings separately, and obtain separate upload/physical-test authority. No flashing or bootloader investigation is part of the current software task.

Why a slower period is necessary: the actual successful session reports a 28-byte no-GPS payload. The existing PHY model gives #25 airtime 226.304 ms: 11.3152% at a two-second period before controls. A 64-byte payload would be 390.144 ms (19.5072% at two seconds). These are modeled values, not measured RF duty-cycle results. A switch to #25 on the unmodified radiating setup cannot be called cleared under the cited exemption.

If preserving the loaded sketches without any firmware change is essential, the alternative is a university RF-lab-managed conducted/adequately shielded test arrangement with appropriate attenuation, documented leakage verification and applicable authorization covering the existing frequency/power. Faculty project approval or placing boards in an unverified enclosure is insufficient. The lab should specify the arrangement; do not directly cable radio outputs or change antennas/wiring without that procedure and explicit permission. Such a contained result is not an outdoor radiated demonstration.

The Python supervised path is prepared but cannot make an out-of-band center, excessive ERP or autonomous firmware retries compliant through a serial command. No RF profile is activated. Initial hardware approval remains pending the selected route and its concrete verification.

---

# India RF review — 14 October 2026

Site supplied by user: VIT-AP University, Amaravati, Andhra Pradesh, India. Location confirmation grants no RF authority.

The published433.05–434.79MHz exemption table includes a10mW ERP option with duty cycle≤10%, EN300220 conditions and equipment type-approval requirements. ERP includes antenna gain relative to a half-wave dipole. [DoT G.S.R.347(E),9May2022](https://eservices.dot.gov.in/sites/default/files/circular-notifications/the-use-of-low-power-radio-frequency-devices-in-the-frequency-band-433.05-to-434.79-mhz-exemption-from-license-rules-2022.pdf). The official2026 NFAP annex still lists this433MHz rule; it lists the2024 short-range amendment separately against other bands. [DoT2026 annex](https://www.dot.gov.in/static/uploads/2026/02/b110cdc386d3a4e41c8483d7ffd7c410.pdf).

Engineering proposal:433.92MHz,125kHz nominal bandwidth,10dBm radio setting,≤8% firmware pacing including controls. This is not certification: actual ERP, antenna/feed losses, waveform/spurious compliance and module/equipment approval are unresolved. Legacy433.000MHz is outside the cited band and must not be silently reused for a new test. Confirm module model/manufacturer ETA evidence, antenna gain, supply and campus conditions before RF approval. If these cannot support10mW ERP, revise/rebuild/qualify the profile; do not merely assume10dBm setting proves compliance. [Current DoT rule index](https://eservices.dot.gov.in/act-and-rules).
