# Phase 8A faculty demo guide

Keep both ESP32 boards disconnected. Nothing in this demonstration transmits or changes a radio.

From PowerShell:

```powershell
Set-Location -LiteralPath 'C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project'
.\Run_Phase8A_Shadow_Demo.bat
```

Open **http://127.0.0.1:8768/** in a local browser. Leave the terminal open; press Ctrl+C there when finished. Start_Project.bat invokes the same demo. No internet, installation or serial discovery is required.

| Approximate 1× time | Faculty explanation |
|---|---|
| 0–36s: STRONG | Start mock playback. Point to the synthetic evidence banner, observed #1 and separate four recommendation cards. RSSI/SNR come only from received mock events. |
| 36–72s: MODERATE | Window PDR varies. Rule requires two low-PDR windows before escalation; a suggested #27 never changes observed #1. |
| 72–108s: WEAK | Severe loss is reflected by counts and the timeline. Read actual Q/DCTS outputs rather than promising a desired action. |
| 108–144s: OUTAGE | Synthetic PDR becomes0. RX signal means are UNKNOWN, not zero. Rule proposes #63. Observed #1 stays unchanged. DCTS remains a fallback with no feasible-arm support. |
| 144–180s: RECOVERY | Reception and signals return. Explain that source recovery is scripted independently of every recommendation. No algorithm receives credit for this improvement. |

The scenario is seed8100, five regimes with30 attempts each,15 windows of10. It has92 receptions and58 explicit losses; these are synthetic scenario properties, not controller scores. Physical reliability is not established. The logical simulated attempt clock advances2s, independently of the1.2s presentation interval. Shorter presentations can use2× or Next window.

Start begins READY playback. Pause freezes the cursor; Resume continues. Reset clears cursor, counts, log and observational rule state without altering models. Speed changes presentation only. Next event consumes one source record; Next window stops after the next closure, possibly a historical partial. Source selection starts a fresh trace. Export **before Reset or source changes** if the current trace should be retained.

Switch to HISTORICAL_REPLAY and click Next window. The first closure is after22 source records:16 recorded attempts including6 quarantined observations. Its accepted window contains10 receptions. It still displays **VERIFIED PDR: UNKNOWN**, a separately labelled100% legacy estimate, and three **INSUFFICIENT EVIDENCE** policy cards. The seven tiny quarantined runs remain in chronology and exports, excluded from windows. Unknown intervals are counted as markers, never added to a PDR denominator. Full history contains1930 source records and takes longer than the three-minute mock; use next-window or faster playback for a brief demonstration.

Export trace creates a new Results/Phase8A_Exports/<content-id>/ directory containing shadow_events.jsonl, window_metrics.csv, policy_recommendations.csv, demo_summary.json and provenance.json. Exports made before end are explicitly partial and include the open incomplete window; no policy decision is invented for that partial. Identical exports verify existing bytes. CSV empty cells mean unknown/not available, not zero. Frozen recommendations never receive hypothetical success rates from the unchanged source.

Console alternatives (fast, no timing delays):

```powershell
.\Run_Phase8A_Shadow_Console.bat --export
.\Run_Phase8A_Shadow_Console.bat --mode HISTORICAL_REPLAY --export
.\Run_Phase8A_Shadow_Console.bat --limit 3
```

If the default local port is busy, use `.\Run_Phase8A_Shadow_Demo.bat --port 8770` and the printed URL. Server bind failures explain the issue and invoke the offline console. If a browser cannot open, use the console launcher directly. Missing/changed models or incompatible schemas stop safely; do not retrain or bypass the check. A restricted automation sandbox may isolate loopback; ordinary Windows launchers run on the host. The application does not alter firewall settings.

Full tests and immutable publication reproduction:

```powershell
.\Run_Tests.bat
.venv\Scripts\python.exe -B -m Application.Shadow.publication --test-report Results\Reports\phase8a_tests_workspace_20261009T180440007845Z.json
```

No other phase's training or hardware command is required. Optional5/20-window controls were deliberately omitted: the selected learned models and supported demo use10. All72 catalog configurations remain available as observed tuples; unsupported model/ladder configurations get explicit warnings.

**STOP FOR REVIEW. PHASE 8B NOT STARTED.**
