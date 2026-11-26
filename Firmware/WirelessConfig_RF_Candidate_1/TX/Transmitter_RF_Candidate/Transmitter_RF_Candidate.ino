#include "CandidateRadio.h"
#include <TinyGPSPlus.h>

// Derivative of the preserved WirelessConfig TX: identical SPI/GPS pins and PKT format.
TinyGPSPlus gps;
HardwareSerial gpsSerial(2);
static uint32_t packetNumber=1, transactionId=0;
static uint64_t previousSendTime=0, confirmDeadline=0;
static bool waitingConfirmation=false;
static unsigned targetProbes=0;

void readGPS() { for(int i=0;i<256 && gpsSerial.available();++i) gps.encode(gpsSerial.read()); }
void handleUSBCommand(const String &s) {
  bool wasArmed=armed;
  if(!baseCommand(s,"TX")) Serial.println("CONFIG_ERROR,COMMAND_NOT_SUPPORTED");
  if(armed && !wasArmed) { previousSendTime=nowMs(); waitingConfirmation=false; targetProbes=0; }
}
void printApplied() {
  Serial.println("*** NEW DATA CONFIG APPLIED ***");
  Serial.print("SF="); Serial.print(currentSF); Serial.println(" BW=125 CR=4/5 P=10 dBm");
}
void checkForWirelessConfig() {
  if(!active()) return;
  applyControlConfig(); uint64_t start=nowMs();
  // One control request, no internal retries. 900ms accommodates longest CFG.
  while(active() && nowMs()-start<900) {
    readGPS(); String s=receiveFrame();
    if(waitingConfirmation && idFrame(s,"CONFIRM",transactionId)) {
      delay(30);
      if(!sendControlMessage("ACCEPT,"+String(transactionId))) { fault("ACCEPT_FAILED"); return; }
      waitingConfirmation=false;
      Serial.println("RF_NOTICE,TARGET_CONFIRMED"); applyDataConfig(); return;
    }
    uint32_t id=0; int sf=0;
    if(!configFrame(s,id,sf) || switchUsed || waitingConfirmation || sf==currentSF) { delay(1); continue; }
    switchUsed=true; transactionId=id;
    Serial.print("Configuration request received: "); Serial.println(s);
    delay(30);
    if(!sendControlMessage("READY,"+String(id))) { fault("READY_FAILED"); return; }
    if(!waitForControlMessage("COMMIT",id,1500)) {
      Serial.println("Config cancelled: COMMIT not received."); fault("NO_COMMIT"); return;
    }
    delay(30);
    if(!sendControlMessage("DONE,"+String(id))) { fault("DONE_FAILED"); return; }
    currentSF=sf; currentMatrixIndex=sf==7?1:25; applyDataConfig(); printApplied();
    waitingConfirmation=true; targetProbes=0; confirmDeadline=nowMs()+45000;
    return;
  }
  if(active()) applyDataConfig();
}
bool sendLoRaPacket() {
  bool fix=gps.location.isValid() && gps.location.age()<5000;
  int satellites=gps.satellites.isValid()?gps.satellites.value():0;
  if(satellites<0 || satellites>99) satellites=0;
  String payload="PKT,"+String(packetNumber)+","+String(currentSF)+",125,5,10,";
  payload += fix ? "1,"+String(gps.location.lat(),6)+","+String(gps.location.lng(),6) : "0,NA,NA";
  payload += ","+String(satellites);
  if(payload.length()>MAX_PAYLOAD) { fault("DATA_TOO_LONG"); return false; }
  // A deferred send creates NO attempt marker or packet-ID gap.
  budget.refill(nowUs());
  uint32_t toa=airtimeUs(payload.length(),currentSF);
  if(budget.credit<toa+(toa+9)/10+15000) { Serial.println("RF_DEFER,DATA_BUDGET"); return false; }
  Serial.println("-------------------------------------");
  Serial.print("Sending Packet: "); Serial.println(packetNumber);
  Serial.print("SF: "); Serial.println(currentSF);
  Serial.println("Bandwidth: 125 kHz"); Serial.println("Coding Rate: 4/5");
  Serial.println("TX Power: 10 dBm");
  // A started attempt with no completion remains uncertain in the strict collector.
  if(!sendFrame(payload,currentSF,"DATA")) { fault("DATA_SEND_FAILED"); return false; }
  Serial.println("Packet sent successfully."); ++packetNumber;
  if(waitingConfirmation) ++targetProbes;
  return true;
}
void setup() {
  Serial.begin(115200);
  Serial.println("LoRa + GPS Transmitter Starting... RF candidate; DISARMED");
  beginRadio("TX"); gpsSerial.begin(9600,SERIAL_8N1,16,17);
}
void loop() {
  readGPS(); readUSBCommands(handleUSBCommand);
  if(!active()) return;
  if(waitingConfirmation && (nowMs()>=confirmDeadline || targetProbes>=3)) { fault("TARGET_CONFIRM_TIMEOUT"); return; }
  if(nowMs()-previousSendTime>=SEND_INTERVAL) {
    previousSendTime=nowMs();
    if(sendLoRaPacket()) checkForWirelessConfig();
  }
}
