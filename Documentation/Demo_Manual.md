# Professor demonstration plan

Status: future demonstration; the adaptive engine and replay dashboard are not implemented in Phase 0. Start_Project.bat currently opens the Phase 0 report only.

Once all HIL gates pass, prepare a frozen evaluated policy, a tested route, charged TX, fixed RX and a real recorded backup session. Close other serial monitors. Display LIVE HARDWARE or REPLAY MODE prominently. Show current mode/port/synchronization, actual tuple, attempts/received/lost, provenance-aware PDR, RSSI/SNR, recommendation vs applied action, target, modeled airtime/estimated energy, reward, model version, experience count and recovery status. A text view must remain usable if plotting fails.

1. Begin FIXED on a tested cheap configuration near RX. Explain that the objective is cheapest communication satisfying 90% PDR.
2. Move to the marked weak point and show the observed degradation. Do not promise RSSI always changes monotonically with distance.
3. Select frozen EVALUATE only after verifying the trained model/hash. Show detection, verified configuration transition and the next outcome window.
4. Move back to the strong point. Show a cheaper selected setting if supported by the policy and actual measurements. An expensive setting that remains necessary is not a failure of the display; explain evidence honestly.
5. Explain estimated energy versus measured signal readings, inferred losses and control downtime. Show a saved experience/checkpoint and a stop/recovery control.

Backup: replay an already recorded **real** evaluated experiment through the same UI. Announce that it is a recording and label it REPLAY MODE. The current legacy CSV can later support a limited fixed-configuration trace replay but cannot demonstrate an adaptive switch that never occurred. Do not synthesize an adaptive success story as a real backup demo.

If live RF fails, latch STOP ADAPTATION, invoke the implemented recovery mechanism, and report what happened. With legacy firmware today, stop recording, bring nodes close, restart both to #1 and wait for DATA. A future FORCE SAFE RECOVERY command does not exist in the current sketches.
