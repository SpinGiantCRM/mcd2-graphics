#include "../src/providers/custom_provider.hpp"
#include <cassert>
#include <string>
using namespace mcd2::providers;
int main(){
 const std::string h(64,'a');const auto good="schema=1\nname=My Renderer-2\nsha256="+h+"\n";
 auto p=parseCustomProvider(good);assert(p&&p->name=="My Renderer-2"&&p->sha256==h);
 assert(parseCustomProvider("schema=1\r\nname=A\r\nsha256="+h+"\r\n"));
 for(auto bad:{std::string{},std::string("schema=2\nname=A\nsha256=")+h,"name=A\nsha256="+h,"schema=1\nsha256="+h,std::string("schema=1\nname=A\n"),
  "schema=1\nname=../x\nsha256="+h,"schema=1\nname=a/b\nsha256="+h,"schema=1\nname=a\\b\nsha256="+h,"schema=1\nname=a.b\nsha256="+h,"schema=1\nname=C:\nsha256="+h,
  "schema=1\nname= a\nsha256="+h,"schema=1\nname=A\nsha256="+std::string(64,'A'),"schema=1\nname=A\nsha256="+std::string(63,'a'),
  good+"schema=1\n",good+"name=B\n",good+"extra=1\n",good+"junk\n",std::string(1025,'a')})assert(!parseCustomProvider(bad));
}
