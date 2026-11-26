#pragma once
struct TinyGPSPlus {
  struct Location{bool isValid(){return false;}unsigned age(){return 9999;}double lat(){return 0;}double lng(){return 0;}}location;
  struct Sat{bool isValid(){return false;}int value(){return 0;}}satellites;
  void encode(int){}
};
