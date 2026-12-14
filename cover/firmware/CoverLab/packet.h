#pragma once
#include <stdint.h>
#include <stddef.h>
constexpr int16_t MISSING=-32768;
struct __attribute__((packed)) CoverFrame {
  uint16_t magic;
  uint8_t version,mask;
  uint32_t seq,ms;
  int16_t mg[18],adc[12];
  uint16_t crc;
};
static_assert(sizeof(CoverFrame)==74,"wire protocol mismatch");
inline uint16_t coverCRC(const uint8_t *p,size_t n) {
  uint16_t c=0xffff;
  while(n--) {
    c^=uint16_t(*p++)<<8;
    for(int k=0;k<8;k++) c=(c&0x8000)?(c<<1)^0x1021:c<<1;
  }
  return c;
}
