#pragma once
#include <cstdint>
#include <cstring>
namespace finaldemo {
enum Kind:uint8_t {STATUS=1,PROPOSE,ACK,COMMIT,APPLIED,LINK_VERIFY,LINK_OK,WINDOW_START,WINDOW_READY,DATA,SUMMARY,SUMMARY_ACK,RECOVERY,ERROR,SESSION_START,STOP};
enum State:uint8_t {RENDEZVOUS_STATE,PROPOSED,ACKNOWLEDGED,SWITCHING,APPLIED_STATE,LINK_VERIFIED,DISARMED};
constexpr uint16_t SAFE_CONFIG=25;
constexpr uint16_t PACKETS=10;
constexpr uint32_t MASK10=1023;
#pragma pack(push,1)
struct Frame {
 char magic[4]={'L','R','F','1'};uint8_t version=1,kind=STATUS;uint16_t bytes=108;
 uint64_t session=0,node=0,boot=0,peerBoot=0,transaction=0,attempt=0;
 uint32_t sequence=0;uint16_t config=25,count=0;
 uint32_t started=0,completed=0,received=0,leaseMs=0,flags=0,firmware=0,crc=0;
 uint8_t mac[16]={};
};
#pragma pack(pop)
static_assert(sizeof(Frame)==108,"RF schema must match Python exactly");
inline uint32_t crc32(const uint8_t *data,size_t length){uint32_t crc=0xffffffff;for(size_t i=0;i<length;i++){crc^=data[i];for(int j=0;j<8;j++)crc=(crc>>1)^(0xedb88320u & (0u-(crc&1)));}return ~crc;}
inline bool basic(const Frame &f){return !memcmp(f.magic,"LRF1",4)&&f.version==1&&f.bytes==108&&f.kind>=STATUS&&f.kind<=STOP&&(f.config==1||f.config==25)&&f.count<=10&&f.started<=MASK10&&f.completed<=MASK10&&!(f.completed&~f.started)&&f.received<=MASK10&&f.leaseMs<=(f.kind==SESSION_START?1800000u:180000u);}
inline bool elapsed(uint32_t now,uint32_t deadline){return int32_t(now-deadline)>=0;}
struct Machine {
 bool tx,commitSent=false,armed=false;uint64_t node,boot,peer,peerBoot=0,session=0,transaction=0,lastTransaction=0;
 uint16_t config=SAFE_CONFIG,target=SAFE_CONFIG;State state=DISARMED;
 uint32_t armedUntil=0,deadline=0,switchAt=0,leaseUntil=0,leaseMs=0;
 Machine(bool isTX,uint64_t id,uint64_t bootId,uint64_t other):tx(isTX),node(id),boot(bootId),peer(other){}
 Frame message(uint8_t kind)const {Frame f;f.kind=kind;f.node=node;f.boot=boot;f.peerBoot=peerBoot;f.session=session;f.transaction=transaction;f.config=target;return f;}
 bool canTransmit(uint32_t now)const{return armed&&state!=DISARMED&&!elapsed(now,armedUntil);}
 void disarm(){armed=false;state=DISARMED;config=target=SAFE_CONFIG;commitSent=false;}
 void arm(uint64_t sid,uint64_t otherBoot,uint32_t now,uint32_t duration){armed=true;session=sid;peerBoot=otherBoot;armedUntil=now+duration;state=RENDEZVOUS_STATE;config=target=SAFE_CONFIG;transaction=lastTransaction=0;}
 void recover(){state=RENDEZVOUS_STATE;config=target=SAFE_CONFIG;commitSent=false;}
 void committedOnAir(uint32_t now){if(tx&&state==SWITCHING){commitSent=true;switchAt=now+6000;leaseUntil=switchAt+leaseMs;}}
 bool propose(uint16_t next,uint64_t id,uint32_t now,uint32_t lease,Frame &out){
   if(tx||state!=RENDEZVOUS_STATE||!canTransmit(now)||(next!=1&&next!=25)||id<=lastTransaction||lease<30000||lease>180000||elapsed(now+lease+10000,armedUntil))return false;
   target=next;transaction=lastTransaction=id;leaseMs=lease;deadline=now+12000;state=PROPOSED;out=message(PROPOSE);out.leaseMs=lease;return true;
 }
 bool accept(const Frame &f,uint32_t now,Frame &out){
   if(!basic(f)||!canTransmit(now)||f.session!=session||f.node!=peer||f.boot!=peerBoot||f.peerBoot!=boot)return false;
   if(f.kind==PROPOSE&&tx){
     if(f.transaction==transaction&&state==ACKNOWLEDGED){out=message(ACK);out.leaseMs=leaseMs;return true;}
     if(state!=RENDEZVOUS_STATE||f.transaction<=lastTransaction||f.leaseMs<30000||f.leaseMs>180000||elapsed(now+f.leaseMs+10000,armedUntil))return false;
     transaction=lastTransaction=f.transaction;target=f.config;leaseMs=f.leaseMs;deadline=now+12000;state=ACKNOWLEDGED;out=message(ACK);out.leaseMs=leaseMs;return true;
   }
   if(f.transaction!=transaction||f.config!=target)return false;
   if(f.kind==ACK&&!tx&&state==PROPOSED){state=ACKNOWLEDGED;deadline=now+12000;out=message(COMMIT);out.leaseMs=leaseMs;return true;}
   if(f.kind==COMMIT&&tx&&state==ACKNOWLEDGED){commitSent=false;deadline=now+20000;state=SWITCHING;out=message(COMMIT);out.leaseMs=leaseMs;out.flags=1;return true;}
   if(f.kind==COMMIT&&!tx&&state==ACKNOWLEDGED&&f.flags==1){switchAt=now+6000;leaseUntil=switchAt+leaseMs;state=SWITCHING;return false;}
   if(f.kind==APPLIED&&!tx&&state==APPLIED_STATE){out=message(LINK_VERIFY);return true;}
   if(f.kind==LINK_VERIFY&&tx&&(state==APPLIED_STATE||state==LINK_VERIFIED)){state=LINK_VERIFIED;out=message(LINK_OK);return true;}
   if(f.kind==LINK_OK&&!tx&&state==APPLIED_STATE)state=LINK_VERIFIED;
   return false;
 }
 bool tick(uint32_t now,bool readbackOK,Frame &out){
   if(!armed||elapsed(now,armedUntil)){disarm();return false;}
   if((state==SWITCHING||state==APPLIED_STATE||state==LINK_VERIFIED)&&(!tx||commitSent)&&elapsed(now,leaseUntil)){recover();return false;}
   if(state==SWITCHING&&tx&&!commitSent&&elapsed(now,deadline)){recover();return false;}
   if(state==SWITCHING&&(!tx||commitSent)&&elapsed(now,switchAt)){if(!readbackOK){recover();return false;}config=target;state=APPLIED_STATE;deadline=now+15000;if(tx){out=message(APPLIED);return true;}}
   if((state==PROPOSED||state==ACKNOWLEDGED||state==APPLIED_STATE)&&elapsed(now,deadline))recover();
   if(state==LINK_VERIFIED&&elapsed(now,leaseUntil))recover();
   return false;
 }
};
}
