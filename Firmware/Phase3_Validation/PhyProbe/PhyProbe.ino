// PHASE 3 OFFLINE CANDIDATE. Not compiled for ESP32 or physically validated.
// Same sketch on both nodes. Boots IDLE. No RF TX without ROLE,TX + ARM + SEND.
// No wireless configuration, autonomous selection, GPS, or durable attempt ledger.
#include <SPI.h>
#include <LoRa.h>
#include <esp_system.h>
#include <esp_timer.h>
#include <stdlib.h>

const int CS_PIN=5, RESET_PIN=14, DIO0_PIN=26;
const uint32_t TX_TIMEOUT_MS=10000;
enum Role { OFF, RX, TX };
Role role=OFF;
bool radioOK=false, armed=false, busy=false, batch=false;
int configId=1, sf=7, bw=125, cr=5, powerDbm=10;
uint32_t revision=0, sent=0, remaining=0, payloadSize=0, lastStartMs=0;
uint64_t commandUs=0;
char bootId[33],deviceId[13];
String input;
bool overflow=false;

uint8_t regRead(uint8_t address) {
  SPI.beginTransaction(SPISettings(8000000,MSBFIRST,SPI_MODE0));
  digitalWrite(CS_PIN,LOW);SPI.transfer(address & 0x7f);
  uint8_t value=SPI.transfer(0);digitalWrite(CS_PIN,HIGH);SPI.endTransaction();return value;
}
void stopRadio(const char* reason) {
  if(radioOK) LoRa.idle();
  if(busy) Serial.printf("TX_ABORTED,%s,%lu,%s\n",bootId,(unsigned long)sent,reason);
  armed=false;busy=false;batch=false;remaining=0;role=OFF;
  Serial.printf("STOPPED,%s\n",reason);
}
void readRegisters() {
  const uint8_t addresses[]={0x01,0x06,0x07,0x08,0x09,0x0b,0x0c,0x12,0x1d,0x1e,0x20,0x21,0x24,0x26,0x31,0x33,0x37,0x39,0x3b,0x40,0x42,0x4d};
  Serial.printf("STATE,%s,%s,%d,%lu,%d,%d,%d,%d,ROLE=%d\n",deviceId,bootId,configId,(unsigned long)revision,sf,bw,cr,powerDbm,(int)role);
  for(uint8_t address:addresses) Serial.printf("REG,%02x,%02x\n",address,regRead(address));
}
void configure(int id) {
  Role requestedRole=role;stopRadio("CONFIGURE");role=requestedRole;configId=id;int n=id-1;
  const int powers[]={10,14,17};powerDbm=powers[n%3];n/=3;cr=(n%2)?7:5;n/=2;bw=(n%2)?250:125;n/=2;sf=7+n;
  LoRa.setSpreadingFactor(sf);LoRa.setSignalBandwidth((long)bw*1000);
  LoRa.setCodingRate4(cr);LoRa.setTxPower(powerDbm);
  LoRa.setPreambleLength(8);LoRa.setSyncWord(0x12);LoRa.enableCrc();
  // receive(0) selects explicit header; idle again unless the user selected RX.
  LoRa.receive(0);if(role!=RX) LoRa.idle();revision++;readRegisters();
}
bool decimalId(const String& text,int& value) {
  if(text.length()<1 || text.length()>2)return false;
  for(unsigned int i=0;i<text.length();i++) if(text[i]<'0'||text[i]>'9')return false;
  value=text.toInt();return value>=1&&value<=72;
}
void command(String line) {
  if(line=="STOP") {stopRadio("USER");return;}
  if(!radioOK) {Serial.println("ERROR,RADIO_INIT_FAILED");return;}
  if(line=="READ") {readRegisters();return;}
  if(line=="ROLE,RX" || line=="ROLE,TX") {
    stopRadio("ROLE_CHANGE");role=line=="ROLE,RX"?RX:TX;
    if(role==RX) LoRa.receive(0);readRegisters();return;
  }
  if(line.startsWith("CFG,")) {
    int id=0;if(!decimalId(line.substring(4),id)) {stopRadio("INVALID_CFG");return;}
    configure(id);return;
  }
  if(line==String("ARM,")+bootId && role==TX && !busy && !batch) {
    armed=true;Serial.println("ARMED,ONE_BATCH_ONLY");return;
  }
  if(line=="SEND,32,3,10000" || line=="SEND,64,3,10000") {
    if(role!=TX || !armed || busy || batch) {stopRadio("NOT_ARMED_OR_BUSY");return;}
    armed=false;payloadSize=line.startsWith("SEND,32")?32:64;remaining=3;batch=true;
    // First send becomes due once the command returns to loop().
    lastStartMs=millis()-10000;Serial.println("BATCH_STARTED,3,10000");return;
  }
  stopRadio("INVALID_COMMAND");
}
void setup() {
  Serial.begin(115200);input.reserve(96);
  uint64_t mac=ESP.getEfuseMac();snprintf(deviceId,sizeof(deviceId),"%012llx",(unsigned long long)(mac&0xffffffffffffULL));
  snprintf(bootId,sizeof(bootId),"%08lx%08lx%08lx%08lx",(unsigned long)esp_random(),(unsigned long)esp_random(),(unsigned long)esp_random(),(unsigned long)esp_random());
  SPI.begin(18,19,23,CS_PIN);LoRa.setPins(CS_PIN,RESET_PIN,DIO0_PIN);
  radioOK=LoRa.begin(433000000);
  Serial.printf("BOOT,phase3-probe-0.1,%s,%s,RAM_ONLY,IDLE,NOT_A_DURABLE_LEDGER\n",deviceId,bootId);
  if(!radioOK) {Serial.println("ERROR,RADIO_INIT_FAILED");return;}
  // Capture reset-derived fields before configure() explicitly programs preamble.
  Serial.printf("POST_BEGIN_DEFAULTS,PRE_MSB=%02x,PRE_LSB=%02x,HOP=%02x,IQ=%02x,IQ2=%02x\n",regRead(0x20),regRead(0x21),regRead(0x24),regRead(0x33),regRead(0x3b));
  configure(1); // Explicit common baseline, no transmission.
}
void loop() {
  while(Serial.available()) {
    char c=(char)Serial.read();if(c=='\r')continue;
    if(c=='\n') {
      if(overflow)stopRadio("COMMAND_OVERFLOW");else command(input);
      input="";overflow=false;
    } else if(input.length()<95&&!overflow)input+=c;else overflow=true;
  }
  if(!radioOK)return;
  if(busy) {
    if(regRead(0x12)&0x08) {
      uint64_t doneUs=esp_timer_get_time();LoRa.idle();busy=false;
      Serial.printf("TX_DONE,%s,%lu,%llu,%llu,%llu,RAM_ONLY\n",bootId,(unsigned long)sent,(unsigned long long)commandUs,(unsigned long long)doneUs,(unsigned long long)(doneUs-commandUs));
      if(remaining==0) {batch=false;Serial.println("BATCH_FINISHED");}
    } else if((uint32_t)(millis()-lastStartMs)>=TX_TIMEOUT_MS) {
      Serial.printf("TX_TIMEOUT,%s,%lu\n",bootId,(unsigned long)sent);stopRadio("TX_TIMEOUT");
    }
  }
  if(batch&&!busy&&(uint32_t)(millis()-lastStartMs)>=10000) {
    uint8_t bytes[64];for(uint32_t i=0;i<payloadSize;i++)bytes[i]='P';
    if(!LoRa.beginPacket(false) || LoRa.write(bytes,payloadSize)!=payloadSize) {stopRadio("FIFO_ERROR");return;}
    // beginPacket clears stale TxDone through isTransmitting(); poll fresh IRQ.
    sent++;remaining--;lastStartMs=millis();commandUs=esp_timer_get_time();
    if(!LoRa.endPacket(true)) {stopRadio("SEND_COMMAND_FAILED");return;}
    busy=true;
    Serial.printf("TX_COMMAND,%s,%lu,%d,%lu,%lu,%llu,RAM_ONLY\n",bootId,(unsigned long)sent,configId,(unsigned long)revision,(unsigned long)payloadSize,(unsigned long long)commandUs);
  }
  if(role==RX) {
    int count=LoRa.parsePacket(0);
    if(count) {
      uint64_t observed=esp_timer_get_time();
      Serial.printf("RX,%s,%d,%llu,%d,%d,%.2f,HEX=",bootId,configId,(unsigned long long)observed,count,LoRa.packetRssi(),LoRa.packetSnr());
      while(LoRa.available())Serial.printf("%02x",LoRa.read());Serial.println();LoRa.receive(0);
    }
  }
}
