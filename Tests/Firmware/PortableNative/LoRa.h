#pragma once
#include "SPI.h"
class RadioMock {
public:
 int sf=7,bw=125,cr=5,power=10,preamble=0,sync=0;bool crc=false,normalIQ=false,stuck=false,missMode=true;unsigned sends=0;long frequency=0;
 void setPins(int a,int b,int c){assert(a==5&&b==14&&c==26);}
 bool begin(long f){regs[0x42]=0x12;setFrequency(f);regs[0x4d]=0x84;return true;}
 void setFrequency(long f){frequency=f;uint32_t n=(uint64_t(f)<<19)/32000000;regs[6]=n>>16;regs[7]=n>>8;regs[8]=n;}
 void idle(){regs[1]=0x81;}void sleep(){regs[1]=0x80;}
 void receive(){regs[1]=0x81;} // reproduce library standby; actual apply() must correct it
 void setSpreadingFactor(int n){sf=n;regs[0x1e]=(regs[0x1e]&15)|(n<<4);}
 void setSignalBandwidth(long n){bw=n/1000;regs[0x1d]=(regs[0x1d]&15)|((bw==125?7:8)<<4);}
 void setCodingRate4(int n){cr=n;regs[0x1d]=(regs[0x1d]&0xf1)|((n-4)<<1);}
 void setTxPower(int n){power=n;regs[9]=0x80|(n-2);}
 void setPreambleLength(int n){preamble=n;}void setSyncWord(int n){sync=n;}
 void enableCrc(){crc=true;regs[0x1e]|=4;}void disableInvertIQ(){normalIQ=true;}
 int beginPacket(){regs[0x1d]&=~1;return 1;}
 size_t write(const uint8_t*,size_t n){return n;}
 void endPacket(bool async){assert(async);++sends;regs[1]=missMode?0x81:0x83;if(!stuck)regs[0x12]|=8;}
 int parsePacket(){return 0;}int available(){return 0;}int read(){return 0;}
};static RadioMock LoRa;
