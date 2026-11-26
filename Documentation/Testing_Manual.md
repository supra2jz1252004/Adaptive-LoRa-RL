# Testing manual

Run Run_All_Tests.bat from the project root. This runs all unchanged historical tests, the new FinalTests suite and host C++ state/wire checks. Device API calls are blocked. Real bench tests require a separately reviewed grant and are never part of this runner.

Offline verification: unchanged historical suite **906 tests, 903 passed, 3 expected archived-recorder failures**; final suite **79 tests, 79 passed**; actual shared firmware C++ state machine **10 host assertion groups**, plus Python/C++ wire parity. No unexpected failures in the final passing runs. Earlier failed development runs are retained. [Historical receipt](Results/Reports/phase8c_tests_workspace_20261014T161907296774Z.json); [final receipt](Results/Final/tests-1791995019921605900.json).

The three historical failures are invalid signal acceptance, TX reset before first accepted reception, and trailing-loss finalization in the archived original recorder. Its source/tests are unchanged. Corrected new paths and preserved leading-loss semantics have passing regressions.

Both ESP32 targets compile offline using Arduino CLI1.5.1, ESP32 core3.3.11, FQBN esp32:esp32:esp32 and the existing pinned project LoRa0.8.0-ldro.1 candidate. TX program306672B/RAM26636B; RX program325284B/RAM26700B. The retained library has two binary-constant deprecation warnings; no new firmware compile errors. Installed Arduino libraries are unchanged.

Deterministic synthetic demonstration: 12 scenarios, 280 valid synthetic experiences/updates, zero physical experiences. Raw input, SQLite history, checkpoint and scenario output are in Results/Final/Synthetic_Demo_01. These establish exercised software behaviour, not measured physical improvement or algorithm superiority.

Python receipts and early failures remain in Results/Final; compile logs in Firmware/Final_Demo/Builds. Synthetic demo output is explicitly labeled and kept separate from physical stores.
