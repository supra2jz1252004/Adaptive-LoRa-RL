#pragma once
#include "Arduino.h"
#include <cstring>
class SPISettings { public: SPISettings(uint32_t,int,int) {} };
class SPIClass {
 public:
  uint8_t registers[128];
  bool first;uint8_t address;
  SPIClass() { reset(); }
  void reset() { std::memset(registers,0,128);registers[0x42]=0x12;registers[0x21]=8;registers[0x1d]=0x72;registers[0x1e]=0x70;first=true; }
  void begin() {}
  void end() {}
  void beginTransaction(const SPISettings&) { first=true; }
  void endTransaction() {}
  uint8_t transfer(uint8_t value) {
    if(first) {address=value;first=false;return 0;}
    uint8_t at=address&0x7f;
    if(address&0x80) { if(at==0x12)registers[at]&=~value;else registers[at]=value;return 0; }
    return registers[at];
  }
};
extern SPIClass SPI;
