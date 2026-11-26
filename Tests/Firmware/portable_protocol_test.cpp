#include <cassert>
#include <iostream>
#include "PortableProtocol.h"
using namespace portable;
int main(){
 for(unsigned i=1;i<=72;++i){Config c=config(i);assert(configId(c)==i);std::cout<<i<<","<<unsigned(c.sf)<<","<<c.bw<<","<<unsigned(c.cr)<<","<<unsigned(c.power)<<","<<ldro(c)<<","<<toaUs(i,60)<<"\n";}
 assert(!eligible(2)&&!eligible(49)&&eligible(46));assert(ldro(config(49))&&!ldro(config(55))&&ldro(config(67)));
 Frame f;f.boot=1;seal(f);assert(valid(f));f.seq++;assert(!valid(f));
 TxSwitch s;assert(s.propose(2,1,25,0));assert(s.propose(2,1,25,12000)); // lost READY, same transaction
 assert(!s.propose(2,2,37,12001));assert(!s.commit(3,1,13000));assert(s.commit(2,1,13000));assert(s.active==25&&s.epoch==2);
 assert(s.commit(2,1,13001)&&s.epoch==2); // duplicate COMMIT
 assert(!s.confirm(3,1,14000));assert(s.confirm(2,1,14000));assert(s.confirm(2,1,26000)); // lost ACCEPT retry
 assert(s.keep(2,1,30000));assert(!s.tick(119999));assert(s.tick(120000)&&s.active==1); // lost KEEP recovery
 TxSwitch lost;assert(lost.propose(2,1,25,0));assert(lost.commit(2,1,1000));assert(lost.tick(91000)&&lost.active==1); // lost COMMIT/DONE confirmation
 TxSwitch noCommit;assert(noCommit.propose(2,1,25,0));assert(!noCommit.tick(75000)&&noCommit.active==1&&!noCommit.pending);
 Budget b;b.last=0;assert(!b.take(0,100));assert(b.take(2000,100));for(uint64_t t=10000;t<3600000000ULL;t+=10000)b.take(t,1000);
 assert(b.charged<=180000000); // cold-start cumulative <=5%; rolling-hour <=183 sec with stored 3sec credit
 std::cerr<<"PASS: 72 mappings/ToA, CRC, duplicate/lost ACKs, peer guard, recovery and cumulative airtime\n";
}
