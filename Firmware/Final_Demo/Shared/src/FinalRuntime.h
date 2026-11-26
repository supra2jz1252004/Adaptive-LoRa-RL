#pragma once
#include <Arduino.h>
#include <SPI.h>
#include <LoRa.h>
#include <Preferences.h>
#include <mbedtls/md.h>
#include <esp_task_wdt.h>
#include "FinalProtocol.h"
#include "FinalBuild.h"
using namespace finaldemo;
constexpr bool IS_TX=FINAL_ROLE_TX;
constexpr uint64_t NODE=IS_TX?1:2,PEER=IS_TX?2:1;
constexpr uint32_t FW_TAG=IS_TX?FINAL_TX_TAG:FINAL_RX_TAG;
constexpr uint8_t CS=5,RST=14,DIO=26;
Preferences prefs;
Machine machine(IS_TX,NODE,0,PEER);
bool radioOK=false,queueOK=true,coverage=false,coverageOK=true;
bool watchdogReady=false;
uint32_t telemetrySeq=0,rfSeq=0,nextRF=0,dutyPPM=80000,packetInterval=10000,lastLoop=0,lastStatus=0;
uint16_t actualConfig=SAFE_CONFIG;
uint64_t lastSession=0,nextAttempt=1,windowFirst=0;
uint32_t startedMask=0,completedMask=0,packetIndex=0,nextPacket=0;
enum WindowState {NO_WINDOW,WAIT_READY,SENDING,WAIT_SUMMARY_ACK};
WindowState windowState=NO_WINDOW;
uint32_t windowDeadline=0;
Frame outbox[8];uint8_t outHead=0,outCount=0;
char serialQueue[4][768];size_t serialLength[4]={},serialOffset=0;uint8_t serialHead=0,serialCount=0;
char command[160];size_t commandLength=0;bool commandOverflow=false;
Frame pendingStart;
bool emitStartAfterReady=false;

uint8_t regRead(uint8_t address){SPI.beginTransaction(SPISettings(8000000,MSBFIRST,SPI_MODE0));digitalWrite(CS,LOW);SPI.transfer(address&0x7f);uint8_t value=SPI.transfer(0);digitalWrite(CS,HIGH);SPI.endTransaction();return value;}
void regWrite(uint8_t address,uint8_t value){SPI.beginTransaction(SPISettings(8000000,MSBFIRST,SPI_MODE0));digitalWrite(CS,LOW);SPI.transfer(address|0x80);SPI.transfer(value);digitalWrite(CS,HIGH);SPI.endTransaction();}
void registers(uint8_t *r){const uint8_t address[]={1,0x1d,0x1e,0x26,9,0x4d,6,7,8};for(int i=0;i<9;i++)r[i]=regRead(address[i]);}
bool registersOK(uint16_t id){uint8_t r[9];registers(r);uint8_t sf=id==1?7:9;return (r[0]&0x80)&&r[1]==0x72&&(r[2]&0xf4)==((sf<<4)|4)&&!(r[3]&8)&&r[4]==0x88&&(r[5]&7)==4&&r[6]==0x6c&&r[7]==0x7a&&r[8]==0xe1;}
bool apply(uint16_t id){
 if(!radioOK||(id!=1&&id!=25))return false;
 LoRa.idle();LoRa.setFrequency(433920000);LoRa.setSpreadingFactor(id==1?7:9);LoRa.setSignalBandwidth(125000);LoRa.setCodingRate4(5);LoRa.setTxPower(10);LoRa.setPreambleLength(8);LoRa.setSyncWord(0x12);LoRa.enableCrc();LoRa.disableInvertIQ();
 // LDRO comes from the explicitly pinned Phase3 candidate library; verify actual register.
 LoRa.receive(0);actualConfig=id;return registersOK(id);
}
void authenticate(Frame &f){f.firmware=FW_TAG;f.crc=crc32(reinterpret_cast<const uint8_t*>(&f),88);uint8_t mac[32];mbedtls_md_hmac(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256),FINAL_PAIR_KEY,32,reinterpret_cast<const uint8_t*>(&f),92,mac);memcpy(f.mac,mac,16);}
bool valid(Frame &f){
 if(!basic(f)||f.node!=PEER||f.firmware!=(IS_TX?FINAL_RX_TAG:FINAL_TX_TAG)||f.crc!=crc32(reinterpret_cast<const uint8_t*>(&f),88))return false;
 uint8_t mac[32];mbedtls_md_hmac(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256),FINAL_PAIR_KEY,32,reinterpret_cast<const uint8_t*>(&f),92,mac);uint8_t diff=0;for(int i=0;i<16;i++)diff|=mac[i]^f.mac[i];return !diff;
}
void queueFrame(Frame f){if(outCount==8){coverageOK=false;machine.recover();return;}f.sequence=++rfSeq;outbox[(outHead+outCount)%8]=f;outCount++;}
void queueLine(const char *line){if(serialCount==4){queueOK=false;coverageOK=false;return;}uint8_t slot=(serialHead+serialCount)%4;size_t len=strlen(line);if(len>=sizeof(serialQueue[slot])){queueOK=false;return;}memcpy(serialQueue[slot],line,len);serialLength[slot]=len;serialCount++;}
void drainSerial(){if(!serialCount)return;int available=Serial.availableForWrite();if(available<=0)return;size_t left=serialLength[serialHead]-serialOffset;size_t n=left<size_t(available)?left:size_t(available);size_t sent=Serial.write(reinterpret_cast<const uint8_t*>(serialQueue[serialHead])+serialOffset,n);serialOffset+=sent;if(serialOffset==serialLength[serialHead]){serialHead=(serialHead+1)%4;serialCount--;serialOffset=0;}}
void report(const Frame &f,int rssi=0,int snr=0){
 if(++telemetrySeq==0){queueOK=false;machine.state=DISARMED;return;}
 uint8_t regs[9];registers(regs);char rh[19],wire[217],line[768];for(int i=0;i<9;i++)sprintf(rh+i*2,"%02x",regs[i]);const uint8_t *p=reinterpret_cast<const uint8_t*>(&f);for(size_t i=0;i<sizeof(f);i++)sprintf(wire+i*2,"%02x",p[i]);
 unsigned flags=(registersOK(actualConfig)?1:0)|((coverageOK)?2:0)|(queueOK?4:0);
 int n=snprintf(line,sizeof(line),"F1,%lu,%llx,%llx,%lu,%u,%u,%d,%d,%08lx,%s,%s",(unsigned long)telemetrySeq,(unsigned long long)NODE,(unsigned long long)machine.boot,(unsigned long)millis(),actualConfig,flags,rssi,snr,(unsigned long)FW_TAG,rh,wire);
 if(n<0||size_t(n)+11>=sizeof(line)){queueOK=false;return;}uint32_t crc=crc32(reinterpret_cast<uint8_t*>(line),n);snprintf(line+n,sizeof(line)-n,",%08lx\n",(unsigned long)crc);queueLine(line);
}
struct Sent {bool started=false,completed=false;};
Sent transmit(Frame f){
 Sent result;uint32_t now=millis();if(!radioOK||!elapsed(now,nextRF)||elapsed(now,machine.armedUntil)||!registersOK(actualConfig))return result;
 authenticate(f);LoRa.idle();regWrite(0x12,8); // clear stale TxDone BEFORE associating the next attempt
 if(LoRa.beginPacket(0)!=1||LoRa.write(reinterpret_cast<const uint8_t*>(&f),sizeof(f))!=sizeof(f)){LoRa.receive();return result;}
 uint32_t start=millis();LoRa.endPacket(true);result.started=(regRead(1)&7)==3;
 uint32_t timeout=actualConfig==1?700:1200;
 while(!(regRead(0x12)&8)&&uint32_t(millis()-start)<timeout&&!elapsed(millis(),machine.armedUntil)){drainSerial();yield();}
 result.completed=(regRead(0x12)&8)!=0;regWrite(0x12,8);LoRa.idle();LoRa.receive();
 uint32_t measured=millis()-start+5;uint32_t theoretical=actualConfig==1?185:595;if(measured<theoretical)measured=theoretical;
 nextRF=start+uint32_t((uint64_t(measured)*1000000+dutyPPM-1)/dutyPPM); // every control/data frame shares the limiter
 if(!result.started||!result.completed)coverageOK=false;
 return result;
}
void recover(){coverage=false;coverageOK=false;windowState=NO_WINDOW;outCount=0;machine.recover();apply(SAFE_CONFIG);}
void beginWindow(){
 if(nextAttempt>UINT64_MAX-10){recover();return;}windowFirst=nextAttempt;nextAttempt+=10;startedMask=completedMask=packetIndex=0;windowState=WAIT_READY;
 Frame f=machine.message(WINDOW_START);f.attempt=windowFirst;f.count=10;queueFrame(f);windowDeadline=millis()+20000;
}
void handle(Frame f,int rssi,int snr){
 uint32_t now=millis();if(!valid(f))return;
 if(IS_TX&&f.kind==SESSION_START){
   if(f.session<=lastSession||f.peerBoot!=0||f.config!=SAFE_CONFIG||f.leaseMs<30000||f.leaseMs>1800000||f.flags<1000||f.flags>80000||f.attempt<10000||f.attempt>120000)return;
   if(prefs.putULong64("lastSession",f.session)!=8)return;lastSession=f.session;dutyPPM=f.flags;packetInterval=uint32_t(f.attempt);machine.arm(f.session,f.boot,now,f.leaseMs);coverageOK=true;queueOK=true;nextRF=now+8000;
   Frame status=machine.message(finaldemo::STATUS);status.flags=registersOK(actualConfig)?1:0;queueFrame(status);return;
 }
 if(!IS_TX&&f.kind==finaldemo::STATUS&&f.session==machine.session&&f.peerBoot==machine.boot&&machine.state==RENDEZVOUS_STATE){machine.peerBoot=f.boot;report(f,rssi,snr);return;}
 if(f.session!=machine.session||f.boot!=machine.peerBoot||f.peerBoot!=machine.boot)return;
 if(f.kind==STOP){recover();machine.state=DISARMED;machine.armedUntil=now;report(f,rssi,snr);return;}
 Frame response;State before=machine.state;bool reply=machine.accept(f,now,response);if(reply)queueFrame(response);
 if(f.kind==APPLIED||f.kind==LINK_OK||f.kind==ACK||f.kind==COMMIT||f.kind==RECOVERY)report(f,rssi,snr);
 if(IS_TX&&before!=LINK_VERIFIED&&machine.state==LINK_VERIFIED){windowState=NO_WINDOW;windowDeadline=now+10000;}
 if(machine.state!=LINK_VERIFIED)return;
 if(!IS_TX&&f.kind==WINDOW_START&&f.count==10){
   coverage=false;coverageOK=queueOK&&registersOK(actualConfig);pendingStart=f;emitStartAfterReady=true;
   Frame ready=machine.message(WINDOW_READY);ready.attempt=f.attempt;ready.count=10;queueFrame(ready);return;
 }
 if(IS_TX&&f.kind==WINDOW_READY&&windowState==WAIT_READY&&f.attempt==windowFirst){windowState=SENDING;nextPacket=now+500;return;}
 if(!IS_TX&&f.kind==DATA){if(coverage)report(f,rssi,snr);return;}
 if(!IS_TX&&f.kind==SUMMARY){
   if(coverage){report(f,rssi,snr);coverage=false;}Frame ack=machine.message(SUMMARY_ACK);ack.attempt=f.attempt;queueFrame(ack);return;
 }
 if(IS_TX&&f.kind==SUMMARY_ACK&&windowState==WAIT_SUMMARY_ACK&&f.attempt==windowFirst){windowState=NO_WINDOW;windowDeadline=machine.leaseUntil;}
}
void serialCommand(){
 while(Serial.available()){
  char c=Serial.read();if(c=='\r')continue;
  if(c!='\n'){if(commandLength+1<sizeof(command)&&!commandOverflow)command[commandLength++]=c;else commandOverflow=true;continue;}
  command[commandLength]=0;bool overflow=commandOverflow;commandLength=0;commandOverflow=false;if(overflow){queueLine("E1,COMMAND_TOO_LONG\n");continue;}
  if(!strcmp(command,"READ")){char line[180];snprintf(line,sizeof(line),"B1,%s,%llx,%llx,%08lx,%u,%u,%u\n",IS_TX?"TX":"RX",(unsigned long long)NODE,(unsigned long long)machine.boot,(unsigned long)FW_TAG,actualConfig,unsigned(machine.state),registersOK(actualConfig));queueLine(line);continue;}
  if(!strcmp(command,"STOP")){recover();machine.state=DISARMED;machine.armedUntil=millis();queueLine("E1,STOPPED_LOCAL_REMOTE_LEASE_STILL_BOUNDED\n");continue;}
  if(IS_TX){queueLine("E1,TX_USB_CONTROL_DISABLED\n");continue;}
  unsigned long long sid=0,txn=0;unsigned seconds=0,duty=0,interval=0,config=0,lease=0;int end=0;
  if(sscanf(command,"ARM %llu %u %u %u%n",&sid,&seconds,&duty,&interval,&end)==4&&command[end]==0){
   if(sid<=lastSession||seconds<30||seconds>1800||duty<1000||duty>80000||interval<10000||interval>120000){queueLine("E1,INVALID_ARM_BOUNDS\n");continue;}
   if(prefs.putULong64("lastSession",sid)!=8){queueLine("E1,NVS_ERROR\n");continue;}lastSession=sid;recover();machine.arm(sid,0,millis(),seconds*1000);dutyPPM=duty;packetInterval=interval;coverageOK=true;queueOK=true;
   Frame f=machine.message(SESSION_START);f.peerBoot=0;f.leaseMs=seconds*1000;f.flags=duty;f.attempt=interval;queueFrame(f);continue;
  }
  if(sscanf(command,"SWITCH %u %llu %u%n",&config,&txn,&lease,&end)==3&&command[end]==0){
   if((config!=1&&config!=25)||!machine.peerBoot||10ull*packetInterval+35000>lease||1000000ull*595/dutyPPM>12000){queueLine("E1,INSUFFICIENT_LEASE_OR_DUTY_BUDGET\n");continue;}
   Frame f;if(machine.propose(config,txn,millis(),lease,f))queueFrame(f);else queueLine("E1,SWITCH_REJECTED\n");continue;
  }
  queueLine("E1,UNSUPPORTED_COMMAND\n");
 }
}
void setup(){
 Serial.begin(115200);SPI.begin(18,19,23,CS);LoRa.setPins(CS,RST,DIO);
 esp_task_wdt_config_t watchdogConfig={};watchdogConfig.timeout_ms=5000;watchdogConfig.idle_core_mask=0;watchdogConfig.trigger_panic=true;
 esp_err_t initialized=esp_task_wdt_init(&watchdogConfig);
 if(initialized==ESP_OK||initialized==ESP_ERR_INVALID_STATE){watchdogReady=esp_task_wdt_status(NULL)==ESP_OK||esp_task_wdt_add(NULL)==ESP_OK;}
 if(!watchdogReady){queueLine("E1,WATCHDOG_INIT_FAILED\n");return;}
 if(!prefs.begin(IS_TX?"final-tx":"final-rx",false)){queueLine("E1,NVS_INIT_FAILED\n");return;}
 uint64_t boot=prefs.getULong64("boot",0);if(boot==UINT64_MAX||prefs.putULong64("boot",boot+1)!=8){queueLine("E1,BOOT_ID_FAILED\n");return;}
 machine.boot=boot+1;lastSession=prefs.getULong64("lastSession",0);radioOK=LoRa.begin(433920000)==1;
 if(!radioOK||!apply(SAFE_CONFIG)){radioOK=false;queueLine("E1,RADIO_REGISTER_INIT_FAILED\n");return;}
 machine.state=DISARMED;nextRF=millis()+8000;lastLoop=millis();
 char line[180];snprintf(line,sizeof(line),"B1,%s,%llx,%llx,%08lx,%u,DISARMED,PASSIVE_RX_ONLY\n",IS_TX?"TX":"RX",(unsigned long long)NODE,(unsigned long long)machine.boot,(unsigned long)FW_TAG,actualConfig);queueLine(line);
}
void loop(){
 if(watchdogReady)esp_task_wdt_reset();
 drainSerial();serialCommand();if(!radioOK){delay(1);return;}
 uint32_t now=millis();if(coverage&&uint32_t(now-lastLoop)>100)coverageOK=false;lastLoop=now;
 if(regRead(0x12)&0x40){int count=LoRa.parsePacket();if(count==sizeof(Frame)){Frame f;uint8_t *p=reinterpret_cast<uint8_t*>(&f);for(size_t i=0;i<sizeof(f)&&LoRa.available();i++)p[i]=LoRa.read();int rssi=LoRa.packetRssi(),snr=int(LoRa.packetSnr()*4);LoRa.receive();handle(f,rssi,snr);}else{while(LoRa.available())LoRa.read();LoRa.receive();}}
 bool change=machine.state==SWITCHING&&(!IS_TX||machine.commitSent)&&elapsed(now,machine.switchAt);
 bool ok=change?apply(machine.target):registersOK(actualConfig);Frame generated;State before=machine.state;
 if(machine.tick(now,ok,generated))queueFrame(generated);
 if((machine.state==RENDEZVOUS_STATE||machine.state==DISARMED)&&(before!=machine.state||actualConfig!=SAFE_CONFIG)){coverage=false;windowState=NO_WINDOW;outCount=0;emitStartAfterReady=false;apply(SAFE_CONFIG);}
 if(before!=machine.state){char text[100];snprintf(text,sizeof(text),"S1,%lu,%u,%u,%llu\n",(unsigned long)now,unsigned(machine.state),actualConfig,(unsigned long long)machine.transaction);queueLine(text);}
 if(outCount&&elapsed(now,nextRF)&&!elapsed(now,machine.armedUntil)){
   Frame f=outbox[outHead];outHead=(outHead+1)%8;outCount--;Sent sent=transmit(f);
   if(!sent.started||!sent.completed){recover();queueLine("E1,CONTROL_TRANSMIT_FAILED\n");}
   else if(IS_TX&&f.kind==COMMIT&&f.flags==1)machine.committedOnAir(millis());
   else if(!IS_TX&&f.kind==WINDOW_READY&&emitStartAfterReady){emitStartAfterReady=false;coverage=true;lastLoop=millis();report(pendingStart);}
 }
 now=millis();
 if(IS_TX&&machine.state==LINK_VERIFIED){
   if(windowState==NO_WINDOW&&elapsed(now,windowDeadline)&&uint32_t(machine.leaseUntil-now)>10*packetInterval+20000)beginWindow();
   if(windowState==WAIT_READY&&elapsed(now,windowDeadline))recover();
   if(windowState==SENDING&&elapsed(now,nextPacket)&&elapsed(now,nextRF)&&!outCount){
     Frame f=machine.message(DATA);f.attempt=windowFirst+packetIndex;f.count=10;f.sequence=++rfSeq;Sent sent=transmit(f);
     if(sent.started)startedMask|=1u<<packetIndex;if(sent.completed)completedMask|=1u<<packetIndex;packetIndex++;nextPacket=millis()+packetInterval;
     if(packetIndex==10){Frame summary=machine.message(SUMMARY);summary.attempt=windowFirst;summary.count=10;summary.started=startedMask;summary.completed=completedMask;summary.flags=(startedMask==MASK10&&completedMask==MASK10&&registersOK(actualConfig))?1:0;queueFrame(summary);windowState=WAIT_SUMMARY_ACK;windowDeadline=now+20000;}
   }
   if(windowState==WAIT_SUMMARY_ACK&&elapsed(now,windowDeadline))recover();
 }
 yield();
}
