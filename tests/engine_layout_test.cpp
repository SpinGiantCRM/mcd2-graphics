#include "../src/latency/engine_layout.hpp"
#include <algorithm>
#include <cassert>
#include <iostream>
#include <map>
#include <set>
#include <vector>

using namespace mcd2::engine;
using Image = std::map<std::uint32_t,std::vector<std::uint8_t>>;
static auto reader(const Image& image) {
    return [&image](std::uint32_t rva,std::span<const std::uint8_t> expected) {
        const auto it=image.find(rva);
        return it!=image.end() && std::equal(expected.begin(),expected.end(),it->second.begin(),it->second.end());
    };
}
int main() {
    Image oldImage, newImage, gdkImage;
    assert(guards(released,[&](auto rva,auto bytes){oldImage[rva]={bytes.begin(),bytes.end()};return true;}));
    const std::set<std::uint32_t> addresses{updated.simStart,updated.simStartDispatch,updated.simEndDispatch,
        updated.pacingDispatch,updated.registryGet,updated.count,updated.add,updated.remove,updated.nameConstructor};
    assert(select(updated.timestamp,updated.imageSize,[&](auto rva,auto bytes){
        if(!addresses.contains(rva))return false;
        newImage[rva]={bytes.begin(),bytes.end()};return true;
    })==&updated);
    assert(oldImage.size()==5 && newImage.size()==9);
    assert(select(0,0,reader(oldImage))==&released);
    assert(select(updated.timestamp,updated.imageSize,reader(oldImage))==&released);
    assert(select(updated.timestamp,updated.imageSize,reader(newImage))==&updated);
    assert(!select(updated.timestamp^1,updated.imageSize,reader(newImage)));
    assert(!select(updated.timestamp,updated.imageSize-1,reader(newImage)));
    assert(!select(updated.timestamp,updated.imageSize,reader(Image{})));
    const std::set<std::uint32_t> gdkAddresses{wingdk.simStart,wingdk.simStartDispatch,wingdk.simEndDispatch,
        wingdk.pacingDispatch,wingdk.registryGet,wingdk.count,wingdk.add,wingdk.remove,wingdk.nameConstructor,
        0x43a9e0e,0x43ab7a2};
    assert(select(wingdk.timestamp,wingdk.imageSize,[&](auto rva,auto bytes){
        if(!gdkAddresses.contains(rva))return false;
        gdkImage[rva]={bytes.begin(),bytes.end()};return true;
    })==&wingdk);
    assert(gdkImage.size()==11);
    assert(!select(wingdk.timestamp^1,wingdk.imageSize,reader(gdkImage)));
    assert(!select(wingdk.timestamp,wingdk.imageSize-1,reader(gdkImage)));
    assert(!select(updated.timestamp,updated.imageSize,reader(gdkImage)));
    assert(!select(wingdk.timestamp,wingdk.imageSize,reader(newImage)));
    unsigned rejects=0;
    for(const auto* reference:{&oldImage,&newImage})for(const auto& [rva,bytes]:*reference) {
        auto missing=*reference;missing.erase(rva);
        assert(!select(updated.timestamp,updated.imageSize,reader(missing)));++rejects;
        for(std::size_t n=0;n<bytes.size();++n) {
            auto corrupt=*reference;corrupt[rva][n]^=1;
            assert(!select(updated.timestamp,updated.imageSize,reader(corrupt)));++rejects;
        }
    }
    Image mixed;
    for(const auto& [rva,bytes]:gdkImage) {
        auto missing=gdkImage;missing.erase(rva);
        assert(!select(wingdk.timestamp,wingdk.imageSize,reader(missing)));++rejects;
        for(std::size_t n=0;n<bytes.size();++n) {
            auto corrupt=gdkImage;corrupt[rva][n]^=1;
            assert(!select(wingdk.timestamp,wingdk.imageSize,reader(corrupt)));++rejects;
        }
    }
    mixed[released.simStart]=oldImage.at(released.simStart);
    mixed[updated.simStartDispatch]=newImage.at(updated.simStartDispatch);
    assert(!select(updated.timestamp,updated.imageSize,reader(mixed)));
    // Explicit maps retain their independent counter and registry identities.
    assert(released.registryGet==0x12a64d0 && released.registry==0xba78270);
    assert(released.count==0x12a7c80 && released.add==0x12b4eb0 && released.remove==0x12bb990);
    assert(released.nameConstructor==0x1461040 && released.simulationCounter==0xbe45f10 && released.renderCounter==0xbe45f18);
    assert(updated.renderCounter==updated.simulationCounter+8);
    for(const auto rva:addresses)assert(rva<updated.imageSize);
    Image hotfixImage;
    const std::set<std::uint32_t> hotfixAddresses{hotfix.simStart,hotfix.simStartDispatch,hotfix.simEndDispatch,
        hotfix.pacingDispatch,hotfix.registryGet,hotfix.count,hotfix.add,hotfix.remove,hotfix.nameConstructor,
        0x2f189fa,0x24d4db1};
    assert(select(hotfix.timestamp,hotfix.imageSize,[&](auto rva,auto bytes){
        if(!hotfixAddresses.contains(rva))return false;
        hotfixImage[rva]={bytes.begin(),bytes.end()};return true;
    })==&hotfix);
    assert(hotfixImage.size()==11 && hotfix.steamBuild==25910487);
    assert(select(hotfix.timestamp,hotfix.imageSize,reader(hotfixImage))==&hotfix);
    assert(!select(hotfix.timestamp^1,hotfix.imageSize,reader(hotfixImage)));
    assert(!select(hotfix.timestamp,hotfix.imageSize-1,reader(hotfixImage)));
    assert(!select(updated.timestamp,updated.imageSize,reader(hotfixImage)));
    assert(hotfix.registry==0xba9a270 && hotfix.simulationCounter==0xbe68010 && hotfix.renderCounter==0xbe68018);
    for(const auto& [rva,bytes]:hotfixImage){
        auto missing=hotfixImage;missing.erase(rva);assert(!select(hotfix.timestamp,hotfix.imageSize,reader(missing)));++rejects;
        for(std::size_t n=0;n<bytes.size();++n){auto corrupt=hotfixImage;corrupt[rva][n]^=1;assert(!select(hotfix.timestamp,hotfix.imageSize,reader(corrupt)));++rejects;}
    }
    Image update122Image;
    const std::set<std::uint32_t> update122Addresses{update122.simStart,update122.simStartDispatch,update122.simEndDispatch,
        update122.pacingDispatch,update122.registryGet,update122.count,update122.add,update122.remove,update122.nameConstructor,
        0x2f2c7ca,0x24e8be1};
    assert(select(update122.timestamp,update122.imageSize,[&](auto rva,auto bytes){
        if(!update122Addresses.contains(rva))return false;
        update122Image[rva]={bytes.begin(),bytes.end()};return true;
    })==&update122);
    assert(update122Image.size()==11 && update122.steamBuild==26808837);
    assert(select(update122.timestamp,update122.imageSize,reader(update122Image))==&update122);
    assert(!select(update122.timestamp^1,update122.imageSize,reader(update122Image)));
    assert(!select(update122.timestamp,update122.imageSize-1,reader(update122Image)));
    assert(!select(updated.timestamp,updated.imageSize,reader(update122Image)));
    assert(update122.registry==0xbbdf270 && update122.simulationCounter==0xbfaff80 && update122.renderCounter==0xbfaff88);
    for(const auto& [rva,bytes]:update122Image){
        auto missing=update122Image;missing.erase(rva);assert(!select(update122.timestamp,update122.imageSize,reader(missing)));++rejects;
        for(std::size_t n=0;n<bytes.size();++n){auto corrupt=update122Image;corrupt[rva][n]^=1;assert(!select(update122.timestamp,update122.imageSize,reader(corrupt)));++rejects;}
    }
    assert(!select(update122.timestamp,update122.imageSize,reader(hotfixImage)));
    assert(!select(hotfix.timestamp,hotfix.imageSize,reader(update122Image)));
    for(const auto* other:{&newImage,&gdkImage})assert(!select(update122.timestamp,update122.imageSize,reader(*other)));
    assert(wingdk.registry==0xaa7a270 && wingdk.simulationCounter==0xadd9fd0 && wingdk.renderCounter==0xadd9fd8);
    std::cout<<"Five explicit engine layouts passed; "<<rejects<<" missing/corrupt guards rejected; unknown and mixed layouts refused.\n";
}
