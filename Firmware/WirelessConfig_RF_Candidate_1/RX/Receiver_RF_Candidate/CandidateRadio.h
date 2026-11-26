#pragma once
#include <Arduino.h>
#include <SPI.h>
#include <LoRa.h>
#include <esp_timer.h>

// RF candidate v1. NOT a declaration of regulatory/equipment compliance.
// Keep both copies byte-identical. See README.md and manifest.json.
static const char PROFILE[] = "RF433920_V1";
static const long FREQUENCY_HZ = 433920000L;
static const uint32_t SEND_INTERVAL = 12000;
static const size_t MAX_PAYLOAD = 64;
static const int POWER_DBM = 10;  // Both DATA and CONTROL, never 14/17.
// Conditional engineering budget, awaiting physical verification:
// 10 dBm setting + <=2 dB PA error + <=2.15 dBi gain - 2.15 - >=3 dB loss
// = <=9 dBm ERP. These are REQUIRED BOUNDS, not measured antenna properties.
static const int ERP_LIMIT_CDBM = 1000, ERP_MARGIN_CDB = 100;
static const int PA_ERROR_CDB = 200, ANTENNA_GAIN_CDBI = 215, FEED_LOSS_CDB = 300;
static_assert(POWER_DBM*100 + PA_ERROR_CDB + ANTENNA_GAIN_CDBI - 215 - FEED_LOSS_CDB
              <= ERP_LIMIT_CDBM - ERP_MARGIN_CDB, "Unacceptable candidate ERP budget");

static uint64_t nowUs() { return (uint64_t)esp_timer_get_time(); }
static uint64_t nowMs() { return nowUs()/1000; }
// Explicit header, CRC, preamble=8, BW125, CR4/5, SF7/9 only; LDRO is off.
static uint32_t airtimeUs(size_t bytes, int sf) {
  if (!bytes || bytes > MAX_PAYLOAD || (sf != 7 && sf != 9)) return 0;
  int n = 8*(int)bytes - 4*sf + 28 + 16;
  uint32_t payloadSymbols = 8 + (n > 0 ? ((n+4*sf-1)/(4*sf))*5 : 0);
  return (49 + 4*payloadSymbols) * (1UL << sf) * 2; // quarter-symbols * Tsym/4
}

struct AirtimeBudget {
  // Empty at every boot; no reset/ARM windfall. 5% refill, 1.5s burst cap.
  // Any 60s interval <=4.5s (7.5%); any hour <=181.5s (5.042%).
  // Reserve the complete TX watchdog duration, not just nominal airtime.
  uint64_t last = 0, credit = 0, charged = 0;
  void begin(uint64_t now) { last=now; credit=charged=0; }
  void refill(uint64_t now) {
    uint64_t add = (now-last)/20;
    if (add) { credit = credit+add > 1500000 ? 1500000 : credit+add; last=now; }
  }
  bool take(uint64_t now, uint32_t amount) {
    refill(now);
    if (!amount || amount > credit) return false;
    credit -= amount; charged += amount; return true;
  }
};

static AirtimeBudget budget;
static bool armed=false, switchUsed=false;
static uint64_t leaseEnd=0;
static int currentSF=7, currentMatrixIndex=1;
static const long currentBW=125000;
static const int currentCR=5, currentTxPower=POWER_DBM;
static String serialCommand;
static bool discardCommand=false;
static volatile bool txDone=false;
static void onCandidateTxDone() { txDone=true; }

static bool number(const String &s, uint32_t &out) {
  if (!s.length() || s.length()>10) return false;
  uint64_t n=0;
  for (size_t i=0;i<s.length();++i) {
    char c=s.charAt(i); if(c<'0'||c>'9') return false;
    n=n*10+(c-'0'); if(n>0xffffffffULL) return false;
  }
  out=(uint32_t)n; return true;
}
static String getField(const String &s, int field) {
  int start=0, n=0;
  for (size_t i=0;i<=s.length();++i) if(i==s.length()||s.charAt(i)==',') {
    if(n++==field) return s.substring(start,i); start=i+1;
  }
  return "";
}
static int fields(const String &s) {
  int n=1; for(size_t i=0;i<s.length();++i) if(s.charAt(i)==',') ++n; return n;
}
static void setPhy(int sf) {
  LoRa.idle(); LoRa.setSpreadingFactor(sf); LoRa.setSignalBandwidth(125000);
  LoRa.setCodingRate4(5); LoRa.setTxPower(POWER_DBM); LoRa.setPreambleLength(8);
  LoRa.setSyncWord(0x12); LoRa.enableCrc();
}
static void applyDataConfig() { setPhy(currentSF); LoRa.receive(); }
static void applyControlConfig() { setPhy(9); LoRa.receive(); }
static void disarm(const char *reason) {
  armed=false; LoRa.sleep(); LoRa.onTxDone(nullptr); Serial.print("RF_DISARMED,"); Serial.println(reason);
}
static void fault(const char *reason) {
  Serial.print("CONFIG_ERROR,"); Serial.println(reason); disarm(reason);
}
static bool active() {
  if(armed && nowMs()>=leaseEnd) disarm("LEASE_EXPIRED");
  return armed;
}
static void printCurrentConfig(const char *prefix="CONFIG_STATUS") {
  Serial.print(prefix); Serial.print(","); Serial.print(currentMatrixIndex);
  Serial.print(","); Serial.print(currentSF); Serial.println(",125,5,10");
}
static void status(const char *role) {
  Serial.print("RF_PROFILE,"); Serial.print(PROFILE); Serial.print(","); Serial.print(role);
  Serial.print(",433920000,125,10,10,12000,64,"); Serial.println(armed?"ARMED":"DISARMED");
  budget.refill(nowUs());
  Serial.print("RF_BUDGET,"); Serial.print((unsigned long)budget.credit);
  Serial.print(","); Serial.println((unsigned long)budget.charged);
  printCurrentConfig(String(role)=="TX" ? "TX_CONFIG_STATUS" : "CONFIG_STATUS");
}
static String receiveFrame() {
  int n=LoRa.parsePacket(); if(!n) return "";
  String s; bool valid = n<=(int)MAX_PAYLOAD;
  while(LoRa.available()) { int c=LoRa.read(); if(c<32||c>126) valid=false;
    if(s.length()<MAX_PAYLOAD) s+=(char)c; }
  return valid ? s : String("");
}
static bool sendFrame(const String &s, int sf, const char *kind) {
  if(!active() || !s.length() || s.length()>MAX_PAYLOAD) return false;
  const uint32_t toa=airtimeUs(s.length(),sf);
  // 10% + 10ms watchdog; another 5ms charged for poll/SPI stop overhead.
  const uint32_t timeout=toa + (toa+9)/10 + 10000;
  const uint32_t reservation=timeout+5000;
  if(nowMs()+(reservation+999)/1000>=leaseEnd || !budget.take(nowUs(),reservation)) {
    Serial.println("RF_DEFER,AIRTIME_OR_LEASE"); return false;
  }
  setPhy(sf);
  if(!LoRa.beginPacket() || LoRa.write((const uint8_t*)s.c_str(),s.length())!=s.length()) {
    fault("FIFO_WRITE"); return false;
  }
  txDone=false; LoRa.onTxDone(onCandidateTxDone);
  uint64_t start=nowUs(); LoRa.endPacket(true);
  while(!txDone) {
    if(nowUs()-start>=timeout || !active()) { fault("TX_TIMEOUT"); return false; }
    delay(1);
  }
  // Polling RX must not have an ISR consuming its RX_DONE flag.
  LoRa.onTxDone(nullptr);
  Serial.print("RF_TX,"); Serial.print(kind); Serial.print(","); Serial.print(s.length());
  Serial.print(","); Serial.print(reservation); Serial.print(",");
  Serial.println((unsigned long)(nowUs()-start));
  return true;
}
static bool sendControlMessage(const String &s) { return sendFrame(s,9,"CONTROL"); }
static bool idFrame(const String &s, const char *kind, uint32_t id) {
  uint32_t n=0; return fields(s)==2 && getField(s,0)==kind && number(getField(s,1),n) && n==id;
}
static bool waitForControlMessage(const char *kind,uint32_t id,uint32_t timeoutMs) {
  LoRa.receive(); uint64_t start=nowMs();
  while(active() && nowMs()-start<timeoutMs) {
    String s=receiveFrame(); if(idFrame(s,kind,id)) return true; delay(1);
  }
  return false;
}
static bool configFrame(const String &s,uint32_t &id,int &sf) {
  uint32_t v=0;
  if(fields(s)!=6 || getField(s,0)!="CFG" || !number(getField(s,1),id) || !id) return false;
  if(!number(getField(s,2),v) || (v!=7 && v!=9)) return false;
  sf=(int)v;
  return getField(s,3)=="125" && getField(s,4)=="5" && getField(s,5)=="10";
}
// Used for rendezvous confirmation only; Python remains the strict observation parser.
static bool dataFrame(const String &s,int sf) {
  uint32_t id=0;
  return fields(s)==10 && getField(s,0)=="PKT" && number(getField(s,1),id)
    && getField(s,2)==String(sf) && getField(s,3)=="125"
    && getField(s,4)=="5" && getField(s,5)=="10";
}
static bool baseCommand(const String &s,const char *role) {
  if(s=="STATUS") { status(role); return true; }
  if(s=="DISARM") { disarm("OPERATOR"); return true; }
  if(s.startsWith("ARM,")) {
    uint32_t seconds=0;
    if(armed || fields(s)!=3 || getField(s,1)!=PROFILE || !number(getField(s,2),seconds)
        || seconds<30 || seconds>1800) { Serial.println("CONFIG_ERROR,ARM_REJECTED"); return true; }
    // Clean DISARM/ARM preserves the confirmed configuration for a later,
    // separately approved learner-selected return switch. Boot alone starts #1.
    switchUsed=false;
    leaseEnd=nowMs()+uint64_t(seconds)*1000; armed=true; applyDataConfig();
    Serial.print("RF_ARMED,"); Serial.print(PROFILE); Serial.print(","); Serial.println(role);
    status(role); return true;
  }
  return false;
}
static void readUSBCommands(void (*handler)(const String&)) {
  // Discard the WHOLE oversized command, never execute its suffix.
  for(int i=0;i<128 && Serial.available();++i) {
    char c=(char)Serial.read(); if(c=='\r') continue;
    if(c=='\n') {
      if(!discardCommand && serialCommand.length()) handler(serialCommand);
      serialCommand=""; discardCommand=false;
    } else if(!discardCommand) {
      if(c<32||c>126||serialCommand.length()>=100) { serialCommand=""; discardCommand=true; }
      else serialCommand+=c;
    }
  }
}
static void beginRadio(const char *role) {
  Serial.begin(115200); delay(1000);
  SPI.begin(18,19,23,5); LoRa.setPins(5,14,26);
  budget.begin(nowUs());
  if(!LoRa.begin(FREQUENCY_HZ)) { Serial.println("CONFIG_ERROR,LORA_INIT"); while(true) delay(1000); }
  setPhy(7); LoRa.sleep(); status(role); // No startup RF, including after incidental USB reset.
}
