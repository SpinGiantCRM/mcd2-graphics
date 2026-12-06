#pragma once
#include <algorithm>
#include <array>
#include <cstdint>
// Nanosecond clock values. This policy never sleeps or calls DXGI, so cadence,
// gap admission, finite deadlines and backpressure can be checked deterministically.
namespace mcd2::mfg {
struct PhaseSchedule {
 std::uint64_t start{},step{},end{};unsigned count{},sync{};bool limited{};
 explicit operator bool()const{return count>=2&&step&&end>=start;}
 std::uint64_t deadline(unsigned phase)const{return phase<count?start+step*phase:0;}
};
class RealCadence {
 std::uint64_t previous_{},period_{};unsigned samples_{};
public:
 void reset(){previous_=period_=0;samples_=0;}
 bool observe(std::uint64_t arrival,std::uint64_t priorOwnedTime=0){
  if(!arrival||!previous_||arrival<=previous_){previous_=arrival;period_=0;samples_=0;return false;}
  auto delta=arrival-previous_;previous_=arrival;if(priorOwnedTime>=delta){period_=0;samples_=0;return false;}delta-=priorOwnedTime;
  if(delta<2000000||delta>250000000){period_=0;samples_=0;return false;}
  // A paced period from 4x up is often more than twice the unpaced one. Treating
  // that as a stall dropped the cadence after every batch, so Fixed 6x on a
  // GPU-bound Radeon cycled one batch and three real-frame fallbacks. A longer
  // period below the stall limit re-seeds the estimate; a sudden drop restarts it.
  if(period_&&delta>period_*2){period_=delta;return samples_>=2;}
  if(period_&&delta*2<period_){period_=delta;samples_=1;return false;}
  period_=period_?(period_*3+delta)/4:delta;++samples_;return samples_>=2;
 }
 std::uint64_t period()const{return samples_>=2?period_:0;}
 PhaseSchedule schedule(std::uint64_t now,std::uint64_t previousPresentation,unsigned multiplier,std::uint64_t refresh,unsigned sync,bool tearing,std::uint64_t owned=0)const{
  auto period=this->period();if(!now||!period||!refresh||multiplier<2||multiplier>6||sync>4||(tearing&&sync))return {};
  period=std::max(period,refresh*sync);
  // Explicit real-frame limiter: a requested multiplier cannot exceed the
  // actual output refresh. One-batch backpressure applies this cadence.
  // It also applies with V-Sync off: phases spread over an unclamped measured
  // period ran away on a GPU-bound Radeon 860M (real period ~100 -> ~250 ms in
  // a sawtooth, 4-7 fps) where the limiter holds a steady 10 fps at 6x/60 Hz.
  // AdaptiveMultiplier lowers the software count instead of lifting this.
  bool limited=period/multiplier<refresh;period=std::max(period,refresh*multiplier);
  if(period>250000000)return {};
  // The game is held until a batch ends, so the next measured period follows
  // where this batch puts the real frame. Shifting a late batch (images ready
  // after the first phase was due) lengthened every period by the delay, and
  // pacing a full measured period gave the game no way to get faster: on a
  // GPU-bound Radeon 860M the period climbed to the 250 ms limit and reset, at
  // every count (7 December 2026 trace). The real frame instead keeps its slot,
  // 1/16 short of the measured period, and a late batch compresses its
  // remaining phases toward it, never below one refresh interval.
  const auto measured=period,minimum=refresh*(sync?sync:1u);
  if(!limited)period=std::max(period-period/16,refresh*multiplier);
  auto step=period/multiplier;
  auto start=std::max(now,previousPresentation?previousPresentation+step:now);
  if(previousPresentation&&now>previousPresentation+step){
   const auto slot=previousPresentation+period,fit=slot>now?(slot-now)/(multiplier-1):0;
   step=std::max(minimum,std::min(step,fit));
  }
  // A missed complete interval is a real-frame fallback, never a catch-up burst.
  // Arrival to Present includes our own blocking generation. Only delay beyond
  // that measured work is a missed game interval.
  if(owned>250000000||now<previous_||owned>now-previous_)return {};
  if(start-now>period||now-previous_-owned>measured)return {};
  return {start,step,start+step*(multiplier-1),multiplier,sync?1u:0u,limited};
 }
};
// Chooses how many frames to show per real frame, within [2, request], from what
// each multiplier actually delivers. Output is held to the refresh, so a request
// the display cannot show only lowers the real rate (60 Hz at 6x: at most 10 real
// fps) and adds input delay without any smoother picture. Generated frames also
// take GPU time from real rendering on a GPU-bound system.
//
// It starts at the request and records the real period (arrival to arrival) of
// each multiplier it runs. It then targets the smallest recorded multiplier whose
// shown rate is within Gain of the best recorded one (or fills the refresh): the
// same smoothness with fewer generated frames and less latency. Recorded steps
// are compared globally, not only with neighbours, because real periods are not
// linear in the count. While a step below is unmeasured or older than Retry ms it
// is probed, so the choice follows the scene; a target is re-measured on arrival.
class AdaptiveMultiplier {
 // shown: frames actually presented per real frame, x1000 (EMA). A slow GPU
 // misses phase deadlines, so a high count can show far fewer than m frames.
 struct Stat {std::uint64_t period{},measuredAt{},shown{};unsigned samples{};};
 std::array<Stat,7> stat_{};unsigned current_{},frames_{};
 static std::uint64_t output(const Stat& s,unsigned m){return s.period?(s.shown?s.shown:std::uint64_t(m)*1000)*1000000000ull/s.period:0;} // milli-fps
public:
 // After a change each real period depends on the previous one, so the period
 // drifts for several frames while the queue and the generation workload
 // settle (Radeon 860M: about 20 frames, from ~50 ms toward m x 35 ms).
 // Measuring after 3 frames made higher steps look better than they were and
 // the step wandered between 2x and 6x.
 static constexpr unsigned Skip=12,Settle=12;             // frames ignored / measured after a change
 // A probe costs Skip+Settle frames, so stale steps are re-tested sparingly, and
 // returning to a step with a fresh record keeps that record.
 static constexpr std::uint64_t Gain=110,Retry=60000,RetryUp=30000; // percent; ms
 void reset(){stat_={};current_=frames_=0;}
 unsigned current()const{return current_;}
 std::uint64_t period(unsigned m)const{return m<stat_.size()?stat_[m].period:0;}
 std::uint64_t shown(unsigned m)const{return m<stat_.size()?stat_[m].shown:0;} // x1000 per real frame
 // presented/presentedOf: frames shown by the last completed batch and that
 // batch's multiplier (0 if unknown). Only a batch at the current step counts.
 unsigned update(std::uint64_t periodNs,std::uint64_t refresh,unsigned requested,std::uint64_t nowMs,
                  unsigned presented=0,unsigned presentedOf=0){
  if(requested<=2||requested>6||!refresh){reset();return requested;}
  if(!current_||current_>requested){reset();current_=requested;}
  auto& s=stat_[current_];
  if(periodNs>=2000000&&periodNs<=500000000&&++frames_>Skip){
   s.period=s.samples?(s.period*3+periodNs)/4:periodNs;
   const std::uint64_t seen=presentedOf==current_&&presented>=1&&presented<=current_?presented*1000u:std::uint64_t(current_)*1000u;
   s.shown=s.samples?(s.shown*3+seen)/4:seen;++s.samples;s.measuredAt=nowMs;}
  if(s.samples<Settle)return current_;
  auto fresh=[&](unsigned m,std::uint64_t retry){return stat_[m].samples>=Settle&&nowMs-stat_[m].measuredAt<retry;};
  const std::uint64_t shown=output(s,current_),refreshRate=std::uint64_t(1000000000000ull/refresh);
  // Best recorded shown rate, capped at the refresh (more cannot be seen).
  std::uint64_t best=0;for(unsigned m=2;m<=requested;++m)if(stat_[m].samples>=Settle)best=std::max(best,std::min(output(stat_[m],m),refreshRate));
  unsigned next=current_;
  for(unsigned m=2;m<=requested;++m)if(stat_[m].samples>=Settle&&output(stat_[m],m)*Gain>=best*100){next=m;break;}
  if(next==current_){
   // At the target: probe the highest unmeasured or stale step below it, so a
   // lower step that is better (not only the neighbour) is found.
   for(unsigned m=current_-1;m>=2;--m)if(!fresh(m,Retry)){next=m;break;}
   // Below the refresh, a stale step above is re-tested in case the scene got lighter.
   if(next==current_&&current_<requested&&shown*Gain<refreshRate*100&&!fresh(current_+1,RetryUp))next=current_+1;
  }
  if(next!=current_){
   const bool keep=fresh(next,next>current_?RetryUp:Retry);current_=next;frames_=0;
   if(!keep){stat_[next].samples=0;stat_[next].period=0;stat_[next].shown=0;}
  }
  return current_;
 }
};
}
