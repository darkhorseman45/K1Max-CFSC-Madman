#include "dryer_monitor_model.h"
#include <fstream>
#include <cstdio>
#include <unistd.h>
#include <sys/stat.h>
namespace dryer {
int load_alert(const std::string& path){
 std::ifstream in(path);int n;char ch;
 if(in>>n && !(in>>ch) && alert_level(n))return n;
 return DefaultAlert;
}
bool save_alert(const std::string& path,int value){
 if(!alert_level(value))return false;
 std::string name=path+".XXXXXX";
 int fd=mkstemp(&name[0]);if(fd<0)return false;
 std::string body=std::to_string(value)+"\n";
 bool ok=write(fd,body.data(),body.size())==static_cast<ssize_t>(body.size())&&fsync(fd)==0;
 if(close(fd)!=0)ok=false;
 if(ok)ok=rename(name.c_str(),path.c_str())==0;
 if(!ok)unlink(name.c_str());
 return ok;
}
}
