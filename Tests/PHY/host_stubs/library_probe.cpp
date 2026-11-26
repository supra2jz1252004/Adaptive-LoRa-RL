// Register-memory simulation only. No ESP32 or physical SPI code is executed.
#include <iostream>
#include <LoRa.h>
SPIClass SPI;
int main() {
  if(!LoRa.begin(433000000))return 2;
  int id=0;
  const int powers[]={10,14,17};
  for(int sf=7;sf<=12;sf++)for(int bw=125000;bw<=250000;bw+=125000)
    for(int cr=5;cr<=7;cr+=2)for(int p=0;p<3;p++) {
      ++id;
      SPI.registers[0x26]=0xa5;
      LoRa.setSpreadingFactor(sf);LoRa.setSignalBandwidth(bw);
      LoRa.setCodingRate4(cr);LoRa.setTxPower(powers[p]);LoRa.enableCrc();LoRa.setSyncWord(0x12);
      if((SPI.registers[0x26]&~8)!=0xa5)return 3;
      int first=SPI.registers[0x26];
      LoRa.setSignalBandwidth(bw);LoRa.setSpreadingFactor(sf);
      if(SPI.registers[0x26]!=first)return 4;
      std::cout<<id<<","<<((SPI.registers[0x26]>>3)&1)<<","<<int(SPI.registers[0x1d])<<","<<int(SPI.registers[0x1e])<<","<<int(SPI.registers[0x09])<<"\n";
    }
  return 0;
}
