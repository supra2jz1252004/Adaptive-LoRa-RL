#ifdef TEST_TX
#define PORTABLE_ROLE_TX 1
#else
#define PORTABLE_ROLE_TX 0
#endif
#include "PortableRadio.h"
#include <iomanip>
int main(){
 setupRadio();assert(radioOK&&!armed&&actualConfig==1);
 unsigned count=0,pairs=0;
 for(unsigned id=1;id<=72;++id){
  if(!eligible(id)){assert(!apply(id));continue;}++count;
  assert(apply(id));Config c=config(id);assert(registersOK(id));
  assert(reserveUs(id)+2*reserveUs(CONTROL_CONFIG)<=3000000); // real TX DATA scheduler must fit its retained handshake reserve
  assert(LoRa.frequency==433920000&&LoRa.power==10&&LoRa.sf==c.sf&&LoRa.bw==c.bw&&LoRa.cr==c.cr);
  assert(LoRa.preamble==8&&LoRa.sync==0x12&&LoRa.crc&&LoRa.normalIQ);
  assert(regs[1]==0x85&&(regs[0x1d]&1)==0&&(regs[0x1e]&4));assert(bool(regs[0x26]&8)==ldro(c));
  uint8_t readback[9];readRegs(readback);
  std::cout<<id<<","<<toaUs(id,60)<<",";
  for(auto b:readback)std::cout<<std::hex<<std::setw(2)<<std::setfill('0')<<unsigned(b);
  std::cout<<std::dec<<"\n";
  for(int k=0;k<9;++k){const uint8_t a[]={1,0x1d,0x1e,0x26,9,0x4d,6,7,8};uint8_t old=regs[a[k]];regs[a[k]]^=(k==3?8:(k==0||k==5?1:16));assert(!registersOK(id));regs[a[k]]=old;}
  armed=true;leaseEnd=clockMs()+1800000;budget.credit=3000000;Frame f;f.boot=1;
  assert(sendFrame(f,id));assert(armed); // done=true with missed instantaneous TX mode must succeed
  armed=true;leaseEnd=clockMs()+1800000;budget.credit=3000000;LoRa.stuck=true;
  assert(!sendFrame(f,id));assert(!armed);LoRa.stuck=false;
  for(unsigned target=1;target<=72;++target){if(!eligible(target)||target==id)continue;++pairs;
   TxSwitch s;s.active=s.target=id;
   assert(s.propose(99,123,target,0));assert(s.propose(99,123,target,1));assert(!s.commit(98,123,2));
   assert(s.commit(99,123,3));assert(s.commit(99,123,4));assert(s.epoch==2&&s.active==target);
   assert(s.confirm(99,123,5));assert(s.confirm(99,123,6));assert(s.keep(99,123,7));
   assert(!s.tick(90006));assert(s.tick(90007)==(target!=1));if(target!=1)assert(s.active==1);
   TxSwitch lost;lost.active=lost.target=id;assert(lost.propose(99,123,target,0));assert(lost.commit(99,123,1));assert(lost.tick(90001)&&lost.active==1);
  }
 }
 assert(count==16&&pairs==240);
 Budget b;assert(!b.take(0,1));for(uint64_t t=10000;t<3600000000ULL;t+=10000)b.take(t,1000);assert(b.charged<=180000000);
 std::cerr<<"PASS actual radio header: 16 mappings/register/ToA/send cases, 240 directed protocol/recovery pairs, airtime bound\n";
}
