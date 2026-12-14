/*
 * CoverLab V1.1 | ESP32-C3-DevKitM-1 | Arduino-ESP32 3.3.0
 * USB-UART 115200 and BLE notify. No motor/heater/actuator.
 * Bus: TCA9548A 0x70 -> ports 0,1,2: LIS2DW12 pair and ADS1115.
 * Wire layout and validation steps: cover/README.md
 */
#include <Arduino.h>
#include <Wire.h>
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLE2902.h>
#include "packet.h"

constexpr uint8_t MUX=0x70, ADC_ADDR=0x48, SDA_PIN=4, SCL_PIN=5;
constexpr char SVC[]="a48d1200-cc34-4ff0-a559-c6ce8e76b572";
constexpr char TXID[]="a48d1201-cc34-4ff0-a559-c6ce8e76b572";
BLEServer *server;
BLECharacteristic *tx;
volatile bool linked=false, advertiseAgain=false;
class LinkEvents : public BLEServerCallbacks {
  void onConnect(BLEServer*) override { linked=true; }
  void onDisconnect(BLEServer*) override { linked=false; advertiseAgain=true; }
};
bool selectRow(uint8_t r) {
  Wire.beginTransmission(MUX);
  Wire.write(uint8_t(1u<<r));
  return Wire.endTransmission()==0;
}
bool writeReg(uint8_t addr,uint8_t reg,uint16_t val,bool wide=false) {
  Wire.beginTransmission(addr);
  Wire.write(reg);
  if (wide) Wire.write(uint8_t(val>>8));
  Wire.write(uint8_t(val));
  return Wire.endTransmission()==0;
}
bool readReg(uint8_t addr,uint8_t reg,uint8_t *buf,uint8_t n) {
  Wire.beginTransmission(addr); Wire.write(reg);
  if(Wire.endTransmission(false)!=0 || Wire.requestFrom(addr,n)!=n) return false;
  for(uint8_t i=0;i<n;++i) buf[i]=Wire.read();
  return true;
}
bool initAccel(uint8_t addr) {
  uint8_t id;
  // Auto-increment + BDU. 50 Hz high-performance, BW=ODR/4, +/-2 g.
  return readReg(addr,0x0f,&id,1) && id==0x44 &&
         writeReg(addr,0x21,0x0c) && writeReg(addr,0x25,0x40) &&
         writeReg(addr,0x20,0x44);
}
bool readAccel(uint8_t addr,int16_t *dest) {
  uint8_t buf[7];
  if(!readReg(addr,0x27,buf,7) || !(buf[0]&1)) return false;
  for(int i=0;i<3;i++) {
    int16_t raw=int16_t(uint16_t(buf[2*i+1]) | (uint16_t(buf[2*i+2])<<8));
    // Sensor arrows: +X right, +Y toward head, +Z away from sleeper.
    // Software coordinate +Y points toward feet. 14-bit data left aligned.
    dest[i]=int16_t(lroundf((i==1?-1.f:1.f)*raw*1000.f/16384.f));
  }
  return true;
}
int16_t adc[12];
bool started[3]={};
uint32_t requestedAt[3]={};
uint8_t pending[3]={};
bool live[6]={};
uint8_t failures[6]={};
// One single-shot conversion per row at a time. Interleave the four channels
// over a second, 40 ms minimum wait vs ~8 ms conversion. Never use old data
// if a channel read fails. A3 measures each row's 3V3 divider supply.
void analogStep(uint8_t r,uint8_t phase,bool busOK) {
  if(!busOK) {
    for(int j=0;j<4;++j) adc[4*r+j]=MISSING;
    started[r]=false;
    return;
  }
  if(started[r] && millis()-requestedAt[r]>=15) {
    uint8_t buf[2];
    int16_t v=MISSING;
    if(readReg(ADC_ADDR,1,buf,2) && (buf[0]&0x80) && readReg(ADC_ADDR,0,buf,2))
      v=int16_t((uint16_t(buf[0])<<8)|buf[1]);
    adc[4*r+pending[r]]=v;
    started[r]=false;
  }
  if(phase<=18 && phase%6==0 && !started[r]) {
    uint8_t a=phase/6;
    // OS=1 MUX=100..111 PGA=001 (+/-4.096V) MODE=1 DR=100 COMP_QUE=11.
    started[r]=writeReg(ADC_ADDR,1,0xc383u | (uint16_t(a)<<12),true);
    requestedAt[r]=millis(); pending[r]=a;
    if(!started[r]) adc[4*r+a]=MISSING;
  }
}
void setup() {
  Serial.begin(115200);
  Wire.begin(SDA_PIN,SCL_PIN,100000);
  Wire.setTimeOut(6);
  for(auto &v:adc) v=MISSING;
  for(uint8_t r=0;r<3;r++) if(selectRow(r))
    for(uint8_t c=0;c<2;c++) live[2*r+c]=initAccel(0x18+c);
  BLEDevice::init("CoverLab-C3");
  BLEDevice::setMTU(128);
  server=BLEDevice::createServer();
  server->setCallbacks(new LinkEvents());
  auto service=server->createService(SVC);
  tx=service->createCharacteristic(TXID,BLECharacteristic::PROPERTY_NOTIFY);
  tx->addDescriptor(new BLE2902());
  service->start();
  auto adv=BLEDevice::getAdvertising();
  adv->addServiceUUID(SVC);
  adv->setScanResponse(true);
  adv->start();
  delay(150);
}
void broadcast(const CoverFrame &frame) {
  const uint8_t *b=reinterpret_cast<const uint8_t*>(&frame);
  Serial.write(b,sizeof(frame));
  if(!linked) return;
  uint16_t mtu=server->getPeerMTU(server->getConnId());
  if(mtu>=sizeof(frame)+3) {
    tx->setValue(const_cast<uint8_t*>(b),sizeof(frame)); tx->notify();
  } else {
    // Default ATT MTU 23: five ordered fragments, CRC after reassembly.
    uint8_t part[20]={0xcb,uint8_t(frame.seq),0,5};
    for(int i=0; i<5 && linked; i++) {
      part[2]=i;
      size_t n=min(size_t(16),sizeof(frame)-size_t(i*16));
      memcpy(part+4,b+16*i,n);
      tx->setValue(part,n+4); tx->notify();
    }
  }
}
void loop() {
  static uint32_t due=millis(),seq=0;
  if(advertiseAgain) { advertiseAgain=false; server->startAdvertising(); }
  uint32_t now=millis();
  if(int32_t(now-due)<0) { delay(1); return; }
  // Never synthesize missing motion samples, even on slow transfers.
  uint32_t skipped=(now-due)/40;
  due+=(skipped+1)*40; seq+=skipped;
  CoverFrame f={};
  f.magic=0x5643; f.version=1; f.ms=now; f.seq=seq;
  const uint8_t phase=seq%25;
  for(uint8_t r=0;r<3;r++) {
    bool ok=selectRow(r);
    for(uint8_t c=0;c<2;c++) {
      const int i=2*r+c;
      if(ok && !live[i] && phase==0) live[i]=initAccel(0x18+c);
      int16_t v[3];
      if(ok && live[i] && readAccel(0x18+c,v)) {
        f.mask|=1<<i; failures[i]=0;
        for(int k=0;k<3;++k) f.mg[i*3+k]=v[k];
      } else {
        for(int k=0;k<3;++k) f.mg[i*3+k]=MISSING;
        if(live[i] && ++failures[i]>=5) live[i]=false;
      }
    }
    analogStep(r,phase,ok);
  }
  for(int i=0;i<12;i++) f.adc[i]=adc[i];
  f.crc=coverCRC(reinterpret_cast<const uint8_t*>(&f),sizeof(f)-2);
  broadcast(f); seq++;
}
