# Reliability-first reward and physical cost

Status: proposed equations and analytical examples, not a trained reward or measured energy calibration. Default target τ=0.90, configurable and versioned.

## Cost and reward

Use bounded normalizations over the allowed catalog and a specified payload/scheduling model. Example `c = 0.45*T_norm + 0.45*E_norm + 0.10*S_norm`, with every term in [0,1], so c∈[0,1]. `S_norm` includes observed switch duration/control transmissions, not merely a binary change if that hides a long failed handshake. CR redundancy affects airtime/energy already; do not triple-count it. TX power enters through the PA current model, not by confusing dBm with electrical watts. Report individual cost components as well as reward.

For an interpretable strict ordering **within an observed outcome window**:

```text
if pdr >= target: reward = 1 - cost
else: reward = -1 - 4 * (target - pdr) / target - cost
```

Every target-meeting window scores 0 to 1, while every target-missing window scores below -1, regardless of cheapness. The user's A/B/C example gives A=0.10, B=0.58, C≈-1.556; B is preferred. A finite smooth deficit penalty alone cannot guarantee this ordering arbitrarily close to the target unless cost and resolution are bounded. The discontinuity is intentional, but noisy near-threshold windows require uncertainty/hysteresis analysis.

This reward ordering is not a guarantee about true PDR or long-horizon averages. Use a separate reliability feasibility gate, conservative uncertainty estimates and firmware recovery. An unreliable policy can sometimes score good windows by chance. Evaluate reliability shortfall/target violations separately from cumulative reward. If no action is credibly feasible, report infeasibility and use the validated recovery/robust baseline rather than claiming success.

Analyze τ∈{0.85,0.90,0.95}, reliability multiplier∈{2,4,8}, cost weights emphasizing airtime vs energy, and switch cost∈{0.05,0.10,0.20}. Freeze normalization bounds and weights before final comparisons. Failed switches create explicit failure experiences with actual control costs; do not train the chosen action on the restored configuration's subsequent outcome.

## LoRa airtime

For SF, bandwidth B in Hz, payload PL bytes, programmed preamble Npre, explicit-header flag IH=0, payload CRC flag CRC=1, low-rate flag DE, and CRindex=denominator−4:

```text
Tsym = 2^SF / B
Npayload = 8 + max(ceil((8*PL - 4*SF + 28 + 16*CRC - 20*IH)
                       / (4*(SF - 2*DE))) * (CRindex+4), 0)
ToA = (Npre + 4.25 + Npayload) * Tsym
```

Reference: Semtech SX1276/77/78/79 datasheet, acquired Rev. 4 (March 2015), section 4.1.1.7, page 31. The document is a Semtech-authored copy hosted by Adafruit. The current official Semtech download endpoint returned a web delivery wrapper; current revision and AN1200.22 PDF acquisition remain explicitly tracked in DOWNLOAD_REQUIRED. [Semtech's official calculator](https://www.semtech.com/design-support/lora-calculator) is available as a validation resource; no interactive calculator submission was performed in Phase 0.

DE is required when Tsym>16 ms. The installed library truncation issue is documented in Firmware_Protocol; the catalog has both required and inferred installed flags. Npre=8 is a reset-default inference requiring register confirmation. Count actual ASCII bytes, including varying packet-ID length, signs, GPS fields, and number formatting. The legacy packet is not a fixed 20-byte payload and P2P has no LoRaWAN MAC overhead. Formula regression vectors at PL20, BW125, CR4/5, Npre 8, explicit header, CRC on: SF7=56.576 ms; SF12/DE1=1,318.912 ms. Phase 3 must test multiple payloads and radio register settings against an independent calculator and measured TX durations.

## Energy

Model transmission electrical energy as `E_tx_est = V_radio * I_tx_est(power, PA_path, frequency) * ToA`, plus separate control-TX, control-RX, standby and host/GPS terms when reporting total-node cost. Report normalized proxy until a current model is calibrated. Semtech's older table gives 87 mA typical at +17 dBm PA_BOOST, but lower-power entries at +13/+7 dBm use RFO and cannot be transplanted as the Ra-02 PA_BOOST current at 10/14 dBm. Leave those values unknown or fit a explicitly labeled sensitivity range; do not fabricate exact current readings. The catalog intentionally uses `NOT_YET_CALIBRATED` for energy.

Design `EnergyModel.estimate(config,payload,event_durations)` so future measured current traces can replace estimates. Report supply voltage, source/revision, current-path assumptions and uncertainty. RF output power `10^(dBm/10)` mW is not supply consumption. No estimated cost, predicted airtime or source paper result is a measured result from this project's hardware.
