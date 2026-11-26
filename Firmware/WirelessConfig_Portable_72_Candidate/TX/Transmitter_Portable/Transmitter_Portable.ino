#define PORTABLE_ROLE_TX 1
#include "PortableRadio.h"
#include <TinyGPSPlus.h>
TinyGPSPlus gps;HardwareSerial gpsSerial(2);TxSwitch switchState;
uint32_t sequence=0,attempts=0;uint64_t previous=0,buttonDown=0;bool released=false,buttonReady=false;
void gpsRead(){for(int i=0;i<256&&gpsSerial.available();++i)gps.encode(gpsSerial.read());}
void armLocal(){
 if(!radioOK)return;
 bootId=newIdentity();switchState=TxSwitch();sequence=attempts=0;leaseEnd=clockMs()+uint64_t(MAX_LEASE_SECONDS)*1000;
 armed=true;previous=clockMs();if(!apply(1)){disarm("ARM_REGISTERS");return;}event("LOCAL_ARM_3600",0,1);
}
void button(){
 // Existing BOOT/GPIO0 only AFTER normal boot; release then hold >=3s then release.
 // Holding through EN/reset is bootloader entry, not activation.
 bool down=digitalRead(0)==LOW;
 if(!down&&!buttonDown){released=true;return;}
 if(down&&released&&!buttonDown)buttonDown=clockMs();
 if(down&&buttonDown&&clockMs()-buttonDown>=3000)buttonReady=true;
 if(!down&&buttonDown){if(buttonReady){if(armed)disarm("LOCAL_DISARM");else armLocal();}
   buttonDown=0;buttonReady=false;released=true;}
}
Frame reply(Kind kind,uint64_t peer,uint32_t txn){Frame f;f.kind=kind;f.peer=peer;f.txn=txn;f.config=switchState.active;f.target=switchState.target;f.epoch=switchState.epoch;f.count=attempts;return f;}
void control(){
 if(!apply(CONTROL_CONFIG)){disarm("CONTROL_REGISTERS");return;}
 uint64_t start=clockMs();Frame f;
 while(active()&&clockMs()-start<900){
  gpsRead();if(!readFrame(f)){delay(1);continue;}
  if(f.peer!=bootId)continue;
  if(f.kind==KEEP){switchState.keep(f.boot,f.txn,clockMs());continue;}
  if(f.kind==CONFIRM&&switchState.confirm(f.boot,f.txn,clockMs())){
    delay(30);if(!sendFrame(reply(ACCEPT,f.boot,f.txn),CONTROL_CONFIG))disarm("ACCEPT_FAILED");break;}
  if(f.kind!=CFG||!switchState.propose(f.boot,f.txn,f.target,clockMs()))continue;
  uint64_t peer=f.boot;uint32_t txn=f.txn;delay(30);
  if(!sendFrame(reply(READY,peer,txn),CONTROL_CONFIG)){disarm("READY_FAILED");break;}
  if(!waitFrame(f,COMMIT,peer,txn)){event("NO_COMMIT",txn,switchState.active);break;}
  uint32_t before=switchState.epoch;
  if(!switchState.commit(peer,txn,clockMs()))break;
  if(switchState.epoch!=before)attempts=0;
  if(!apply(switchState.active)){disarm("TARGET_REGISTERS");break;}
  Frame done=reply(DONE,peer,txn);done.flags=registersOK(switchState.active)?1:0;delay(30);
  if(!sendFrame(done,CONTROL_CONFIG))disarm("DONE_FAILED");
  event("APPLIED",txn,switchState.active);break;
 }
 if(active()&&!apply(switchState.active))disarm("RESTORE_REGISTERS");
}
void commandTX(const String&s){if(s=="STATUS")status();else if(s=="DISARM")disarm("USB_DISARM");else event("LOCAL_BUTTON_REQUIRED");}
void setup(){setupRadio();gpsSerial.begin(9600,SERIAL_8N1,16,17);pinMode(0,INPUT_PULLUP);}
void loop(){
 gpsRead();usb(commandTX);button();if(!active())return;
 if(switchState.tick(clockMs())){attempts=0;event("RECOVERY_BASELINE",switchState.txn,1);apply(1);}
 if(clockMs()-previous<PERIOD_MS)return;
 previous=clockMs();budget.refill(clockUs());
 if(budget.credit<reserveUs(switchState.active)+2*reserveUs(CONTROL_CONFIG))return; // retain room for a bounded handshake
 if(!apply(switchState.active)){disarm("DATA_REGISTERS");return;}
 Frame f=reply(DATA,switchState.peer,switchState.txn);f.seq=++sequence;f.count=++attempts;
 f.flags=registersOK(switchState.active)?(switchState.confirmed&&!switchState.pending?7:3):0;
 f.fix=gps.location.isValid()&&gps.location.age()<5000;
 f.lat=f.fix?int32_t(gps.location.lat()*1e6):0;f.lon=f.fix?int32_t(gps.location.lng()*1e6):0;
 f.sats=gps.satellites.isValid()?min(unsigned(gps.satellites.value()),99U):0;
 if(!sendFrame(f,switchState.active)){disarm("DATA_FAILED");return;}
 control();
}

