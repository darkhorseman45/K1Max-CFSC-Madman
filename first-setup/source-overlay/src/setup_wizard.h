#pragma once
#include <functional>
#include <string>
class KWebSocketClient;
namespace setup_wizard {
void init(KWebSocketClient&);
void open();
void tool(const std::string&, std::function<void(const std::string&)>);
}
