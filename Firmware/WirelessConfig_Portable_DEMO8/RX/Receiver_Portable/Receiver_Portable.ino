#define PORTABLE_ROLE_TX 0
#include "PortableRadio.h"
uint64_t txBoot=0,lastData=0,lastStatus=0,deadline=0;uint32_t txn=0,lastSeq=0;
unsigned stable=1,target=1,requests=0,confirmTries=0,switchCount=0;
bool pending=false,verifying=false,locked=false;
void recover(const char*why){
 pending=verifying=false;locked=true;armed=false;stable=target=1;
 apply(1);event(why,txn,1); // passive baseline rendezvous; no recovery transmission
}
Frame request(Kind kind){Frame f;f.kind=kind;f.peer=txBoot;f.txn=txn;f.config=stable;f.target=target;return f;}
void commandRX(const String&s){
 if(s=="STATUS"){status();return;}
 if(s=="DISARM"){recover("HOST_DISARM");return;}
 if(s.startsWith("ARM,P2,")&&field(s,3)==""){
  uint32_t seconds=0;if(!radioOK||armed||!uintField(field(s,2),seconds)||seconds<30||seconds>MAX_LEASE_SECONDS){event("ARM_REJECTED");return;}
  armed=true;leaseEnd=clockMs()+uint64_t(seconds)*1000;locked=false;switchCount=0;event("ARMED",0,stable);status();return;}
 if(s.startsWith("SET,")&&field(s,3)==""){
  uint32_t id=0,newTxn=0;
  if(!uintField(field(s,1),id)||!uintField(field(s,2),newTxn)||!newTxn||newTxn==txn||!eligible(id)
   ||!active()||locked||pending||verifying||id==stable||!txBoot||clockMs()-lastData>packetFreshMs(stable)
   ||leaseEnd-clockMs()<verificationMs(stable,id)+5000||switchCount>=4){event("SET_REJECTED",newTxn,id);return;}
  target=id;txn=newTxn;pending=true;requests=confirmTries=0;deadline=clockMs()+requestTimeoutMs(stable);
  ++switchCount;event("QUEUED",txn,target);return;
 }
 event("COMMAND_REJECTED");
}
void handshake(){
 if(!pending||!active())return;
 if(++requests>2){recover("NO_READY_RECOVERY");return;}
 apply(CONTROL_CONFIG);delay(30);Frame f;
 if(!sendFrame(request(CFG),CONTROL_CONFIG)){recover("CFG_FAILED");return;}
 event("CFG_SENT",txn,target);
 if(!waitFrame(f,READY,txBoot,txn)||f.target!=target){apply(stable);event("READY_TIMEOUT",txn,target);return;}
 delay(30);
 if(!sendFrame(request(COMMIT),CONTROL_CONFIG)){recover("COMMIT_FAILED");return;}
 bool done=waitFrame(f,DONE,txBoot,txn);
 pending=false;verifying=true;deadline=clockMs()+confirmTimeoutMs(target);
 if(!apply(target)){recover("TARGET_REGISTERS");return;}
 event(done?"DONE_RECEIVED":"DONE_UNKNOWN_WAIT_DATA",txn,target);
}
void confirm(){
 if(++confirmTries>2){recover("ACCEPT_RECOVERY");return;}
 apply(CONTROL_CONFIG);delay(30);Frame f;
 if(!sendFrame(request(CONFIRM),CONTROL_CONFIG)){recover("CONFIRM_FAILED");return;}
 if(!waitFrame(f,ACCEPT,txBoot,txn)||f.config!=target){apply(target);event("ACCEPT_TIMEOUT",txn,target);return;}
 verifying=false;stable=target;apply(stable);event("SYNCED",txn,stable);status();
}
void reportData(const Frame&f,int rssi,int snr){
 uint8_t regs[9];readRegs(regs);
 telemetry("DATA,"+hexBytes(&f,sizeof(f))+","+String(actualConfig)+","+hexBytes(regs,9)+","+String(rssi)+","+String(snr));
 // Existing Tkinter GUI can still display DATA (its old loss estimates are not used for new learning).
 Config c=config(f.config);Serial.print("DATA,");Serial.print(f.seq);Serial.print(",");Serial.print(c.sf);
 Serial.print(",");Serial.print(c.bw);Serial.print(",");Serial.print(c.cr);Serial.print(",");Serial.print(c.power);
 Serial.print(",");Serial.print(f.fix);Serial.print(",");
 if(f.fix){Serial.print(f.lat/1e6,6);Serial.print(",");Serial.print(f.lon/1e6,6);}else Serial.print("NA,NA");
 Serial.print(",");Serial.print(f.sats);Serial.print(",");Serial.print(rssi);Serial.print(",");Serial.println(snr/4.0,2);
}
void setup(){setupRadio();}
void loop(){
 usb(commandRX);if(!radioOK)return;
 bool was=armed;active();if(was&&!armed)recover("LEASE_EXPIRED");
 if(clockMs()-lastStatus>=5000){lastStatus=clockMs();status();}
 if((pending||verifying)&&clockMs()>=deadline){recover("SWITCH_TIMEOUT");}
 if(stable!=1&&!verifying&&clockMs()-lastData>=linkTimeoutMs(stable)){recover("LINK_TIMEOUT");}
 Frame f;if(!readFrame(f)||f.kind!=DATA)return;
 int rssi=LoRa.packetRssi(),snr=int(LoRa.packetSnr()*4);
 if(f.config!=actualConfig||!(f.flags&1)||!registersOK(actualConfig)) {event("DATA_PHY_REJECTED",f.txn,f.config);return;}
 if(txBoot&&f.boot!=txBoot){txBoot=f.boot;lastSeq=0;recover("TX_SESSION_CHANGED");return;}
 if(!txBoot)txBoot=f.boot;
 bool fresh=f.seq>lastSeq;
 reportData(f,rssi,snr); // preserve duplicates as observations, never trigger another RF exchange
 if(!fresh)return;lastSeq=f.seq;lastData=clockMs();
 if(verifying){if(f.txn==txn&&f.peer==bootId)confirm();return;}
 if(f.config!=stable){recover("CONFIG_MISMATCH");return;}
 if(pending){handshake();return;}
 if(active()&&stable!=1&&f.txn==txn&&f.peer==bootId){
  apply(CONTROL_CONFIG);delay(30);if(!sendFrame(request(KEEP),CONTROL_CONFIG)){recover("KEEP_FAILED");return;}apply(stable);
 }
}
