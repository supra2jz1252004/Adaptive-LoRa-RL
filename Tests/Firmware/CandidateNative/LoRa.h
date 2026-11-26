#pragma once
#include "Arduino.h"
class RadioMock {
public:
  int sf=7,power=0; bool sleeping=true,stuck=false; long freq=0;
  String packet,received;
  std::vector<std::string> sent;
  std::vector<int> powers;
  struct Frame{uint64_t at;String text;int sf;}; std::deque<Frame> incoming;
  void(*callback)()=nullptr; uint64_t txEnd=0;
  std::function<void(String)> peer;
  void setPins(int ss,int rst,int dio){assert(ss==5&&rst==14&&dio==26);}
  bool begin(long f){freq=f;return true;} void idle(){sleeping=false;}
  void sleep(){sleeping=true;txEnd=0;} void receive(){sleeping=false;}
  void setSpreadingFactor(int n){sf=n;} void setSignalBandwidth(long n){assert(n==125000);}
  void setCodingRate4(int n){assert(n==5);} void setTxPower(int n){assert(n<=10);power=n;}
  void setPreambleLength(int n){assert(n==8);} void setSyncWord(int n){assert(n==0x12);}void enableCrc(){}
  void onTxDone(void(*cb)()){callback=cb;}
  int beginPacket(){packet="";return 1;}
  size_t write(const uint8_t*p,size_t n){packet=std::string((const char*)p,n);return n;}
  int endPacket(bool async){
    assert(async);sent.push_back(packet.v);powers.push_back(power);
    int n=8*(int)packet.length()-4*sf+44;
    txEnd=fakeUs+(49+4*(8+((n+4*sf-1)/(4*sf))*5))*(1UL<<sf)*2;
    clockHook=[this](){if(txEnd && fakeUs>=txEnd && !stuck){txEnd=0;if(callback)callback();if(peer)peer(packet);}};
    return 1;
  }
  void offer(const String&s,uint32_t afterMs=30,int phy=9){incoming.push_back({fakeUs+afterMs*1000,s,phy});}
  int parsePacket(){
    if(incoming.empty() || incoming.front().at>fakeUs) return 0;
    auto f=incoming.front(); incoming.pop_front();
    if(f.sf!=sf)return 0;
    received=f.text;return received.length();
  }
  int available(){return received.length();}int read(){char c=received.charAt(0);received=received.substring(1);return c;}
  int packetRssi(){return -62;}float packetSnr(){return 8.25;}
};
static RadioMock LoRa;
