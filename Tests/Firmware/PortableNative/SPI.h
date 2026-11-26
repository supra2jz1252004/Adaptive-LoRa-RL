#pragma once
#include "Arduino.h"
static uint8_t regs[128]={};
static bool addressed=false,writing=false;static uint8_t address=0;
static const int MSBFIRST=1,SPI_MODE0=0,LOW=0,HIGH=1;
static void digitalWrite(int pin,int value){assert(pin==5);if(value==LOW)addressed=false;}
struct SPISettings {SPISettings(int,int,int){}};
struct SpiMock {
 void begin(int a,int b,int c,int d){assert(a==18&&b==19&&c==23&&d==5);}
 void beginTransaction(SPISettings){}void endTransaction(){}
 uint8_t transfer(uint8_t v){
  if(!addressed){addressed=true;writing=v&0x80;address=v&0x7f;return 0;}
  if(writing){if(address==0x12)regs[address]&=~v;else regs[address]=v;return 0;}
  return regs[address];
 }
};static SpiMock SPI;
