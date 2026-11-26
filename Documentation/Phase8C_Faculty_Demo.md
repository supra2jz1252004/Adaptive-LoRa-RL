# Faculty review — what the project can claim

Build `96a077d9bcae0307571071aa`. Phase 8C is an offline investigation and synthetic accounting demonstration.

Completed: preserved historical data and firmware; LoRa hardware/PHY diagnostic evidence; offline replay/simulation; fixed, rule, Q-learning and contextual-bandit comparison; SHADOW dashboard; genuine receiver telemetry displayed using corrected parser 8B.1.

Not yet demonstrated: a complete physical transmitter-attempt denominator; independently verified packet-loss rate; long-range field reliability; safe autonomous configuration switching/recovery; physical superiority of a learning algorithm.

## Why 15 received is not 100% PDR

The saved capture proves 15 complete reported receptions. It does not prove only 15 transmissions were attempted. **Hypothetical synthetic examples:** 15 matched receptions from 15 verified attempts gives 100%; 15 from 20 gives 75%. Neither denominator is present in the live captures, so their verified PDR is UNKNOWN. The two captures are separate: the ID gap between 1297 and 1950 is not counted as loss.

## What trustworthy accounting would add

TX durable identity + local start evidence → RX identity match → coverage gate → closed ten-attempt window → recommendation only.

| Synthetic example | Eligible / received | Accounting result | Physical result |
| --- | --- | --- | --- |
| All received | 10 / 10 | 100% | UNKNOWN — synthetic |
| One not received, valid coverage | 10 / 9 | 90% | UNKNOWN — synthetic |
| No reception, valid coverage | 10 / 0 | 0% | UNKNOWN — synthetic |
| RX journal record missing | Denominator/coverage invalid | UNKNOWN | UNKNOWN |
| Reset before durable outcome | Outcome uncertain | UNKNOWN | UNKNOWN |

Run `Run_Phase8C_Accounting_Demo.bat` or `.venv\Scripts\python.exe -B -m Application.Accounting.demo`. It shows synthetic TX/RX rows and reasons for withheld intervals. It opens no port, starts no server and performs no learning or control. The existing SHADOW dashboard remains unchanged.

Main investigation result: “125” was an error-prefix bucket; full raw lines are mostly malformed CSV suffixes. The abnormal early burst is real in saved bytes, but its physical cause and current flashed firmware identity are unresolved.

Next decision: review the proposed instrumented durable ledger and its qualification plan before implementing any firmware or authorizing hardware work. A valid 90% observed window is not proof of long-term 90% reliability.
