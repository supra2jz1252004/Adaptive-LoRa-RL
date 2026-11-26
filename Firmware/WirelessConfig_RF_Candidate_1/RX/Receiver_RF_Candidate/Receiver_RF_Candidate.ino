#include "CandidateRadio.h"
#include <esp_system.h>

// Derivative of the preserved WirelessConfig RX: same pins and DATA/CONFIG grammar.
static bool configPending=false, verifyingTarget=false;
static uint32_t pendingConfigId=0;
static int pendingSF=7, pendingIndex=1;
static uint64_t pendingDeadline=0;

void printConfigEvent(const char *prefix,int index,int sf) {
  Serial.print(prefix); Serial.print(","); Serial.print(index); Serial.print(",");
  Serial.print(sf); Serial.println(",125,5,10");
}
void handleUSBCommand(const String &s) {
  if(s=="STATUS" && verifyingTarget) { Serial.println("RF_NOTICE,TARGET_NOT_YET_CONFIRMED"); return; }
  bool wasArmed=armed;
  if(baseCommand(s,"RX")) {
    if(armed && !wasArmed) { configPending=verifyingTarget=false; }
    return;
  }
  // No NEXT/custom 72-action activation: only the reviewed 1/25 pair.
  uint32_t index=0;
  if(fields(s)!=2 || getField(s,0)!="SET" || !number(getField(s,1),index) || (index!=1&&index!=25)) {
    Serial.println("CONFIG_ERROR,ONLY_SET_1_OR_25"); return;
  }
  if(!active() || switchUsed || configPending || verifyingTarget || index==(uint32_t)currentMatrixIndex
      || leaseEnd-nowMs()<60000) { Serial.println("CONFIG_ERROR,SET_NOT_READY"); return; }
  switchUsed=true; configPending=true; pendingIndex=index; pendingSF=index==1?7:9;
  pendingConfigId=esp_random(); if(!pendingConfigId) pendingConfigId=1;
  pendingDeadline=nowMs()+45000;
  printConfigEvent("CONFIG_QUEUED",pendingIndex,pendingSF);
  // currentMatrixIndex remains the CONFIRMED source until positive target proof.
}
bool tryPendingConfig() {
  if(!configPending || !active()) return false;
  configPending=false; // Consume before RF. Never retry on a later DATA packet.
  applyControlConfig(); delay(30);
  String cfg="CFG,"+String(pendingConfigId)+","+String(pendingSF)+",125,5,10";
  if(!sendControlMessage(cfg)) { fault("CFG_FAILED"); return false; }
  Serial.print("CONFIG_SENT,"); Serial.println(pendingConfigId);
  if(!waitForControlMessage("READY",pendingConfigId,1500)) { fault("NO_READY_NO_RETRY"); return false; }
  delay(30);
  if(!sendControlMessage("COMMIT,"+String(pendingConfigId))) { fault("COMMIT_FAILED"); return false; }
  // Lost DONE is resolved by real target DATA, never assumed successful.
  bool done=waitForControlMessage("DONE",pendingConfigId,1500);
  if(!active()) return false;
  if(!done) Serial.println("RF_NOTICE,DONE_MISSING_WAITING_TARGET_PROOF");
  verifyingTarget=true; pendingDeadline=nowMs()+45000;
  setPhy(pendingSF); LoRa.receive(); return true;
}
bool confirmTarget() {
  applyControlConfig(); delay(30);
  if(!sendControlMessage("CONFIRM,"+String(pendingConfigId))) { fault("CONFIRM_FAILED"); return false; }
  if(!waitForControlMessage("ACCEPT",pendingConfigId,1500)) { fault("NO_ACCEPT_NO_RETRY"); return false; }
  currentSF=pendingSF; currentMatrixIndex=pendingIndex; verifyingTarget=false;
  applyDataConfig(); printConfigEvent("CONFIG_SYNCED",currentMatrixIndex,currentSF);
  printCurrentConfig(); return true;
}
void printData(const String &s,int rssi,float snr) {
  // Machine-readable legacy grammar remains byte-for-byte structurally compatible.
  Serial.print("DATA,"); Serial.print(s.substring(4)); Serial.print(",");
  Serial.print(rssi); Serial.print(","); Serial.println(snr);
}
void setup() { Serial.begin(115200); Serial.println("LoRa GPS Receiver Starting... RF candidate; DISARMED"); beginRadio("RX"); }
void loop() {
  readUSBCommands(handleUSBCommand);
  if(!active()) return;
  if((configPending||verifyingTarget) && nowMs()>=pendingDeadline) {
    configPending=verifyingTarget=false; fault("SWITCH_TIMEOUT_NO_RETRY"); return;
  }
  String s=receiveFrame(); if(!s.length()) return;
  int expected=verifyingTarget?pendingSF:currentSF;
  if(!dataFrame(s,expected)) { Serial.println("RF_NOTICE,UNEXPECTED_FRAME"); return; }
  int rssi=LoRa.packetRssi(); float snr=LoRa.packetSnr();
  printData(s,rssi,snr);
  if(verifyingTarget) confirmTarget();
  else if(configPending) tryPendingConfig();
}
