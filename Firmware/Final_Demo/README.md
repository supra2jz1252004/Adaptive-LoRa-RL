# Final demo firmware1.0.0 — NOT FLASHED

TX tag0x6e8bf168; RX tag0x4e14c1d0. Build/source/image hashes and toolchain details: manifest.json. TX merged SHA256 `ac17ddd92e117d8d67867692dbf07642d1d7d90ddb787349780cf0e1c0c0b4a9`; RX merged SHA256 `2fc277196b7ab9e7b8033d0aacc6313151ec999208bd1f29413406ff3790e8d0`.

Two experimental candidates: #1 SF7 and #25 SF9;125kHz/CR4/5/10dBm,433.92MHz,CRC,explicit header,8-symbol preamble,sync0x12. Default passive receive/disarmed; no unsolicited RF on boot. Use the Shared library and the pinned project Phase3_Validation/LoRa_0.8.0_ldro1 library. Do not patch installed Arduino libraries.

SPI wiring: SCK18,MISO19,MOSI23,NSS5,RST14,DIO0 26; correct3.3V radio power/common ground. No GPS dependency. Watchdog and nonblocking bounded serial queue are new and need physical validation. Do not assume compile success or register settings certify RF output.

READ emits identity only. RX ARM requests an explicitly bounded RF session on both nodes; SWITCH config txn lease_ms starts a coordinated trial; STOP reverts/disarms locally only. TX USB control is disabled except READ/STOP. RF DATA/control uses the fixed paired108-byte protocol; old firmware is wire-incompatible. Both boards must run the matching pair before an approved new-protocol RF trial.

Builds contains app,bootloader,partition,boot_app0 and merged images. Fresh exact-board backup and explicit flash approval are required. No auto-upload launcher exists. See ../../Documentation/Final_Hardware_Approval_Plan.md and ../../HARDWARE_RECOVERY_GUIDE.md.

Offline reproduction: .venv\Scripts\python.exe -B Tools\Diagnostics\build_final_firmware.py --output <new-build-directory>. This validates packaged source hashes and invokes compile only, never upload or board discovery.
