#pragma once
#include <Arduino.h>
#include <SPI.h>
#include <LoRa.h>
#include <esp_timer.h>
#include <esp_system.h>
#include "PortableProtocol.h"
using namespace portable;
constexpr long FREQUENCY_HZ=433920000;
// REQUIRED physical bounds, not measurements: PA tolerance<=2dB,
// antenna<=2.15dBi, total feed attenuation>=3dB -> <=9dBm ERP at 10dBm setting.
static_assert(1000+200+215-215-300<=900,"Conditional ERP budget");
static uint64_t clockUs(){return uint64_t(esp_timer_get_time());}
static uint64_t clockMs(){return clockUs()/1000;}
static uint64_t newIdentity(){uint64_t n=(uint64_t(esp_random())<<32)|esp_random();return n?n:1;}
static uint64_t bootId=0,leaseEnd=0;
static bool armed=false,radioOK=false;
static unsigned actualConfig=1;
static Budget budget;
static uint32_t serialSequence=0;
static uint8_t regRead(uint8_t a){SPI.beginTransaction(SPISettings(8000000,MSBFIRST,SPI_MODE0));digitalWrite(5,LOW);SPI.transfer(a&0x7f);uint8_t b=SPI.transfer(0);digitalWrite(5,HIGH);SPI.endTransaction();return b;}
static void regWrite(uint8_t a,uint8_t v){SPI.beginTransaction(SPISettings(8000000,MSBFIRST,SPI_MODE0));digitalWrite(5,LOW);SPI.transfer(a|0x80);SPI.transfer(v);digitalWrite(5,HIGH);SPI.endTransaction();}
static void readRegs(uint8_t*r){const uint8_t a[]={1,0x1d,0x1e,0x26,9,0x4d,6,7,8};for(int i=0;i<9;++i)r[i]=regRead(a[i]);}
// Startup diagnostics are plain DIAG lines; existing checks and P2 telemetry remain intact.
static bool checkRegister(const char*name,uint8_t address,uint8_t actual,uint8_t mask,uint8_t expected,bool diagnostics){
 bool ok=(actual&mask)==expected;
 if(diagnostics)Serial.printf("DIAG,REG,%s,addr=0x%02X,actual=0x%02X,mask=0x%02X,masked=0x%02X,expected=0x%02X,%s\n",
   name,unsigned(address),unsigned(actual),unsigned(mask),unsigned(actual&mask),unsigned(expected),ok?"PASS":"FAIL");
 return ok;
}
static bool registersOK(unsigned id,bool diagnostics=false){
 Config c=config(id);uint8_t r[9];readRegs(r);
 bool ok=c.sf!=0;
 if(diagnostics)Serial.printf("DIAG,CONFIG,id=%u,sf=%u,bw_khz=%u,cr=%u,power_dbm=%u,valid=%u\n",
   id,unsigned(c.sf),unsigned(c.bw),unsigned(c.cr),unsigned(c.power),unsigned(ok));
 // &= deliberately evaluates every check, including after a mismatch. Masks are unchanged.
 ok&=checkRegister("OP_MODE_RX_CONTINUOUS",0x01,r[0],0x87,0x85,diagnostics);
 ok&=checkRegister("MODEM_CONFIG_1_BW_CR_HEADER",0x1d,r[1],0xff,uint8_t(((c.bw==125?7:8)<<4)|((c.cr-4)<<1)),diagnostics);
 ok&=checkRegister("MODEM_CONFIG_2_SF_CRC",0x1e,r[2],0xf4,uint8_t((c.sf<<4)|4),diagnostics);
 ok&=checkRegister("MODEM_CONFIG_3_LDRO",0x26,r[3],0x08,ldro(c)?0x08:0x00,diagnostics);
 ok&=checkRegister("PA_CONFIG",0x09,r[4],0xff,uint8_t(0x80|(c.power-2)),diagnostics);
 ok&=checkRegister("PA_DAC",0x4d,r[5],0x07,0x04,diagnostics);
 ok&=checkRegister("FRF_MSB",0x06,r[6],0xff,0x6c,diagnostics);
 ok&=checkRegister("FRF_MID",0x07,r[7],0xff,0x7a,diagnostics);
 ok&=checkRegister("FRF_LSB",0x08,r[8],0xff,0xe1,diagnostics);
 if(diagnostics)Serial.printf("DIAG,REGISTERS_OK,id=%u,result=%s\n",id,ok?"PASS":"FAIL");
 return ok;
}
static bool apply(unsigned id,bool diagnostics=false){
 if(!radioOK||!eligible(id))return false;
 Config c=config(id);LoRa.idle();LoRa.setFrequency(FREQUENCY_HZ);LoRa.setSpreadingFactor(c.sf);
 LoRa.setSignalBandwidth(long(c.bw)*1000);LoRa.setCodingRate4(c.cr);LoRa.setTxPower(c.power);
 LoRa.setPreambleLength(8);LoRa.setSyncWord(0x12);LoRa.enableCrc();LoRa.disableInvertIQ();
 // Explicit local correction of 0.8.0 integer-threshold LDRO defect; no library edit.
 regWrite(0x26,(regRead(0x26)&~8)|(ldro(c)?8:0));
 LoRa.receive();
regWrite(0x01, 0x85);
delay(2);
actualConfig = id;
return registersOK(id, diagnostics);
}
static String hex64(uint64_t n){char b[17];snprintf(b,sizeof(b),"%016llx",(unsigned long long)n);return String(b);}
static String hexBytes(const void*p,size_t n){String s;const uint8_t*b=(const uint8_t*)p;char v[3];for(size_t i=0;i<n;++i){snprintf(v,3,"%02x",b[i]);s+=v;}return s;}
static void telemetry(const String &body){
 String line="P2,"+String(++serialSequence)+","+hex64(bootId)+","+body;
 char h[9];snprintf(h,sizeof(h),"%08lx",(unsigned long)crc32(line.c_str(),line.length()));
 Serial.print(line);Serial.print(",");Serial.println(h);
}
static void event(const char*name,uint32_t txn=0,unsigned cfg=0){telemetry("EVENT,"+String(name)+","+String(txn)+","+String(cfg));}
static void status(){telemetry("STATUS,PORTABLE_V2,"+String(PORTABLE_ROLE_TX?"TX":"RX")+","+String(armed?1:0)+","+String(actualConfig));}
static void disarm(const char*why){armed=false;LoRa.sleep();event(why,0,actualConfig);}
static bool active(){if(armed&&clockMs()>=leaseEnd)disarm("LEASE_EXPIRED");return armed;}
static uint32_t reserveUs(unsigned id){uint32_t t=toaUs(id,sizeof(Frame));return t+(t+9)/10+15000;}
static bool sendFrame(Frame f,unsigned id){
 if(!active()||!eligible(id)||clockMs()+reserveUs(id)/1000>=leaseEnd||!budget.take(clockUs(),reserveUs(id)))return false;
 if(!apply(id)){disarm("REGISTERS_FAILED");return false;}
 f.boot=bootId;seal(f);LoRa.idle();regWrite(0x12,8);
 if(!LoRa.beginPacket()||LoRa.write((const uint8_t*)&f,sizeof(f))!=sizeof(f)){disarm("FIFO_FAILED");return false;}
 uint64_t start=clockUs();LoRa.endPacket(true);bool entered=(regRead(1)&7)==3;
 while(!(regRead(0x12)&8)&&clockUs()-start<reserveUs(id)-5000&&active())delay(1);
 bool done=(regRead(0x12)&8)!=0;regWrite(0x12,8);LoRa.idle();LoRa.receive();
 if(!done){disarm("TX_FAILED");return false;}return true;
}
static bool readFrame(Frame&f){
 if(!(regRead(0x12)&0x40))return false;
 int n=LoRa.parsePacket();if(n!=sizeof(Frame)){while(LoRa.available())LoRa.read();LoRa.receive();return false;}
 uint8_t*p=(uint8_t*)&f;for(size_t i=0;i<sizeof(f);++i)p[i]=LoRa.read();
 LoRa.receive();return valid(f);
}
static bool waitFrame(Frame&f,Kind kind,uint64_t peer,uint32_t txn,uint32_t ms=1800){
 LoRa.receive();uint64_t start=clockMs();
 while(active()&&clockMs()-start<ms){if(readFrame(f)&&f.kind==kind&&f.boot==peer&&f.peer==bootId&&f.txn==txn)return true;delay(1);}return false;
}
static String command;static bool overflow=false;
static bool uintField(const String&s,uint32_t &v){
 if(!s.length()||s.length()>10)return false;uint64_t n=0;
 for(unsigned i=0;i<s.length();++i){char c=s[i];if(c<'0'||c>'9')return false;n=n*10+c-'0';if(n>0xffffffff)return false;}v=n;return true;
}
static String field(const String&s,unsigned n){int start=0;for(unsigned i=0,k=0;i<=s.length();++i)if(i==s.length()||s[i]==','){if(k++==n)return s.substring(start,i);start=i+1;}return "";}
static void usb(void(*handler)(const String&)){
 for(int i=0;i<128&&Serial.available();++i){char c=Serial.read();if(c=='\r')continue;
  if(c=='\n'){if(!overflow&&command.length())handler(command);command="";overflow=false;}
  else if(!overflow){if(c<32||c>126||command.length()>=100){overflow=true;command="";}else command+=c;}}
}
static void setupRadio(){
 Serial.begin(115200);bootId=newIdentity();SPI.begin(18,19,23,5);LoRa.setPins(5,14,26);
 budget.last=clockUs();int beginResult=LoRa.begin(FREQUENCY_HZ);radioOK=beginResult==1;
 Serial.printf("DIAG,LORA_BEGIN,frequency_hz=%ld,result=%d,success=%u\n",FREQUENCY_HZ,beginResult,unsigned(radioOK));
 Serial.printf("DIAG,VERSION,addr=0x42,actual=0x%02X,library_expected=0x12\n",unsigned(regRead(0x42)));
 if(!radioOK){
   Serial.println("DIAG,APPLY_CONFIG,id=1,SKIPPED_BEGIN_FAILED,following_registers_are_not_applied_config");
   (void)registersOK(1,true);event("INIT_FAILED");return;
 }
 bool applied=apply(1,true);
 Serial.printf("DIAG,APPLY_CONFIG,id=1,result=%s\n",applied?"PASS":"FAIL");
 if(!applied){radioOK=false;event("INIT_FAILED");return;}
 if(PORTABLE_ROLE_TX)LoRa.sleep(); // RX may receive, but cannot transmit until ARM.
 status();
}
