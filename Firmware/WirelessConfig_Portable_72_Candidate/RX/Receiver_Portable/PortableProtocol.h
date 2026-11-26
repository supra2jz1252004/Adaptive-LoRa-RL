#pragma once
#include <stdint.h>
#include <stddef.h>
#include <string.h>
namespace portable {
constexpr uint32_t PAIR=0x56495434;
constexpr uint32_t PERIOD_MS=12000, CONTROL_MS=1800, RECOVERY_MS=90000;
constexpr uint8_t CONTROL_CONFIG=25;
struct Config {uint8_t sf;uint16_t bw;uint8_t cr,power;};
inline Config config(unsigned id) {
  if(id<1||id>72)return {0,0,0,0};
  unsigned x=id-1;const uint8_t p[]={10,14,17};
  uint8_t power=p[x%3];x/=3;uint8_t cr=x%2?7:5;x/=2;
  uint16_t bw=x%2?250:125;x/=2;return {uint8_t(7+x),bw,cr,power};
}
inline unsigned configId(Config c) {
  if(c.sf<7||c.sf>12||(c.bw!=125&&c.bw!=250)||(c.cr!=5&&c.cr!=7)||(c.power!=10&&c.power!=14&&c.power!=17))return 0;
  return 1+12*(c.sf-7)+6*(c.bw==250)+3*(c.cr==7)+(c.power==10?0:c.power==14?1:2);
}
inline bool ldro(Config c){return (uint64_t(1)<<c.sf)*1000>uint64_t(c.bw)*16000;}
// Unflashed FULL72 candidate: original 72 IDs. Physical/RF validation is still required.
// All transmit powers require separate physical/RF qualification. Distinct pair ID rejects mixed firmware.
inline bool eligible(unsigned id){Config c=config(id);return (c.power==10||c.power==14||c.power==17)&&c.sf>=7&&c.sf<=12;}
inline uint32_t toaUs(unsigned id,size_t bytes){
  Config c=config(id);if(!c.sf||!bytes||bytes>255)return 0;
  int n=int(8*bytes)-4*c.sf+44,d=4*(c.sf-2*int(ldro(c)));
  unsigned symbols=8+(n>0?(n+d-1)/d*c.cr:0);
  return uint32_t((uint64_t(49+4*symbols)*(1UL<<c.sf)*1000)/(4*c.bw));
}
// Same empty-at-boot 5% budget; larger cap fits the slowest DATA plus two controls.
constexpr uint64_t BUDGET_CAP_US=5000000;
constexpr uint32_t MAX_LEASE_SECONDS=3600;
inline uint32_t reservationUs(unsigned id){uint32_t t=toaUs(id,60);return t+(t+9)/10+15000;}
inline uint32_t packetIntervalMs(unsigned id){
  uint32_t need=reservationUs(id)+2*reservationUs(CONTROL_CONFIG);
  return ((need+599999)/600000)*PERIOD_MS; // ceil(refill / 12-second opportunity)
}
inline uint32_t packetFreshMs(unsigned id){uint32_t n=2*packetIntervalMs(id);return n>36000?n:36000;}
inline uint32_t linkTimeoutMs(unsigned id){uint32_t n=3*packetIntervalMs(id)+12000;return n>60000?n:60000;}
inline uint32_t recoveryMs(unsigned id){uint32_t n=4*packetIntervalMs(id)+12000;return n>RECOVERY_MS?n:RECOVERY_MS;}
inline uint32_t requestTimeoutMs(unsigned id){uint32_t n=2*packetIntervalMs(id)+30000;return n>75000?n:75000;}
inline uint32_t confirmTimeoutMs(unsigned id){uint32_t n=2*packetIntervalMs(id)+30000;return n>60000?n:60000;}
inline uint32_t verificationMs(unsigned source,unsigned target){
  uint32_t n=2*packetIntervalMs(source)+5*packetIntervalMs(target)+30000;return n>150000?n:150000;
}
inline uint32_t crc32(const void*data,size_t n){
  const uint8_t*p=(const uint8_t*)data;uint32_t crc=~0UL;
  while(n--){crc^=*p++;for(int i=0;i<8;++i)crc=(crc>>1)^(0xedb88320UL&-(crc&1));}return ~crc;
}
enum Kind:uint8_t{DATA=1,CFG,READY,COMMIT,DONE,CONFIRM,ACCEPT,KEEP};
#pragma pack(push,1)
struct Frame {
 uint16_t magic=0x5032;uint8_t version=2,kind=DATA;uint32_t pair=PAIR;
 uint64_t boot=0,peer=0;uint32_t seq=0,epoch=1,count=0,txn=0;
 uint8_t config=1,target=1,flags=0,fix=0;int32_t lat=0,lon=0;
 uint8_t sats=0,reserved[3]={};uint32_t crc=0;
};
#pragma pack(pop)
static_assert(sizeof(Frame)==60,"Portable wire size changed");
inline void seal(Frame &f){f.crc=crc32(&f,sizeof(f)-4);}
inline bool valid(const Frame&f){return f.magic==0x5032&&f.version==2&&f.pair==PAIR&&f.boot
 &&f.kind>=DATA&&f.kind<=KEEP&&f.config>=1&&f.config<=72&&f.target>=1&&f.target<=72
 &&f.flags<=7&&f.fix<=1&&f.sats<=99&&!f.reserved[0]&&!f.reserved[1]&&!f.reserved[2]
 &&f.crc==crc32(&f,sizeof(f)-4);}
struct Budget {
 uint64_t last=0,credit=0,charged=0;
 void refill(uint64_t now){uint64_t a=(now-last)/20;if(a){credit=credit+a>BUDGET_CAP_US?BUDGET_CAP_US:credit+a;last=now;}}
 bool take(uint64_t now,uint32_t n){refill(now);if(!n||n>credit)return false;credit-=n;charged+=n;return true;}
};
struct TxSwitch {
 unsigned active=1,target=1;uint32_t txn=0,epoch=1;uint64_t peer=0,expires=0;
 bool pending=false,confirmed=true;unsigned switches=0;
 bool propose(uint64_t sender,uint32_t id,unsigned to,uint64_t now){
   if(!sender||!id||!eligible(to))return false;
   if(pending&&txn==id&&peer==sender&&target==to)return true; // idempotent READY replay
   if(pending||id==txn||to==active||switches>=4||!confirmed)return false;
   peer=sender;txn=id;target=to;pending=true;expires=now+requestTimeoutMs(active);return true;
 }
 bool commit(uint64_t sender,uint32_t id,uint64_t now){
   if(sender!=peer||id!=txn)return false;
   if(!pending)return active==target&&!confirmed; // duplicate COMMIT does not change epoch
   pending=false;active=target;++epoch;++switches;confirmed=false;expires=now+recoveryMs(active);return true;
 }
 bool confirm(uint64_t sender,uint32_t id,uint64_t now){
   if(pending||sender!=peer||id!=txn||active!=target)return false;
   confirmed=true;expires=now+recoveryMs(active);return true;
 }
 bool keep(uint64_t sender,uint32_t id,uint64_t now){
   if(!confirmed||sender!=peer||id!=txn)return false;expires=now+recoveryMs(active);return true;
 }
 bool tick(uint64_t now){
   if(pending&&now>=expires){pending=false;return false;}
   if((!confirmed||active!=1)&&now>=expires){recover();return true;}return false;
 }
 void recover(){active=target=1;++epoch;pending=false;confirmed=true;peer=0;expires=0;}
};
}
