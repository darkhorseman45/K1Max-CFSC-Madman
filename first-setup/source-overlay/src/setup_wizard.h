#pragma once
#include <functional>
#include <string>
class KWebSocketClient;
namespace setup_wizard {
void init(KWebSocketClient&);
void open();
void return_from(const std::string& name);
void tool(const std::string&, std::function<void(const std::string&)>);
}
