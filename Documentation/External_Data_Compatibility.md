# External data compatibility

No external numerical data has been concatenated with, used to train on, or used to initialize a model for the user's 433 MHz domain. Ratings below assess possible methodological transfer, not statistical equivalence. Source files remain separate under Research_References/Datasets; source URLs, versions, byte counts, licenses and SHA-256 are in SOURCE_MANIFEST and validated_inventory.json.

## Primary domain

ESP32 + user-identified SX1278/Ra-02; 433 MHz; one P2P transmitter/receiver; user 433 MHz antennas (gain/type unverified); indoor floors 6–14; movement protocol incompletely logged. Current data: SF7/BW125/CR4/5 or 4/7, 10/14/17 dBm; variable ASCII PKT payload, CRC on; library packet RSSI/SNR only for receptions; losses reconstructed by logger with partly unknown denominator provenance. This is the authoritative target domain.

## P2P CAN field test — MEDIUM COMPATIBILITY

[Mendeley version 2](https://data.mendeley.com/datasets/jm58sggtj7/2), DOI 10.17632/jm58sggtj7.2. Six published files acquired and SHA-256 matched; measurements.csv has 100,800 packet rows and manifest/summary each 1,008 configuration-distance groups. License CC BY 4.0.

| Attribute | Comparison with primary domain |
|---|---|
| Frequency | 869.4 MHz; not 433 MHz |
| Hardware/chip | ESP32-S3, SX1276, CAN telemetry front end |
| Antenna | Constants describe isotropic antennas tuned 860–890 MHz; physical antenna gain/calibration not equated |
| Topology | P2P, no LoRaWAN MAC; closest topology match |
| Environment/mobility | Outdoor straight-road LoS; stationary distance steps, not this indoor route |
| SF/BW | SF7–12; 62.5/125/250/500 kHz, with longest-airtime combinations omitted |
| CR/power | CR4/6 fixed; 2/12/20 dBm effective; differs from permitted primary tuples |
| Payload | CAN-derived strings, airtime table covers 34–39 bytes; no GPS PKT payload |
| CRC/header | Constants specify CRC disabled in airtime formulation, explicit header, preamble 8; verify wire setting before stronger transfer |
| RSSI/SNR | Raw, antenna-corrected, Kalman and moving-average RSSI; no SNR column in measurements.csv |
| Loss definition | packet_lost and group PER with 100 target attempts; packet_index is per-file index after CFG removal; not the user's boot-aware sequence identity |

Use for experiment manifests, per-configuration loss/cost accounting and qualitative relative behavior. Frequency, CR/CRC, power, antenna and environment prevent direct RSSI/energy transfer. No calibrated numerical prior is approved.

## Yifan-DU — LOW COMPATIBILITY

[Repository](https://github.com/Yifan-DU/LoRa_RSSI_Measurement_Dataset), pinned tree `e8f7e776602b5c8219fb7a4763ba8608ea60a6ee`; all 42 repository blobs acquired and matched Git blob hashes. This includes README and auxiliary Car_Variance.txt, not 42 independent experimental campaigns. No license file was found: public access alone does not establish reuse/redistribution permission.

| Attribute | Verified or unresolved detail |
|---|---|
| Frequency | Not declared in inspected repository README/log files; do not infer 433/868 MHz |
| Hardware/chip/antenna | README names Dragino Mote with LoRa shield; filenames also include Libelium. Exact radio chip and antenna undocumented |
| Topology | LoRa device measurements; P2P versus LoRaWAN framing not sufficiently documented |
| Environment/mobility | Ground LoS, ground NLoS, underground NLoS; filenames include Move cases |
| SF/BW | Filenames span SF7–12, sampled files use 125 kHz; README naming supports bandwidth but does not prove a BW250 sweep |
| CR/power | CR unknown; filenames show powers including 1,5,7,14 dBm |
| Payload | Not provided in logs |
| RSSI/SNR | Text lines carry SNR and RSSI_PACKET, sometimes formatting variation; exact calibration/API not supplied |
| Loss | No authoritative transmitted-attempt ledger; line numbering alone cannot establish PDR |

Use for parser exploration and LoS/NLoS/mobility methodology. Confirm license and missing PHY fields before any redistribution or numerical use. Do not train a packet-loss model from received-only signal samples.

## GPS signal-quality time series — LOW COMPATIBILITY

[Zenodo 13835721](https://zenodo.org/records/13835721), version 1.0.0, CC BY 4.0. dataset.csv contains 1,210 data rows and 12 columns; published MD5 and size match.

| Attribute | Verified or unresolved detail |
|---|---|
| Frequency/hardware/chip/antenna | Not supplied in the inspected landing metadata or CSV |
| Topology | Moving devices and three gateways; MAC framing not established from this file |
| Environment/mobility | Sálvora Archipelago, Galicia, Spain; mobile GPS-equipped devices |
| SF/BW/CR/power | SF present; BW, CR and TX power absent |
| Payload | Not supplied |
| RSSI/SNR | Three gateway-specific RSSI/SNR pairs; measurement/calibration details unavailable |
| GPS/time | Device ID, timestamp, SF, latitude/longitude/altitude |
| Loss | No TX sequence/attempt denominator; missing gateway values do not define whole-link loss |

Use for route/GPS time-series and multi-gateway missingness methodology. Do not turn gateway non-observation into the user's P2P attempt loss or treat three gateway rows as independent attempts.

## LoED — LOW COMPATIBILITY

[Zenodo 4121430](https://zenodo.org/records/4121430), CC BY 4.0. Six-day sample ZIP (11,667,218 bytes), README, parser source and two-page dataset paper acquired; source MD5 checks pass. Full 398,334,263-byte archive and large rendered notebook were intentionally not acquired because the sample suffices.

| Attribute | Verified or unresolved detail |
|---|---|
| Frequency | EU-band frequencies recorded in Hz; inspected sample includes 867.3 MHz |
| Hardware/chip/antenna | Nine Cisco, Multitech and Kerlink gateways; end-device radio chips and antenna parameters not uniformly known |
| Topology | Multi-gateway LoRaWAN, not a single P2P link |
| Environment/mobility | Dense urban London indoor/outdoor gateways; device mobility not consistently labeled |
| SF/BW/CR/power | SF, bandwidth and code_rate logged; TX power absent |
| Payload | Raw physical payload plus size field (sample can contain −1); LoRaWAN overhead differs |
| RSSI/SNR | Gateway-reported per-reception metrics with CRC status |
| Loss | Frame counter, device address and gateway present; resets, deduplication, multiple gateways and unknown transmission schedules prevent naive sequence-gap PDR |

Use for real traffic variability, robust parser tests and gateway deduplication methodology. Do not pool receptions across gateways as packet attempts for 433 MHz learning.

## LoRaIQ — REFERENCE ONLY for this controller

[Zenodo 20341802](https://zenodo.org/records/20341802), landing version v2, CC BY 4.0. Verified dataset.csv (28,253,049 bytes, 114,147 receiver-frame rows), receiver locations and loader script acquired. **sigmfs.zip (71,002,741,525 bytes) was not downloaded.** Received-frame metadata rows are not unique transmitted attempts.

| Attribute | Verified or unresolved detail |
|---|---|
| Frequency | 862.5 MHz (fc column is 862.5, not 862500000) |
| Hardware/chip/antenna | Four USRP-2920 RRHs with Raspberry Pi 5 and Quectel L80; transmitter chip/antenna not established in inspected metadata |
| Topology | IQ capture by multiple RRHs, not SX1278 packet logger or LoRaWAN loss ledger |
| Environment/mobility | EPFL campus, pedestrian and UAV; indoor, LoS, partial LoS and NLoS labels |
| SF/BW/CR/power | SF7/10; BW125/250; CR4/5 (cr column index=1); 14 dBm per description |
| Payload | 7-byte pedestrian / 19-byte UAV per description; base 64 payload column |
| RSSI/SNR | Estimated SNR and CFO; no directly equivalent SX1278 RSSI column |
| Loss | Multiple receiver observations per transmission_idx; capture/demodulation selection, no complete acknowledged-attempt ledger |

Use for mobility annotation and metadata design only. No need for raw IQ for this packet-level RL project. A loader script was inspected as text and was not executed.

## Admission rule

Before any external numerical warm-start, specify mapping, units, missingness, antenna/RSSI correction, transmission denominator and independent validation on the user's domain; cap prior strength and compare with no-transfer baseline. Unknown fields remain unknown. No source currently earns HIGH COMPATIBILITY for direct numerical transfer. The same-frequency multistory paper is useful hardware methodology but does not supply this controller's missing multi-action experiment outcomes.
