#include "FinalProtocol.h"
#include <cassert>
#include <iostream>
#include <iomanip>
using namespace finaldemo;
struct Pair {
 Machine tx{true,1,10,2},rx{false,2,20,1};Frame p,a,c,ca,ap,v,ok;
 Pair(){tx.arm(7,20,0,600000);rx.arm(7,10,0,600000);}
 void commit(){assert(rx.propose(1,1,0,180000,p));assert(tx.accept(p,600,a));assert(rx.accept(a,8000,c));assert(tx.accept(c,9000,ca));}
 void apply(){commit();tx.committedOnAir(16000);rx.accept(ca,16010,ok);assert(tx.tick(22100,true,ap));rx.tick(22100,true,ok);}
 void linked(){apply();assert(rx.accept(ap,23000,v));assert(tx.accept(v,24000,ok));rx.accept(ok,31000,v);assert(tx.state==LINK_VERIFIED&&rx.state==LINK_VERIFIED);}
};
int main(){
 {Machine m(false,2,20,1);Frame f;for(uint32_t t:{0u,1u,0x80000000u,0xffffffffu}){m.tick(t,true,f);assert(!m.canTransmit(t)&&m.state==DISARMED);}}
 {Machine m(true,1,10,2);m.arm(7,20,0,30000);assert(m.canTransmit(100));Frame f;m.tick(30000,true,f);assert(!m.canTransmit(30000));m.tick(0x80010000u,true,f);assert(!m.canTransmit(0x80010000u));}
 {Machine m(false,2,20,1);m.arm(7,10,0,600000);m.disarm();m.recover();assert(!m.canTransmit(100));Frame out;assert(!m.propose(1,1,100,180000,out));}
 {Pair p;p.linked();p.tx.disarm();Frame f;assert(!p.tx.accept(p.v,40000,f));assert(!p.tx.canTransmit(40000));}
 {Pair p;p.linked();Frame f;p.rx.tick(700000,true,f);p.tx.tick(700000,true,f);assert(!p.rx.canTransmit(700000)&&!p.tx.canTransmit(700000));}
 {Frame f;f.kind=SESSION_START;f.leaseMs=1800000;assert(basic(f));f.kind=PROPOSE;assert(!basic(f));}
 {Pair p;p.linked();Frame f;p.tx.tick(203000,true,f);p.rx.tick(203000,true,f);assert(p.tx.config==25&&p.rx.config==25);}
 {Pair p;p.commit();Frame f;p.tx.tick(16000,true,f);assert(p.tx.config==25&&p.tx.state==SWITCHING);p.tx.tick(30000,true,f);assert(p.tx.state==RENDEZVOUS_STATE);}
 {Pair p;p.commit();p.tx.committedOnAir(16000);Frame f;p.tx.tick(23000,true,f);p.rx.tick(23000,true,f);p.tx.tick(250000,true,f);assert(p.tx.config==25&&p.rx.config==25);}
 {Pair p;p.apply();Frame f;p.tx.tick(40000,true,f);p.rx.tick(40000,true,f);assert(p.tx.config==25&&p.rx.config==25);}
 {Pair p;p.commit();p.tx.committedOnAir(16000);Frame f;p.tx.tick(23000,false,f);assert(p.tx.state==RENDEZVOUS_STATE);}
 {Pair p;Frame f;assert(p.rx.propose(1,1,0,180000,f));f.boot=999;assert(!p.tx.accept(f,100,p.a));}
 {Pair p;Frame f;assert(p.rx.propose(1,1,0,180000,f));p.tx.accept(f,100,p.a);auto d=p.tx.deadline;p.tx.accept(f,5000,p.a);assert(p.tx.deadline==d);p.tx.recover();assert(!p.tx.accept(f,6000,p.a));}
 {Machine m(false,2,20,1);uint32_t start=0xfffffff0;m.arm(7,10,start,1000);Frame f;m.tick(start+500,true,f);assert(m.state==RENDEZVOUS_STATE);m.tick(start+1000,true,f);assert(m.state==DISARMED);}
 {Frame f;f.kind=DATA;f.session=7;f.node=1;f.boot=10;f.peerBoot=20;f.transaction=3;f.attempt=9;f.config=1;f.firmware=101;f.crc=crc32(reinterpret_cast<uint8_t*>(&f),88);
  auto p=reinterpret_cast<uint8_t*>(&f);for(int i=0;i<92;i++)std::cout<<std::hex<<std::setfill('0')<<std::setw(2)<<int(p[i]);std::cout<<"\n";}
 std::cout<<"actual firmware Machine: 15 host checks passed\n";
}
