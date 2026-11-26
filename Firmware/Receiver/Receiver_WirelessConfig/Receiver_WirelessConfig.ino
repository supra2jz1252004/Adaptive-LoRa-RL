#include <SPI.h>
#include <LoRa.h>

// =====================================================
// LoRa Pins
// =====================================================
#define LORA_SS    5
#define LORA_RST   14
#define LORA_DIO0  26

// =====================================================
// Current DATA configuration
// =====================================================
int currentSF = 7;
long currentBW = 125E3;
int currentCR = 5;
int currentTxPower = 10;   // mobile transmitter's current power

// Fixed control channel. Must match Transmitter_WirelessConfig.ino.
const int CONTROL_SF = 9;
const long CONTROL_BW = 125E3;
const int CONTROL_CR = 5;
const int CONTROL_POWER = 17;

// =====================================================
// Pending config / matrix state
// =====================================================
bool configPending = false;
unsigned long pendingConfigId = 0;
int pendingSF = 7;
int pendingBW = 125;
int pendingCR = 5;
int pendingPower = 10;

// Configuration #1 is the default:
// SF7, BW125, CR4/5, 10 dBm
int currentMatrixIndex = 1;

String serialCommand = "";

// =====================================================
// Helpers
// =====================================================
String getField(String data, int index) {
  int field = 0;
  int start = 0;

  for (int i = 0; i <= data.length(); i++) {
    if (i == data.length() || data.charAt(i) == ',') {
      if (field == index) return data.substring(start, i);
      field++;
      start = i + 1;
    }
  }

  return "";
}

bool validConfig(int sf, int bwKHz, int cr, int power) {
  return (sf >= 7 && sf <= 12) &&
         (bwKHz == 125 || bwKHz == 250) &&
         (cr == 5 || cr == 7) &&
         (power == 10 || power == 14 || power == 17);
}

void applyDataConfig() {
  LoRa.idle();
  LoRa.setSpreadingFactor(currentSF);
  LoRa.setSignalBandwidth(currentBW);
  LoRa.setCodingRate4(currentCR);
  LoRa.setSyncWord(0x12);
  LoRa.enableCrc();
  LoRa.receive();
}

void applyControlConfig() {
  LoRa.idle();
  LoRa.setSpreadingFactor(CONTROL_SF);
  LoRa.setSignalBandwidth(CONTROL_BW);
  LoRa.setCodingRate4(CONTROL_CR);
  LoRa.setTxPower(CONTROL_POWER);
  LoRa.setSyncWord(0x12);
  LoRa.enableCrc();
}

void sendControlMessage(const String &message, int copies) {
  for (int i = 0; i < copies; i++) {
    LoRa.idle();
    LoRa.beginPacket();
    LoRa.print(message);
    LoRa.endPacket();
    delay(45);
  }
}

bool waitForControlMessage(const String &prefix, unsigned long id, unsigned long timeoutMs) {
  LoRa.receive();
  unsigned long start = millis();

  while (millis() - start < timeoutMs) {
    int packetSize = LoRa.parsePacket();
    if (!packetSize) {
      delay(2);
      continue;
    }

    String message = "";
    while (LoRa.available()) message += (char)LoRa.read();
    message.trim();

    if (message.startsWith(prefix + ",")) {
      unsigned long receivedId = getField(message, 1).toInt();
      if (receivedId == id) return true;
    }
  }

  return false;
}

void printCurrentConfig() {
  Serial.print("CONFIG_STATUS,");
  Serial.print(currentMatrixIndex);
  Serial.print(",");
  Serial.print(currentSF);
  Serial.print(",");
  Serial.print(currentBW / 1000);
  Serial.print(",");
  Serial.print(currentCR);
  Serial.print(",");
  Serial.println(currentTxPower);
}

// =====================================================
// 72-run indoor matrix
// Order:
// SF 7..12
//   BW 125,250
//     CR 4/5,4/7
//       Power 10,14,17
// Power changes fastest.
// =====================================================
void loadMatrixConfig(int index) {
  if (index < 1 || index > 72) {
    Serial.println("CONFIG_ERROR,Matrix index must be 1..72");
    return;
  }

  int x = index - 1;
  const int powers[3] = {10, 14, 17};
  const int crs[2] = {5, 7};
  const int bws[2] = {125, 250};

  int powerIndex = x % 3;
  x /= 3;
  int crIndex = x % 2;
  x /= 2;
  int bwIndex = x % 2;
  x /= 2;
  int sfIndex = x % 6;

  pendingSF = 7 + sfIndex;
  pendingBW = bws[bwIndex];
  pendingCR = crs[crIndex];
  pendingPower = powers[powerIndex];

  pendingConfigId++;
  if (pendingConfigId == 0) pendingConfigId = 1;

  configPending = true;
  currentMatrixIndex = index;

  Serial.print("CONFIG_QUEUED,");
  Serial.print(index);
  Serial.print(",");
  Serial.print(pendingSF);
  Serial.print(",");
  Serial.print(pendingBW);
  Serial.print(",");
  Serial.print(pendingCR);
  Serial.print(",");
  Serial.println(pendingPower);
}

void queueCustomConfig(int sf, int bw, int cr, int power) {
  if (!validConfig(sf, bw, cr, power)) {
    Serial.println("CONFIG_ERROR,Invalid values");
    return;
  }

  pendingSF = sf;
  pendingBW = bw;
  pendingCR = cr;
  pendingPower = power;

  pendingConfigId++;
  if (pendingConfigId == 0) pendingConfigId = 1;

  configPending = true;

  Serial.print("CONFIG_QUEUED,CUSTOM,");
  Serial.print(sf); Serial.print(",");
  Serial.print(bw); Serial.print(",");
  Serial.print(cr); Serial.print(",");
  Serial.println(power);
}

// =====================================================
// Commands sent from PC over the same COM port
// NEXT
// SET,17
// CFG,7,125,5,14
// STATUS
// =====================================================
void handleUSBCommand(String cmd) {
  cmd.trim();
  if (cmd.length() == 0) return;

  if (cmd == "NEXT") {
    if (configPending) {
      Serial.println("CONFIG_ERROR,A configuration is already pending");
      return;
    }
    if (currentMatrixIndex >= 72) {
      Serial.println("CONFIG_ERROR,Already at matrix configuration 72");
      return;
    }
    loadMatrixConfig(currentMatrixIndex + 1);
    return;
  }

  if (cmd == "STATUS") {
    printCurrentConfig();
    return;
  }

  if (cmd.startsWith("SET,")) {
    if (configPending) {
      Serial.println("CONFIG_ERROR,A configuration is already pending");
      return;
    }
    loadMatrixConfig(getField(cmd, 1).toInt());
    return;
  }

  if (cmd.startsWith("CFG,")) {
    if (configPending) {
      Serial.println("CONFIG_ERROR,A configuration is already pending");
      return;
    }
    int sf = getField(cmd, 1).toInt();
    int bw = getField(cmd, 2).toInt();
    int cr = getField(cmd, 3).toInt();
    int power = getField(cmd, 4).toInt();
    queueCustomConfig(sf, bw, cr, power);
    return;
  }

  Serial.print("CONFIG_ERROR,Unknown command: ");
  Serial.println(cmd);
}

void readUSBCommands() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\r') continue;

    if (c == '\n') {
      handleUSBCommand(serialCommand);
      serialCommand = "";
    } else {
      serialCommand += c;
      if (serialCommand.length() > 100) serialCommand = "";
    }
  }
}

// =====================================================
// Wireless config handshake
// Called immediately after a DATA packet is received.
// =====================================================
bool tryPendingConfig() {
  if (!configPending) return false;

  applyControlConfig();
  delay(20);

  String cfg = "CFG," + String(pendingConfigId) + "," +
               String(pendingSF) + "," +
               String(pendingBW) + "," +
               String(pendingCR) + "," +
               String(pendingPower);

  sendControlMessage(cfg, 1);
  Serial.print("CONFIG_SENT,");
  Serial.println(pendingConfigId);

  if (!waitForControlMessage("READY", pendingConfigId, 1600)) {
    Serial.print("CONFIG_RETRY_NO_READY,");
    Serial.println(pendingConfigId);
    applyDataConfig();
    return false;
  }

  // Send COMMIT several times for reliability.
  String commit = "COMMIT," + String(pendingConfigId);
  sendControlMessage(commit, 3);

  bool gotDone = waitForControlMessage("DONE", pendingConfigId, 1800);

  if (!gotDone) {
    // READY was received and COMMIT was transmitted three times.
    // The transmitter will usually have switched; apply the same target
    // locally so both sides do not remain deliberately mismatched.
    Serial.print("CONFIG_WARNING,DONE not heard; applying target,");
    Serial.println(pendingConfigId);
  }

  currentSF = pendingSF;
  currentBW = (long)pendingBW * 1000L;
  currentCR = pendingCR;
  currentTxPower = pendingPower;
  configPending = false;

  applyDataConfig();

  Serial.print(gotDone ? "CONFIG_SYNCED," : "CONFIG_APPLIED_UNCONFIRMED,");
  Serial.print(currentMatrixIndex);
  Serial.print(",");
  Serial.print(currentSF);
  Serial.print(",");
  Serial.print(currentBW / 1000);
  Serial.print(",");
  Serial.print(currentCR);
  Serial.print(",");
  Serial.println(currentTxPower);

  return gotDone;
}

// =====================================================
// Setup
// =====================================================
void setup() {
  Serial.begin(115200);
  delay(1000);

  Serial.println();
  Serial.println("====================================");
  Serial.println("LoRa GPS Receiver Starting...");
  Serial.println("Wireless configuration ENABLED");
  Serial.println("====================================");

  SPI.begin(18, 19, 23, LORA_SS);
  LoRa.setPins(LORA_SS, LORA_RST, LORA_DIO0);

  if (!LoRa.begin(433E6)) {
    Serial.println("LoRa initialization FAILED!");
    while (true) delay(1000);
  }

  applyDataConfig();

  Serial.println("LoRa Receiver Ready!");
  Serial.println("Commands: NEXT | SET,<1-72> | CFG,<SF>,<BW>,<CR>,<POWER> | STATUS");
  printCurrentConfig();
  Serial.println();
}

// =====================================================
// Loop
// =====================================================
void loop() {
  readUSBCommands();

  int packetSize = LoRa.parsePacket();
  if (!packetSize) return;

  String message = "";
  while (LoRa.available()) message += (char)LoRa.read();

  if (!message.startsWith("PKT,")) {
    Serial.print("Unknown packet received: ");
    Serial.println(message);
    return;
  }

  // PKT,ID,SF,BW,CR,TXPOWER,GPSFIX,LAT,LON,SATELLITES
  String packetID   = getField(message, 1);
  String sf         = getField(message, 2);
  String bandwidth  = getField(message, 3);
  String cr         = getField(message, 4);
  String txPower    = getField(message, 5);
  String gpsFix     = getField(message, 6);
  String latitude   = getField(message, 7);
  String longitude  = getField(message, 8);
  String satellites = getField(message, 9);

  int rssi = LoRa.packetRssi();
  float snr = LoRa.packetSnr();

  // Human-readable output
  Serial.println("====================================");
  Serial.print("Packet ID: "); Serial.println(packetID);
  Serial.println();
  Serial.println("--- TRANSMITTER DATA ---");
  Serial.print("Spreading Factor: SF"); Serial.println(sf);
  Serial.print("Bandwidth: "); Serial.print(bandwidth); Serial.println(" kHz");
  Serial.print("Coding Rate: 4/"); Serial.println(cr);
  Serial.print("TX Power: "); Serial.print(txPower); Serial.println(" dBm");
  Serial.println();
  Serial.println("--- GPS DATA ---");

  if (gpsFix == "1") {
    Serial.println("GPS Status: FIX");
    Serial.print("Latitude: "); Serial.println(latitude);
    Serial.print("Longitude: "); Serial.println(longitude);
  } else {
    Serial.println("GPS Status: NO FIX");
    Serial.println("Latitude: N/A");
    Serial.println("Longitude: N/A");
  }

  Serial.print("Satellites: "); Serial.println(satellites);
  Serial.println();
  Serial.println("--- RECEIVER DATA ---");
  Serial.print("RSSI: "); Serial.print(rssi); Serial.println(" dBm");
  Serial.print("SNR: "); Serial.print(snr); Serial.println(" dB");
  Serial.println("====================================");

  // Existing machine-readable format preserved EXACTLY.
  Serial.print("DATA,");
  Serial.print(packetID); Serial.print(",");
  Serial.print(sf); Serial.print(",");
  Serial.print(bandwidth); Serial.print(",");
  Serial.print(cr); Serial.print(",");
  Serial.print(txPower); Serial.print(",");
  Serial.print(gpsFix); Serial.print(",");
  Serial.print(latitude); Serial.print(",");
  Serial.print(longitude); Serial.print(",");
  Serial.print(satellites); Serial.print(",");
  Serial.print(rssi); Serial.print(",");
  Serial.println(snr);
  Serial.println();

  // Safest moment to change settings: the mobile transmitter has just
  // completed this DATA transmission and is listening on the control channel.
  if (configPending) tryPendingConfig();
}
