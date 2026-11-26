#pragma once
#include <stdint.h>
#include <stddef.h>
typedef uint8_t byte;
typedef bool boolean;
#define MSBFIRST 1
#define SPI_MODE0 0
#define OUTPUT 1
#define INPUT 0
#define HIGH 1
#define LOW 0
#define RISING 1
#define HEX 16
#define B111 7
#define B1000 8
#define bitWrite(value, bit, bitvalue) ((bitvalue) ? ((value) |= (1UL << (bit))) : ((value) &= ~(1UL << (bit))))
inline void pinMode(int,int) {}
inline void digitalWrite(int,int) {}
inline void delay(unsigned long) {}
inline void yield() {}
inline int digitalPinToInterrupt(int p) { return p; }
inline void attachInterrupt(int,void(*)(),int) {}
inline void detachInterrupt(int) {}
class Stream {
 public:
  virtual ~Stream() {}
  virtual size_t write(uint8_t)=0;
  virtual size_t write(const uint8_t*,size_t)=0;
  virtual int available()=0;
  virtual int read()=0;
  virtual int peek()=0;
  virtual void flush()=0;
  void setTimeout(unsigned long) {}
  template<class T> void print(T,int=10) {}
  template<class T> void println(T,int=10) {}
};
