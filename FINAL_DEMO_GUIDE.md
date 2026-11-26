# Final demo guide

Use the authoritative Desktop/Adaptive-LoRa-Project folder. Python3.13.5 and pySerial3.5 are already in .venv; no installation/update is required.

1. Double-click Start_Final_Project.bat, then open http://127.0.0.1:8770/. Default is OBSERVE ONLY, disconnected, unqualified, no serial access. The lower existing SHADOW interface replays the original saved COM11 capture.
2. Stop with Ctrl+C. Run Run_Final_Demo_Offline.bat and open the same address. Click Run isolated synthetic learning demo. Twelve scenarios produce280 synthetic updates per full run. Repeated runs add separately identified synthetic sessions, never physical data.
3. Show candidate confidence/cost. Strong indoor synthetic context supports#1 after evidence; weak/unknown cases do not fabricate feasibility. The last invalid-coverage case deliberately leaves PDR UNKNOWN and disarms. Explain that the stored strong-context recommendation is separate from that last invalid observation.
4. Export/checkpoint from the interface. Runtime/Final/synthetic and physical are separate. Close and reopen to demonstrate persisted update counts. History charts/table label their source.
5. Run Run_All_Tests.bat for the unchanged historical suite and new final suite. Three expected archived-recorder failures are documented, not hidden.

Console demo: Run_Final_Demo_Offline.bat --console. Recorded export: Start_Final_Project.bat --replay-export "absolute export.json path". Checkpoint inspection/import: .venv\Scripts\python.exe -B -m Application.Final.manage "checkpoint.json" [--restore-new-store "new.sqlite3"]. Never overwrite an existing store during rollback.

Live path (NOT AUTHORIZED): after build-specific physical qualification and explicit scoped approval, Start_Final_Project.bat --qualification "reviewed.json" --approval "approved.json" --scenario "indoor-session-label" --distance-m 5. The CLI opens the approved RX once, sends READ only when write authority exists, and starts disarmed. The interface cannot mint authority. Arming separately requests the bounded RF session; supervised trials need the Approve button. Auto additionally requires auto scope; exploration additionally requires explore scope. A complete trial plus40-second transition margin must fit authority. Failure/disconnect closes and never reconnects.

First physical qualification uses Application.Final.bench, not this qualified controller. See Documentation/Final_Hardware_Approval_Plan.md. Its preview does not access hardware; --execute is a separate approved hardware action. No approved receipt exists in this release.

Fallback: Run_Phase8B_Recorded_Capture_Demo.bat still replays genuine saved receptions; it cannot establish PDR or autonomous adaptation. Existing Phase8A/8B research launchers remain unchanged. Current deliverable supports offline final-learning demonstration and preserved historical physical evidence, not a validated LevelA/B demo.

Arming duration can be selected from 240 to 1800 seconds within the separate approval; default600. Initial exploration requires several valid dwell windows and its explicit scope. A longer approved session may be needed to reach the six-window exploration interval; a short trial does not promise a new action. The expiry/budget gate can stop earlier than the selected duration.


Current update —16October2026: candidate final-demo-1.0.1 and the separate RX backup/segmented-install guard supersede the old full-flash installation proposal. No hardware has been accessed. Approval A/B remain pending. See Documentation/RX_Installation_Runbook.md, Tools/Hardware/rx_install_plan.json and Results/Final/RX_Installation_Review for exact commands, hashes and tests. NVS/partition bytes are preserved during installation; first boot has a separate Arduino NVS-formatting risk. Existing originals, models, raw data and earlier firmware builds remain preserved.
