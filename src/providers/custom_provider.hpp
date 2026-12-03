#pragma once
#include <algorithm>
#include <optional>
#include <string>
#include <string_view>

namespace mcd2::providers {
// A user opts in to one externally supplied frame-generation module by writing
// MCD2Graphics/custom/provider.cfg. The file names a folder and the exact hash:
//   schema=1
//   name=Example
//   sha256=<64 lowercase hex>
// The module is custom/<name>/dlssg/nvngx_dlssg.dll and must export the
// NVSDK_NGX_D3D12_* contract. Nothing is bundled, downloaded or trusted by name.
struct CustomProvider {std::string name,sha256;};
inline bool customNameValid(std::string_view name){
    if(name.empty()||name.size()>64||name.front()==' '||name.back()==' ')return false;
    return std::all_of(name.begin(),name.end(),[](char c){
        return (c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')||c==' '||c=='-'||c=='_';});
}
inline std::optional<CustomProvider> parseCustomProvider(std::string_view text){
    if(text.empty()||text.size()>1024)return {};
    CustomProvider result;bool schema=false;
    while(!text.empty()){
        auto end=text.find('\n');auto line=text.substr(0,end);
        text=end==std::string_view::npos?std::string_view{}:text.substr(end+1);
        if(!line.empty()&&line.back()=='\r')line.remove_suffix(1);
        if(line.empty())continue;
        auto split=line.find('=');if(split==std::string_view::npos)return {};
        auto key=line.substr(0,split),value=line.substr(split+1);
        if(key=="schema"){if(schema||value!="1")return {};schema=true;}
        else if(key=="name"){if(!result.name.empty()||!customNameValid(value))return {};result.name=value;}
        else if(key=="sha256"){
            if(!result.sha256.empty()||value.size()!=64||!std::all_of(value.begin(),value.end(),[](char c){return (c>='0'&&c<='9')||(c>='a'&&c<='f');}))return {};
            result.sha256=value;
        }else return {};
    }
    if(!schema||result.name.empty()||result.sha256.empty())return {};
    return result;
}
}
