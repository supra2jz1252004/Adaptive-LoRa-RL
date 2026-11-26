#pragma once
#include <cstdint>
#include <cstdarg>
#include <cstdio>
#include <string>
#include <sstream>
#include <iomanip>
#include <type_traits>
#include <functional>
#include <vector>
#include <deque>
#include <algorithm>
#include <cassert>
#include <iostream>
using std::size_t;
class String {
public:
  std::string v;
  String() {} String(const char*s):v(s){} String(std::string s):v(s){}
  template<class T,typename std::enable_if<std::is_integral<T>::value,int>::type=0>
  String(T n):v(std::to_string(n)){}
  String(double d,int digits) {std::ostringstream o;o<<std::fixed<<std::setprecision(digits)<<d;v=o.str();}
  size_t length() const{return v.size();} char charAt(size_t n) const{return n<v.size()?v[n]:0;}
  char operator[](size_t n) const{return charAt(n);}
  const char*c_str() const{return v.c_str();}
  String substring(size_t a,size_t b=std::string::npos) const{return v.substr(a,b==std::string::npos?b:b-a);}
  bool startsWith(const String&s) const{return v.compare(0,s.v.size(),s.v)==0;}
  String&operator+=(const String&s){v+=s.v;return *this;} String&operator+=(char c){v+=c;return *this;}
  friend String operator+(const String&a,const String&b){return a.v+b.v;}
  friend bool operator==(const String&a,const String&b){return a.v==b.v;}
  friend bool operator!=(const String&a,const String&b){return !(a==b);}
  friend std::ostream&operator<<(std::ostream&o,const String&s){return o<<s.v;}
};
static uint64_t fakeUs=0;
static std::function<void()> clockHook;
static void delay(unsigned long ms){fakeUs+=uint64_t(ms)*1000;if(clockHook)clockHook();}
static const int SERIAL_8N1=0;
class HardwareSerial {
public:
  std::string out,input;
  HardwareSerial(int=0){} void begin(int,int=0,int=0,int=0){}
  void printf(const char*fmt,...){char b[2048];va_list ap;va_start(ap,fmt);vsnprintf(b,sizeof(b),fmt,ap);va_end(ap);out+=b;}
  int available(){return input.size();} int read(){char c=input[0];input.erase(0,1);return (unsigned char)c;}
  template<class T>void print(const T&n){std::ostringstream s;s<<n;out+=s.str();}
  template<class T>void println(const T&n){print(n);out+='\n';} void println(){out+='\n';}
};
static HardwareSerial Serial;
