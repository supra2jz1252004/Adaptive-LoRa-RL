# Hardware and environment

Phase 0 audit, 12 September 2026. No device was flashed, opened over serial, or physically inspected.

User-specified hardware: two ESP32 boards, each with SX1278/Ra-02 and a 433 MHz antenna; a NEO-6M GPS breakout and power bank on mobile TX; fixed RX connected by USB to a Windows laptop. Exact ESP32 board revision, Ra-02 revision, antenna gain/type, breakout supply specifications and regulator current capability are not inferable from the source. SPI register 0x42=0x12 identifies the SX127x family, not uniquely an SX1278 or board model.

| Connection | ESP32 pin | Evidence |
|---|---:|---|
| LoRa SCK | GPIO18 | Both wireless sketches `SPI.begin(18,19,23,LORA_SS)` |
| LoRa MISO | GPIO19 | Both sketches |
| LoRa MOSI | GPIO23 | Both sketches |
| LoRa NSS/CS | GPIO5 | Both sketches |
| LoRa RST | GPIO14 | Both sketches |
| LoRa DIO0 | GPIO26 | Both sketches; polling is used, no receive callback attached |
| LoRa VCC | 3V3 | User wiring; never connect the bare Ra-02 supply to 5 V |
| LoRa GND | GND | User wiring |
| LoRa DIO1 | Unused | User wiring; not referenced by sketches |
| GPS TX | GPIO16, ESP32 RX | TX GPS_RX definition |
| GPS RX | GPIO17, ESP32 TX | TX GPS_TX definition |
| GPS GND | GND | User wiring |
| GPS VCC | Suitable 5V/VIN **only for the specified breakout** | User wiring; verify breakout regulator and logic levels before wiring |

GPS uses UART2 at 9600 baud, 8N1. USB serial uses 115200 baud. Pins, frequency and original code are unchanged.

## Software discovered

Arduino user directory from `.arduinoIDE/arduino-cli.yaml`: `C:\Users\Supratim Das\OneDrive\Documents\Arduino`. Installed LoRa `library.properties` reports 0.8.0, author Sandeep Mistry; TinyGPSPlus reports 1.0.3, author Mikal Hart. SPI and HardwareSerial come from the ESP32 Arduino core. The core version and active IDE board selection could not be verified: the Arduino 15 directory was inaccessible, and arduino-cli was not on PATH. These installed library versions are candidates for reproducing the build, not proof of the versions used for previously flashed binaries.

`C:\Python313\python.exe` exists but its `pip show pyserial` reported no installed pyserial. The original working recorder may have used another interpreter. Record its interpreter path and `python -m pip freeze` before choosing production requirements. Tkinter is part of an appropriate Windows Python installation; the only nonstandard import in the original recorder is `serial` (pyserial). Audit scripts and recorder characterization tests use Python standard library only. Research PDF inspection used bundled pypdf; it is not a runtime requirement for the controller.

## Later physical checks

1. With power disconnected, verify each wire against the table, supply polarity and antenna connection.
2. Record board/module markings, antenna orientation, receiver position and supply arrangement. Take board photographs for the laboratory log.
3. Identify the ESP32 board selection, core version, library paths and recorder Python interpreter. Do not upgrade to solve an unconfirmed problem.
4. After Phase 0 review, connect RX alone and identify its COM port in Device Manager; close every other owner of that port. Opening serial may reset RX.
5. During passive HIL, capture boot text, `STATUS` and ten DATA lines. Confirm actual radio registers, including preamble and RegModemConfig 3 LDRO, on both nodes using a separately reviewed diagnostic build.

The known COM3 setting is hardcoded in the backup recorder and is not a reliable permanent port identity. No new RF collection is required to review Phase 0. Confirm the actual experiment jurisdiction, campus permission and permitted frequency/power/channel occupancy before later transmit experiments; this audit does not certify radio compliance or silently alter 433 MHz.
