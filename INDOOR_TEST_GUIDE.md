# Indoor experiment guide — not yet executed

Venue: VIT-AP University, Amaravati, Andhra Pradesh, India. Obtain applicable equipment/antenna/regulatory and campus approval before RF. Confirm boards/ports, antennas and unchanged wiring/supply; do not infer ports from old notes.

Stage1: separately approve a current flash backup and exact build installation for each board. New firmware starts passive at rendezvous#25,433.92MHz. No RF session is automatically armed. Retain old working binaries and new backup hashes.

Stage2: separately approve the bounded experimental two-node RF trial. Confirm both firmware identities and RX boot, attempt#25 then#1 only after the first link/summary passes. Observe actual registers, packet summaries and continued communication, then wait for independent lease reversion. The prepared bench runner uses one receiver serial connection, no reconnect/retry, no learning and at most600s. Hardware failures stop it. A closed laptop port does not immediately stop remote RF; its approved firmware/session lease does.

Stage3: separately approve fault trials: drop a control frame, lose summary, unplug receiver logging, reset/brownout TX, load the RX/USB queue, and verify recovery without remote USB. Validate coverage guard and no PDR across unsupported boundaries; inspect all failed/unknown windows. Never manufacture losses by interpreting silence alone. Qualification requires these observations, actual register/LDRO readbacks, build identity, regulatory evidence and antenna/power evidence, each hashed and reviewed. The bench runner never self-qualifies.

Stage4: create a reviewed qualification receipt after evidence supports it. Approve a bounded supervised learner session, then a separate automatic session if justified. Keep the target default0.90 unless a versioned experiment protocol states otherwise. Obtain multiple sessions/context/candidate observations; do not force a different choice for demonstration aesthetics.

Stage5: freeze a learner checkpoint and compare on a later matched session, alternating fixed/reference and adaptive trials under comparable setup. Record distance method, obstacles, placement, session/boot/build, actual PHY, RSSI/SNR, attempts/receptions, invalid windows, recommendation/applied state, recovery, cost proxy and model updates. No indoor final-firmware outcomes exist yet; use FINAL_RESULTS_SUMMARY.md to fill actual observations only.
