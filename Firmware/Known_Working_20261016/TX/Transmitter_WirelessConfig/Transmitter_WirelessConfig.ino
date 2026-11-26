#include <SPI.h>
#include <LoRa.h>
#include <TinyGPSPlus.h>

// =====================================================
// Pins
// =====================================================
#define LORA_SS    5
#define LORA_RST   14
#define LORA_DIO0  26

#define GPS_RX 16   // ESP32 RX <- GPS TX
#define GPS_TX 17   // ESP32 TX -> GPS RX

// =====================================================
// DATA configuration (changes wirelessly at runtime)
// =====================================================
int currentSF = 7;
long currentBW = 125E3;
int currentCR = 5;          // 5 = 4/5, 7 = 4/7
int currentTxPower = 10;

// =====================================================
// Fixed control channel used ONLY between data packets.
// This lets RX and TX exchange configuration commands even
// when the next DATA configuration uses a different SF/BW/CR.
// =====================================================
const int CONTROL_SF = 9;
const long CONTROL_BW = 125E3;
const int CONTROL_CR = 5;
const int CONTROL_POWER = 17;
const unsigned long CONTROL_LISTEN_MS = 450;
const unsigned long COMMIT_WAIT_MS = 1600;

// =====================================================
// Timing / objects
// =====================================================
const unsigned long SEND_INTERVAL = 2000;

TinyGPSPlus gps;
HardwareSerial gpsSerial(2);

unsigned long packetNumber = 1;
unsigned long previousSendTime = 0;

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

void readGPS() {
  while (gpsSerial.available() > 0) {
    gps.encode(gpsSerial.read());
  }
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
  LoRa.setTxPower(currentTxPower);
  LoRa.setSyncWord(0x12);
  LoRa.enableCrc();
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
    readGPS();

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

// =====================================================
// Wireless configuration handshake
// RX sends CFG on the fixed control channel after receiving DATA.
// =====================================================
void checkForWirelessConfig() {
  applyControlConfig();
  LoRa.receive();

  unsigned long start = millis();

  while (millis() - start < CONTROL_LISTEN_MS) {
    readGPS();

    int packetSize = LoRa.parsePacket();
    if (!packetSize) {
      delay(2);
      continue;
    }

    String message = "";
    while (LoRa.available()) message += (char)LoRa.read();
    message.trim();

    // CFG,ID,SF,BW_KHZ,CR,POWER
    if (!message.startsWith("CFG,")) continue;

    unsigned long configId = getField(message, 1).toInt();
    int newSF = getField(message, 2).toInt();
    int newBW = getField(message, 3).toInt();
    int newCR = getField(message, 4).toInt();
    int newPower = getField(message, 5).toInt();

    if (!validConfig(newSF, newBW, newCR, newPower)) {
      sendControlMessage("REJECT," + String(configId), 2);
      applyDataConfig();
      return;
    }

    Serial.println();
    Serial.print("Configuration request received: ");
    Serial.println(message);

    // Stage 1: tell receiver that the request was received.
    sendControlMessage("READY," + String(configId), 2);

    // Stage 2: do NOT switch until receiver sends COMMIT.
    LoRa.receive();
    unsigned long commitStart = millis();
    bool committed = false;

    while (millis() - commitStart < COMMIT_WAIT_MS) {
      readGPS();

      int size = LoRa.parsePacket();
      if (!size) {
        delay(2);
        continue;
      }

      String response = "";
      while (LoRa.available()) response += (char)LoRa.read();
      response.trim();

      if (response.startsWith("COMMIT,")) {
        unsigned long commitId = getField(response, 1).toInt();
        if (commitId == configId) {
          committed = true;
          break;
        }
      }
    }

    if (!committed) {
      Serial.println("Config cancelled: COMMIT not received.");
      applyDataConfig();
      return;
    }

    // Allow duplicate COMMIT copies to finish, then confirm.
    delay(250);
    sendControlMessage("DONE," + String(configId), 3);

    // Now change the DATA settings.
    currentSF = newSF;
    currentBW = (long)newBW * 1000L;
    currentCR = newCR;
    currentTxPower = newPower;

    delay(250);
    applyDataConfig();

    Serial.println("*** NEW DATA CONFIG APPLIED ***");
    Serial.print("SF="); Serial.print(currentSF);
    Serial.print(" BW="); Serial.print(currentBW / 1000);
    Serial.print(" CR=4/"); Serial.print(currentCR);
    Serial.print(" P="); Serial.print(currentTxPower);
    Serial.println(" dBm");
    Serial.println();
    return;
  }

  // No configuration request this cycle.
  applyDataConfig();
}

// =====================================================
// Setup
// =====================================================
void setup() {
  Serial.begin(115200);
  delay(1000);

  Serial.println();
  Serial.println("=====================================");
  Serial.println("LoRa + GPS Transmitter Starting...");
  Serial.println("Wireless configuration ENABLED");
  Serial.println("=====================================");

  gpsSerial.begin(9600, SERIAL_8N1, GPS_RX, GPS_TX);

  SPI.begin(18, 19, 23, LORA_SS);
  LoRa.setPins(LORA_SS, LORA_RST, LORA_DIO0);

  if (!LoRa.begin(433E6)) {
    Serial.println("LoRa initialization FAILED!");
    while (true) delay(1000);
  }

  applyDataConfig();

  Serial.println("LoRa initialized successfully.");
  Serial.println("Packet format is unchanged for the Python recorder.");
  Serial.println();
}

// =====================================================
// Loop
// =====================================================
void loop() {
  readGPS();

  if (millis() - previousSendTime >= SEND_INTERVAL) {
    previousSendTime = millis();
    sendLoRaPacket();
    checkForWirelessConfig();
  }
}

// =====================================================
// DATA packet
// =====================================================
void sendLoRaPacket() {
  bool gpsFix = gps.location.isValid() && gps.location.age() < 5000;

  double latitude = 0;
  double longitude = 0;
  int satellites = 0;

  if (gpsFix) {
    latitude = gps.location.lat();
    longitude = gps.location.lng();
  }

  if (gps.satellites.isValid()) satellites = gps.satellites.value();

  Serial.println("-------------------------------------");
  Serial.print("Sending Packet: "); Serial.println(packetNumber);
  Serial.print("SF: "); Serial.println(currentSF);
  Serial.print("Bandwidth: "); Serial.print(currentBW / 1000); Serial.println(" kHz");
  Serial.print("Coding Rate: 4/"); Serial.println(currentCR);
  Serial.print("TX Power: "); Serial.print(currentTxPower); Serial.println(" dBm");

  if (gpsFix) {
    Serial.println("GPS Status: FIX");
    Serial.print("Latitude: "); Serial.println(latitude, 6);
    Serial.print("Longitude: "); Serial.println(longitude, 6);
  } else {
    Serial.println("GPS Status: NO FIX");
  }

  Serial.print("Satellites: "); Serial.println(satellites);

  // Existing format preserved:
  // PKT,ID,SF,BW,CR,TXPOWER,GPSFIX,LAT,LON,SATELLITES
  applyDataConfig();
  LoRa.beginPacket();
  LoRa.print("PKT,");
  LoRa.print(packetNumber);
  LoRa.print(",");
  LoRa.print(currentSF);
  LoRa.print(",");
  LoRa.print(currentBW / 1000);
  LoRa.print(",");
  LoRa.print(currentCR);
  LoRa.print(",");
  LoRa.print(currentTxPower);
  LoRa.print(",");

  if (gpsFix) {
    LoRa.print("1,");
    LoRa.print(latitude, 6);
    LoRa.print(",");
    LoRa.print(longitude, 6);
  } else {
    LoRa.print("0,NA,NA");
  }

  LoRa.print(",");
  LoRa.print(satellites);
  LoRa.endPacket();

  Serial.println("Packet sent successfully.");
  packetNumber++;
}
