#pragma once
#include <array>
#include <cstdint>
#include <span>

namespace mcd2::engine {
// Explicit, inspected layouts; this is not an address-delta scanner or a game
// version override. Actual registry pointers are checked again before use.
struct Layout {
    std::uint32_t steamBuild, timestamp, imageSize;
    std::uint32_t simStart, simStartDispatch, simEndDispatch, pacingDispatch;
    std::uint32_t registryGet, registry, count, add, remove, nameConstructor;
    std::uint32_t simulationCounter, renderCounter;
};
inline constexpr Layout released{
    25647713, 0, 0,
    0x45546f0, 0x4554769, 0x4554679, 0x4557b8a,
    0x12a64d0, 0xba78270, 0x12a7c80, 0x12b4eb0, 0x12bb990, 0x1461040,
    0xbe45f10, 0xbe45f18};
inline constexpr Layout updated{
    25754144, 0xc7fda2fb, 0xce03000,
    0x4555980, 0x45559f9, 0x4555909, 0x4558e1a,
    0x12a6670, 0xba98270, 0x12a7e20, 0x12b5050, 0x12bbb30, 0x1461190,
    0xbe65f90, 0xbe65f98};
inline constexpr Layout hotfix{
    25910487, 0x66e0cb9d, 0xce05000,
    0x4555050, 0x45550c9, 0x4554fd9, 0x45584ea,
    0x12a6670, 0xba9a270, 0x12a7e20, 0x12b5050, 0x12bbb30, 0x1461220,
    0xbe68010, 0xbe68018};

inline constexpr Layout update122{
    26808837, 0x920eccfe, 0xcf6c000,
    0x45690c0, 0x4569139, 0x4569049, 0x456c55a,
    0x12ba5f0, 0xbbdf270, 0x12bbda0, 0x12c8fd0, 0x12cfab0, 0x1474da0,
    0xbfaff80, 0xbfaff88};

inline constexpr Layout wingdk{
    0, 0xc4bf592a, 0xbc81000,
    0x4355200, 0x4355279, 0x4355189, 0x435869a,
    0x1129230, 0xaa7a270, 0x112a9e0, 0x1137cf0, 0x113ea70, 0x12e0b70,
    0xadd9fd0, 0xadd9fd8};

template<class Match>
bool guards(const Layout& l, Match match) {
    constexpr std::array<std::uint8_t,15> simulation{0x48,0x89,0x5c,0x24,0x08,0x48,0x89,0x74,0x24,0x10,0x57,0x48,0x83,0xec,0x30};
    constexpr std::array<std::uint8_t,3> start{0xff,0x50,0x38}, end{0xff,0x50,0x40}, pacing{0xff,0x50,0x30};
    constexpr std::array<std::uint8_t,6> get{0x48,0x83,0xec,0x28,0x8b,0x0d};
    return match(l.simStart,std::span(simulation)) && match(l.simStartDispatch,std::span(start)) &&
        match(l.simEndDispatch,std::span(end)) && match(l.pacingDispatch,std::span(pacing)) &&
        match(l.registryGet,std::span(get));
}
template<class Match>
const Layout* select(std::uint32_t timestamp, std::uint32_t imageSize, Match match) {
    // Preserve the original five signature gates for the historical build.
    if (guards(released,match)) return &released;
    // The new build also guards the registry/name entry points before calling
    // them. PE metadata is not authentication and cannot replace these checks.
    constexpr std::array<std::uint8_t,16> count{0x48,0x89,0x5c,0x24,0x08,0x48,0x89,0x74,0x24,0x18,0x48,0x89,0x54,0x24,0x10,0x57};
    constexpr std::array<std::uint8_t,16> add{0x48,0x89,0x5c,0x24,0x08,0x4c,0x89,0x44,0x24,0x18,0x48,0x89,0x54,0x24,0x10,0x57};
    constexpr std::array<std::uint8_t,16> remove{0x48,0x89,0x54,0x24,0x10,0x57,0x48,0x83,0xec,0x30,0x48,0x89,0x5c,0x24,0x40,0x48};
    constexpr std::array<std::uint8_t,16> name{0x48,0x89,0x5c,0x24,0x08,0x57,0x48,0x83,0xec,0x30,0x48,0x8b,0xd9,0x41,0x8b,0xf8};
    for(const auto* layout:{&updated,&hotfix,&update122,&wingdk}) {
        const auto& l=*layout;
        if(timestamp!=l.timestamp || imageSize!=l.imageSize || !guards(l,match))continue;
        if(!match(l.count,std::span(count)) || !match(l.add,std::span(add)) ||
            !match(l.remove,std::span(remove)) || !match(l.nameConstructor,std::span(name)))continue;
        if(layout==&hotfix) {
            // Independently inspected RIP-relative accesses anchor both new
            // counter locations; a shared address delta is insufficient.
            constexpr std::array<std::uint8_t,7> simulationIncrement{0x48,0xff,0x05,0x0f,0xf6,0xf4,0x08};
            constexpr std::array<std::uint8_t,7> renderRead{0x48,0x8b,0x15,0x60,0x32,0x99,0x09};
            if(!match(0x2f189fa,std::span(simulationIncrement)) || !match(0x24d4db1,std::span(renderRead)))continue;
        }
        if(layout==&update122) {
            constexpr std::array<std::uint8_t,7> simulationIncrement{0x48,0xff,0x05,0xaf,0x37,0x08,0x09};
            constexpr std::array<std::uint8_t,7> renderRead{0x48,0x8b,0x15,0xa0,0x73,0xac,0x09};
            if(!match(0x2f2c7ca,std::span(simulationIncrement)) || !match(0x24e8be1,std::span(renderRead)))continue;
        }
        if(layout==&wingdk) {
            constexpr std::array<std::uint8_t,7> simulationCounter{0x48,0x8b,0x35,0xbb,0x01,0xa3,0x06};
            constexpr std::array<std::uint8_t,7> renderCounter{0x4c,0x89,0x3d,0x2f,0xe8,0xa2,0x06};
            if(!match(0x43a9e0e,std::span(simulationCounter)) || !match(0x43ab7a2,std::span(renderCounter)))continue;
        }
        return layout;
    }
    return nullptr;
}
} // namespace mcd2::engine
