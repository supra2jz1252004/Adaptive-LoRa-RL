FULL72 TWO-CONFIGURATION ADAPTIVE TEST KIT
===========================================
Targets: #1 = SF7/BW125/CR4/5/10dBm and #25 = SF9/BW125/CR4/5/10dBm.
Both retain their original IDs, firmware profiles and parameters.
The source still ranks ALL 72 entries; the live switching subset is only (1,25).

INSTALL
-------
Extract ZIP into your existing Adaptive-LoRa-Project root (alongside
Start_Portable_LoRa.bat). This bundle only ADDS five files; it does not
replace any existing Application/Final files, flash firmware, or edit DBs.

1. Run Start_FULL72_TwoConfig_Check.bat from CMD.
   This runs six focused SYNTHETIC unit tests using the existing complete
   Windows checkout. The tests internally check that only #1/#25 can be
   selected, the offline scope stays blocked, and that synthetic switches
   do not become live RF qualification.

2. Once there is a REAL verified and applicable RF_SCOPE_1 record covering
   both #1 and #25 (and the required separate commissioning permission), run:

   Start_FULL72_TwoConfig_Commission.bat COM3 "C:\real\reviewed_scope.json" "actual RF operating reference"

   This calls the existing controller with --allowed 1,25 --commission
   --max-switches 1. It will ask READ and ARM for the verified scope.
   It will observe a real #1 baseline then attempt at most one SET to #25,
   if its independent checks pass. NO automatic retry on failure.
   COM3 is only the LAST KNOWN RX port; check actual port on reconnect.

3. Only after BOTH IDs have actual accepted physical commissioning receipts:

   Start_FULL72_TwoConfig_Field.bat COM3 "C:\real\reviewed_scope.json" "actual RF operating reference"

   Calls --field --allowed 1,25 --max-switches 2. The RL and cold-start rule
   generate proposals; independent supervisor may ACCEPT, REJECT, HOLD or
   OVERRIDE. Both radios must physically synchronize and pass verification.
   Stable good link generally favors #1; degradation may favor #25. The
   policy will not manufacture degradation or force a switch just for a demo.

IMPORTANT
---------
- Never fill a LIVE scope with synthetic/test data. The supplied tests use a
  SYNTHETIC domain only. The actual test fixture is NOT deployed as a scope.
- Both boards may transmit (RX sends control frames). Actual antenna output
  and operating limits are currently unknown. This package does not certify RF.
- There are NO firmware changes, fabricated signal samples in LIVE mode,
  pre-authorized RF settings, or changes to Runtime/learner.sqlite3.
- Stopping RX software does not remotely turn off the power-bank TX.
- Hardware tests and complete unit suite have NOT been executed by the author
  of this ZIP; the uploaded source omitted other Application packages.

