# Airtime, cost and reproducibility contract

PHY model0.3.0; existing recorder/pipeline application stays0.2.0. **THEORETICAL / ESTIMATED ONLY. STOP FOR REVIEW.**

`Application/PHY/airtime.py` uses exact Python `Fraction` arithmetic. With BW inHz, payload PL inbytes, CRC/IH/DE as0 or1, programmed preamble Npre and CRdenom=5..8:

```text
Tsym = 2^SF / BW
Npayload = 8 + max(ceil((8*PL - 4*SF + 28 + 16*CRC - 20*IH)
                     / (4*(SF - 2*DE))) * CRdenom, 0)
Tpreamble = (Npre + 4.25) * Tsym
Tpacket = Tpreamble + Npayload * Tsym
```

The 4.25 is the packet preamble contribution beyond programmed symbols. The payload parameter excludes the PHY header and CRC already represented by the equation. Explicit header IH=0; CRC=1; Npre=8 for current examples. `ldro=None` chooses exact required DE; explicit True/False permits labeled counterfactual comparisons and exposes `ldro_requirement_met`. Required-DE results describe the intended correct PHY; original-source results describe its configured flag, not a reliability-qualified mode.

Input validation excludes bool-as-integer, SF6, unsupported bandwidths, out-of-range CR, PL outside1–255 and non-finite scheduling/cost inputs. SF6 would require a separately audited header/detection configuration. Reference20-byte results: SF7/BW125/CR5=56.576 ms and SF12/BW125/CR5=1318.912 ms. For44 bytes at SF12/BW125, CR5=2138.112 ms and CR7=2727.936 ms. Tests use worked arithmetic, symbol-boundary checks and an independently authored compiled manufacturer function over 48,960 cases, plus full-catalog payload monotonicity. None measures physical airtime.

`cost.py` calculates RF output mW separately as10^(dBm/10). Electrical radio-TX energy is **V × I × theoretical RF time**, only with an explicit `CurrentAssumption`. It excludes startup, RX/control listening, MCU, GPS, regulator/power-bank losses and idle. At17 dBm the point estimate uses3.3 V and90 mA from Semtech Rev4 p19 Table10, PA_BOOST with external impedance transformation,25°C/matched reference conditions. Transfer to these Ra-02 boards and other SF/BW/CR settings is unvalidated. Nominal estimates at 10/14 dBm remain blank; lower-power RFO currents are not substituted for PA_BOOST. No power/current curve is interpolated from dBm.

Sensitivity cases60/90/120 mA at 3.3 V are analyst scenarios at every power level. They are not measured bounds or confidence intervals; identical current at different configured powers is a comparison assumption, not a physical finding. `energy_per_delivery(E,p)` returns E/p for supplied hypothetical 0<p<=1; zero or unknownp returns unknown. Tables use hypotheticalp=.5/.9/1, never historicalPDR to certify efficiency. It excludes retry correlation, recovery and listening costs; it is not a learned reward or retransmission policy. Measured energy remains blank everywhere. Current traces at each power and complete-node traces are future inputs requiring a new reviewed model version.

## Reproduce without hardware

From the existing project directory in PowerShell:

```powershell
& '.\.venv\Scripts\python.exe' -B -m Application.PHY.report
& '.\.venv\Scripts\python.exe' -B Tools/Diagnostics/run_phase3_tests.py --environment desktop
& '.\.venv\Scripts\python.exe' -B Tools/Diagnostics/verify_phase3.py --environment desktop
```

`Run_PHY_Audit.bat` and `Run_Tests.bat` wrap the first two commands. These do not invoke the old recorder or Phase2 pipeline CLI. The existing environment is Python 3.13.5, pip 25.1.1, pySerial 3.5; no new Python dependency was installed. Independent C++ checks use existing MinGW g++6.3.0, not an ESP32 toolchain. Missing g++ fails the reference tests explicitly. Arduino CLI is not on PATH; no board core/FQBN was assumed or installed.

Build `95d8560778d151706a53d106` is source-addressed: a SHA-256-derived24-hex ID over the explicit policy and input hashes. The manifest includes all PHY modules, configuration source/catalog, legacy sketches/library, isolated candidate sources, retained reference files, raw CSV and Phase2 receipt. It records artifact hashes. Metadata has no generated timestamp that would spoil deterministic reuse. Execution reports independently record UTC/environment/compiler. Repeat publication compares the complete existing artifact bytes and refuses tampering instead of overwriting it. Changed source creates a new folder; stages inherit project permissions; failed stages remain uncommitted for inspection until resolved. Earlier outputs and manifests stay intact. File-change and delivery records cover tests/docs outside the calculation manifest.

| Artifact | Rows / purpose |
|---|---|
| airtime.csv |864 =72 configs ×6 payload profiles ×2 LDRO policies; serialized bytes, settings, symbols, exact time, scheduling assumptions |
| energy_scenarios.csv |1296 =72 ×6 ×3 current scenarios; current/supply/scope, E and hypotheticalE/p; nominal 17dBm point estimate separately |
| ldro_audit.csv |72 source comparisons and expected register bits, all physical readbacks explicitly NOT_PERFORMED |
| action_comparison.csv |72 fixed32/64-byte costs, original historical context, proposal membership and cost-only comparisons |
| provisional_sets.csv |48 memberships across two24-entry paper proposals; neither selected |
| control_packets.csv |10 message cases, copies, transmitting node and branch |
| control_summary.json |Two nominal success-copy aggregates; elapsed handshake unknown |
| reference_cases.csv |Four worked computational cases |
| assumptions.json / summary.json / manifest.json |Policy, limits, counts, input/artifact hashes |

CSV empty energy means unknown, not zero. LDRO booleans are explicit. `lower_airtime_alternatives_same_current_only` is a JSON ID list inside the CSV; it does not remove those actions or prove reliability dominance. Existing Phase2 schemas/names/classifications are unchanged. `tx_evidence.py` is a separate proposed contract checker, with admission alwaysfalse; no new real-TX adapter is active.
