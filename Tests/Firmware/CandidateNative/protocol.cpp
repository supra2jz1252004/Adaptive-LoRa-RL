#ifdef TEST_TX
#include "Transmitter_RF_Candidate.ino"
#else
#include "Receiver_RF_Candidate.ino"
#endif

static bool has(const char*s){return Serial.out.find(s)!=std::string::npos;}
static size_t sent(const char*prefix){size_t n=0;for(auto&s:LoRa.sent)if(s.find(prefix)==0)++n;return n;}
int main(int argc,char**argv){
  assert(argc==2);std::string test=argv[1];setup();
  assert(!armed && LoRa.sleeping && LoRa.sent.empty() && LoRa.freq==433920000);
  assert(airtimeUs(28,7)==66816 && airtimeUs(28,9)==226304 && airtimeUs(64,9)==390144);
  assert(airtimeUs(65,9)==0 && airtimeUs(28,11)==0);
  if(test=="boot"){loop();assert(LoRa.sent.empty());return 0;}
  if(test=="codec") {
    uint32_t id=0;int sf=0;
    assert(configFrame("CFG,42,7,125,5,10",id,sf));
    assert(configFrame("CFG,42,9,125,5,10",id,sf));
    for(auto s:{"CFG,0,9,125,5,10","CFG,42,9,125,5,17","CFG,42,9,250,5,10",
                "CFG,42,11,125,5,10","CFG,42,9,125,5,10,junk","CFG,42x,9,125,5,10"}) assert(!configFrame(s,id,sf));
    assert(!idFrame("COMMIT,43","COMMIT",42));assert(!idFrame("COMMIT,42,junk","COMMIT",42));
    assert(!dataFrame("PKT,2,9,125,5,17,0,NA,NA,0",9));return 0;
  }
  if(test=="budget"){
    AirtimeBudget b;b.begin(0);assert(!b.take(0,1));
    std::deque<std::pair<uint64_t,uint32_t>> minute;uint64_t used=0,total=0;
    for(uint64_t t=0;t<7200000000ULL;t+=100000){
      uint32_t charge=(t%3==0)?444159:190000;
      if(b.take(t,charge)){minute.push_back({t,charge});used+=charge;total+=charge;}
      while(!minute.empty() && t-minute.front().first>=60000000){used-=minute.front().second;minute.pop_front();}
      assert(used<=4500000 && total<=t/20);
    }
    b.begin(7200000000ULL);assert(!b.take(7200000000ULL,1));return 0;
  }
  if(test=="commands"){
    handleUSBCommand("ARM,RF433920_V1,9999");assert(!armed);
    Serial.input=std::string(110,'X')+"ARM,RF433920_V1,120\n";loop();loop();assert(!armed);
    handleUSBCommand("ARM,RF433920_V1,120");assert(armed);
    handleUSBCommand("ARM,RF433920_V1,120");assert(has("ARM_REJECTED"));
    handleUSBCommand("DISARM");assert(!armed&&LoRa.sleeping);return 0;
  }
  handleUSBCommand("ARM,RF433920_V1,600");assert(armed);
  const int sourceSf=test=="return"?9:7,targetSf=test=="return"?7:9;
  const int targetIndex=targetSf==7?1:25;
  currentSF=sourceSf;currentMatrixIndex=sourceSf==7?1:25;applyDataConfig();
  fakeUs+=60000000;budget.refill(fakeUs);
  if(test=="lease"){fakeUs=leaseEnd*1000;loop();assert(!armed && LoRa.sleeping && LoRa.sent.empty());return 0;}
#ifdef TEST_TX
  LoRa.peer=[&](String s){
    if(s.startsWith("PKT,") && currentSF==sourceSf) LoRa.offer("CFG,42,"+String(targetSf)+",125,5,10");
    if(s.startsWith("READY,") && test!="no_commit") LoRa.offer("COMMIT,42");
    if(s.startsWith("PKT,") && currentSF==targetSf && test!="no_confirm") LoRa.offer("CONFIRM,42");
  };
  if(test=="timeout"){LoRa.stuck=true;loop();assert(!armed&&has("TX_TIMEOUT")&&!has("Packet sent successfully."));return 0;}
  loop();
  if(test=="no_commit"){assert(!armed&&currentSF==7&&sent("READY,")==1&&sent("DONE,")==0);return 0;}
  assert(armed&&currentSF==targetSf&&waitingConfirmation&&sent("READY,")==1&&sent("DONE,")==1);
  for(int i=0;i<3 && armed;++i){fakeUs+=12000000;loop();}
  if(test=="no_confirm"){loop();assert(!armed&&sent("ACCEPT,")==0&&targetProbes==3);return 0;}
  assert(armed&&!waitingConfirmation&&sent("ACCEPT,")==1&&has("NEW DATA CONFIG APPLIED"));
  assert(LoRa.callback==nullptr); // RX polling must not lose RX_DONE to TX ISR.
#else
  handleUSBCommand("SET,25junk");assert(!configPending);
  handleUSBCommand("SET,2");assert(!configPending);
  handleUSBCommand("SET,"+String(targetIndex));assert(configPending&&currentSF==sourceSf);
  LoRa.peer=[&](String s){
    if(s.startsWith("CFG,") && test!="no_ready") LoRa.offer("READY,42");
    if(s.startsWith("COMMIT,") && test!="lost_done") LoRa.offer("DONE,42");
    if(s.startsWith("CONFIRM,") && test!="no_accept") LoRa.offer("ACCEPT,42");
  };
  if(test=="queue_timeout"){fakeUs+=46000000;loop();assert(!armed&&LoRa.sent.empty());return 0;}
  tryPendingConfig();assert(sent("CFG,")==1&&!configPending);
  if(test=="no_ready"){assert(!armed&&sent("COMMIT,")==0);tryPendingConfig();assert(sent("CFG,")==1);return 0;}
  assert(verifyingTarget&&currentSF==sourceSf&&!has("CONFIG_SYNCED,"));
  if(test=="target_timeout"){fakeUs+=46000000;loop();assert(!armed&&!has("CONFIG_SYNCED,"));return 0;}
  LoRa.offer("PKT,2,"+String(targetSf)+",125,5,10,0,NA,NA,0",0,targetSf);loop();
  if(test=="no_accept"){assert(!armed&&currentMatrixIndex==1&&!has("CONFIG_SYNCED,"));return 0;}
  assert(armed&&!verifyingTarget&&currentMatrixIndex==targetIndex&&has("CONFIG_SYNCED,"));
  handleUSBCommand("SET,"+String(sourceSf==7?1:25));assert(!configPending&&sent("CFG,")==1);
#endif
  assert(budget.charged>0);for(auto p:LoRa.powers)assert(p==10);
  handleUSBCommand("DISARM");handleUSBCommand("ARM,RF433920_V1,300");
  assert(currentMatrixIndex==targetIndex && currentSF==targetSf && !switchUsed);
  std::cout<<Serial.out;
}
