#pragma once
#include "hv/json.hpp"
#include <array>
#include <cmath>
#include <cstdlib>
#include <cerrno>
#include <chrono>
#include <string>
#include <limits>
namespace dryer {
using Json=nlohmann::json;
constexpr int Points=240, PollSeconds=15, DefaultAlert=40;
using Clock=std::chrono::steady_clock;
struct Reading {bool valid=false; double temperature=0, humidity=0;};
inline Json field(const Json& j,const char* k){if(!j.is_object())return nullptr;auto i=j.find(k);return i==j.end()?Json():*i;}
inline bool number(const Json& j,double& out) {
 if(j.is_number())out=j.get<double>();
 else if(j.is_string()){
  auto s=j.get<std::string>();if(s.empty()||s.size()>24)return false;
  char* end=nullptr;errno=0;out=std::strtod(s.c_str(),&end);
  if(errno||end==s.c_str()||*end)return false;
 } else return false;
 return std::isfinite(out);
}
inline Reading decode(const Json& reply) {
 Reading r;auto status=field(field(reply,"result"),"status");
 if(field(field(status,"webhooks"),"state")!="ready")return r;
 auto box=field(field(status,"box"),"T1");
 if(field(box,"state")!="connect")return r;
 if(!number(field(box,"temperature"),r.temperature)||!number(field(box,"dry_and_humidity"),r.humidity))return r;
 r.valid=r.temperature>=0&&r.temperature<=100&&r.humidity>=0&&r.humidity<=100;
 return r;
}
inline bool alert_level(int n){return n>=10&&n<=90&&n%5==0;}
inline bool high(const Reading& r,int limit){return r.valid&&r.humidity>=limit;}
struct Sample {Reading r;Clock::time_point at{};};
struct History {
 std::array<Sample,Points> data{};size_t next=0,count=0;
 void add(Reading r,Clock::time_point at){data[next]={r,at};next=(next+1)%Points;if(count<Points)++count;}
 Sample latest()const{return count?data[(next+Points-1)%Points]:Sample{};}
 bool fresh(Clock::time_point now)const{return count&&latest().r.valid&&now-latest().at<=std::chrono::seconds(35);}
 // Fixed wall-time axis: missed, disconnected, and future samples are gaps.
 template<class T> void graph(std::array<T,Points>& temp,std::array<T,Points>& rh,T gap,Clock::time_point now) const {
  temp.fill(gap);rh.fill(gap);
  for(size_t i=0;i<count;++i){
   const auto& s=data[(next+Points-count+i)%Points];
   auto age=std::chrono::duration_cast<std::chrono::seconds>(now-s.at).count();
   if(age<0||age>=Points*PollSeconds)continue;
   size_t j=Points-1-age/PollSeconds;
   temp[j]=s.r.valid?static_cast<T>(std::lround(s.r.temperature)):gap;
   rh[j]=s.r.valid?static_cast<T>(std::lround(s.r.humidity)):gap;
  }
 }
};
Reading fetch_local();
int load_alert(const std::string& path);
bool save_alert(const std::string& path,int value);
}
