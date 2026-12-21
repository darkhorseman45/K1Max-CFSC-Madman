#include "dryer_monitor_model.h"
#include "hv/requests.h"
namespace dryer {
Reading fetch_local(){
 try{
  auto req=std::make_shared<HttpRequest>();
  req->method=HTTP_GET;
  req->url="http://127.0.0.1:7125/printer/objects/query?box&webhooks";
  req->SetConnectTimeout(2);req->SetTimeout(3);req->AllowRedirect(false);
  hv::HttpClient client;HttpResponse response;
  if(client.send(req.get(),&response)!=0||response.status_code!=200||response.body.size()>65536)return {};
  return decode(Json::parse(response.body));
 }catch(...){return {};}
}
}
