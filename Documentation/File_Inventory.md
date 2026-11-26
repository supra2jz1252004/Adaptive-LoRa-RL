# Discovered file inventory

Search scope: recursively enumerated the two explicitly related directories `OneDrive/Desktop/LoRa_Dataset` and `OneDrive/Desktop/IoT/LoRa with RL`. No machine-wide claim of finding every LoRa file is made. Twelve original files were found. The latest supplied recorder/dataset and the wireless TX/RX are the current candidates based on timestamp and capabilities; flashed-device identity remains unknown.

| Discovered source | Bytes | Modified local | Preserved project location |
|---|---|---|---|
| C:\Users\Supratim Das\OneDrive\Desktop\LoRa_Dataset\dataset_recorder.py | 43163 | 2026-09-12T20:16:40.973569 | Firmware/Stable_Backup/LoRa_Dataset/dataset_recorder.py |
| C:\Users\Supratim Das\OneDrive\Desktop\LoRa_Dataset\indoor_dataset.csv | 133916 | 2026-09-12T20:56:36.254965 | Data/Raw/indoor_dataset.csv |
| C:\Users\Supratim Das\OneDrive\Desktop\LoRa_Dataset\test_receiver.py | 285 | 2026-09-11T19:48:24.208396 | Firmware/Stable_Backup/LoRa_Dataset/test_receiver.py |
| C:\Users\Supratim Das\OneDrive\Desktop\IoT\LoRa with RL\ESP32_BT_Test\ESP32_BT_Test.ino | 482 | 2026-09-03T23:45:27.926473 | Firmware/Stable_Backup/LoRa with RL/ESP32_BT_Test/ESP32_BT_Test.ino |
| C:\Users\Supratim Das\OneDrive\Desktop\IoT\LoRa with RL\ESP32_Test\ESP32_Test.ino | 133 | 2026-09-03T23:31:43.438343 | Firmware/Stable_Backup/LoRa with RL/ESP32_Test/ESP32_Test.ino |
| C:\Users\Supratim Das\OneDrive\Desktop\IoT\LoRa with RL\ESP32_WiFi_Test\ESP32_WiFi_Test.ino | 474 | 2026-09-03T23:39:34.353808 | Firmware/Stable_Backup/LoRa with RL/ESP32_WiFi_Test/ESP32_WiFi_Test.ino |
| C:\Users\Supratim Das\OneDrive\Desktop\IoT\LoRa with RL\NEO6M_Test\NEO6M_Test.ino | 2863 | 2026-09-10T22:58:51.393023 | Firmware/Stable_Backup/LoRa with RL/NEO6M_Test/NEO6M_Test.ino |
| C:\Users\Supratim Das\OneDrive\Desktop\IoT\LoRa with RL\Receiver\Receiver.ino | 5615 | 2026-09-11T19:36:11.810519 | Firmware/Stable_Backup/LoRa with RL/Receiver/Receiver.ino |
| C:\Users\Supratim Das\OneDrive\Desktop\IoT\LoRa with RL\Receiver_WirelessConfig\Receiver_WirelessConfig.ino | 12189 | 2026-09-12T14:47:36.636000 | Firmware/Stable_Backup/LoRa with RL/Receiver_WirelessConfig/Receiver_WirelessConfig.ino |
| C:\Users\Supratim Das\OneDrive\Desktop\IoT\LoRa with RL\SX1278_Test\SX1278_Test.ino | 1043 | 2026-09-08T15:30:53.698831 | Firmware/Stable_Backup/LoRa with RL/SX1278_Test/SX1278_Test.ino |
| C:\Users\Supratim Das\OneDrive\Desktop\IoT\LoRa with RL\Transmitter\Transmitter.ino | 6196 | 2026-09-11T22:52:46.546793 | Firmware/Stable_Backup/LoRa with RL/Transmitter/Transmitter.ino |
| C:\Users\Supratim Das\OneDrive\Desktop\IoT\LoRa with RL\Transmitter_WirelessConfig\Transmitter_WirelessConfig.ino | 9233 | 2026-09-12T14:47:41.078000 | Firmware/Stable_Backup/LoRa with RL/Transmitter_WirelessConfig/Transmitter_WirelessConfig.ino |

Full SHA-256 values are in `source_inventory.csv` and `source_inventory.json`. Original request text is preserved separately in `Original_Project_Request.txt` as the user's scope specification. Installed-library support snapshots are separately identified in `installed_library_inventory.json`. No source sketch, original recorder or original CSV was edited.

Alternative `Transmitter.ino` / `Receiver.ino` are older fixed-configuration sketches, default SF7/125/4/5/10. The transmitter's comment says changed to 17 dBm but its actual constant is 10; constants take precedence over comments. Test sketches cover LED, Wi-Fi, Bluetooth, SX127x register access and GPS, and `test_receiver.py` is a small serial DATA viewer. These are backups, not alternate active entry points.
