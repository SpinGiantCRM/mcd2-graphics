#include "../experiments/providers/mfg_game_timeline.hpp"
#include <cassert>
#include <cmath>
#include <cstdio>
using namespace mcd2::mfg;
int main(){
 RealCadence c;assert(!c.observe(1000000000));assert(!c.observe(1120000000));assert(c.observe(1240000000));
 // On time: phases follow the last real presentation, spread over the measured
 // 120 ms less 1/16, so the real frame lands at 112.5 ms.
 auto p=c.schedule(1241000000,1235000000,6,16666666,0,false);assert(p&&p.step==18750000&&p.sync==0&&p.start==1253750000);for(unsigned i=1;i<6;++i)assert(p.deadline(i)-p.deadline(i-1)==18750000);assert(p.end-p.start==93750000);
 // Late (images ready after the first phase was due): the batch is not shifted;
 // the remaining phases compress so the real frame keeps its slot at 1332.5 ms.
 auto late=c.schedule(1241000000,1220000000,6,16666666,0,false);assert(late&&late.start==1241000000&&late.step==18300000&&late.start+late.step*5==1332500000);
 // Too late to fit: phases never go below one refresh interval.
 auto floor=c.schedule(1241000000,1120000000,6,16666666,0,false);assert(floor&&floor.step==16666666);
 // Closed loop, gated game (Radeon 860M, 7 December 2026): the game's next frame
 // arrives c after the real presentation and its images are ready f later. The
 // old shift added every late start to the next period, which climbed to the
 // 250 ms limit at every count and reset. The period must settle near
 // c + f + (m-1) refresh intervals with no fallback.
 for(unsigned m=2;m<=6;++m){
  RealCadence loop;const uint64_t c=8000000,f=30000000;uint64_t arrival=1000000000,real=0;unsigned fallbacks=0;uint64_t worst=0;
  for(unsigned i=0;i<3000;++i){
   loop.observe(arrival);const uint64_t now=arrival+f;
   auto s=loop.schedule(now,real,m,16666666,0,false,f);
   const uint64_t presented=s?s.start+s.step*(m-1):now;if(!s&&i>=2)++fallbacks;
   if(i>=2000)worst=std::max(worst,presented-real);
   real=presented;arrival=real+c;
  }
  assert(!fallbacks);assert(worst<=c+f+(m-1)*16666666+2000000);
 }
 // Incoming interval is a real-cadence constraint, not repeated on every phase.
 auto v=c.schedule(1241000000,1235000000,4,16666666,2,false);assert(v&&v.sync==1&&v.step==28125000);
 auto limited=c.schedule(1241000000,1120000000,6,25000000,0,false);assert(limited&&limited.limited&&limited.step==25000000);assert(!c.schedule(1241000000,1120000000,6,0,0,false));assert(!c.schedule(1500000000,1120000000,6,16666666,0,false));
 auto t=c.schedule(1241000000,1120000000,6,16666666,0,true);assert(t&&t.sync==0);assert(!c.schedule(1241000000,1120000000,6,16666666,1,true));
 assert(!c.observe(2000000000));assert(!c.period());assert(!c.observe(2000000000));assert(!c.observe(1990000000));
 RealCadence render;assert(!render.observe(1000000000));assert(!render.observe(1030000000,22000000));assert(render.observe(1060000000,22000000));assert(render.period()==8000000);auto fit=render.schedule(1061000000,1030000000,6,4166666,0,false);assert(fit&&fit.limited&&fit.step==4166666);
 // Own generation blocks between arrival and Present. It is not a game stall and
 // must not reject the batch, but a genuine stall beyond it still must.
 RealCadence busy;assert(!busy.observe(1000000000));assert(!busy.observe(1030000000,20000000));assert(busy.observe(1060000000,20000000));assert(busy.period()==10000000);
 auto generated=busy.schedule(1078000000,1030000000,4,4166666,0,false,18000000);assert(generated&&generated.count==4);
 assert(!busy.schedule(1078000000,1030000000,4,4166666,0,false,0));
 assert(!busy.schedule(1120000000,1030000000,4,4166666,0,false,18000000));
 // An impossible owned duration cannot widen admission.
 assert(!busy.schedule(1078000000,1030000000,4,4166666,0,false,400000000));
 assert(!busy.schedule(1078000000,1030000000,4,4166666,0,false,~0ull));
 assert(!c.observe(2110000000));assert(c.observe(2230000000));assert(!c.observe(2240000000));assert(!c.period());
 // The refresh limiter also holds with V-Sync off and tearing (an unclamped
 // period ran away on a GPU-bound Radeon): a 30 ms game at 6x/60 Hz is paced at
 // refresh*multiplier either way.
 RealCadence fastGame;fastGame.observe(1000000000);fastGame.observe(1030000000);assert(fastGame.observe(1060000000));
 for(bool tearing:{false,true}){auto held=fastGame.schedule(1061000000,1030000000,6,16666666,0,tearing);assert(held&&held.limited&&held.step==16666666);}
 // Adaptive count, simulated. Each real frame takes render + (m-1)*generate on
 // the GPU; with output held to the refresh it also takes at least refresh*m.
 struct Model{uint64_t render,generate,refresh;bool held;};
 auto simulate=[](Model g,unsigned requested,unsigned frames,std::array<unsigned,7>& tail,unsigned tailFrames){
  AdaptiveMultiplier a;unsigned m=requested;uint64_t now=0;tail={};
  for(unsigned i=0;i<frames;++i){uint64_t p=g.render+(m-1)*g.generate;if(g.held)p=std::max(p,g.refresh*m);now+=p;
   m=a.update(p,g.refresh,requested,now/1000000);assert(m>=2&&m<=requested);if(i>=frames-tailFrames)++tail[m];}
  return m;};
 const uint64_t hz60=16666666,hz144=6944444,hz240=4166666;std::array<unsigned,7> tail{};
 // Dropped phases (Radeon 860M, 6 December 2026, same scene): Fixed 6x ran
 // at 92 ms per real frame but presented only about 2.3 frames of 6; 4x took
 // 145 ms and presented about 4; 2x took 50 ms. Counting presented frames
 // must settle on 2x (40 shown fps).
 {
  const std::array<uint64_t,7> period{0,0,50000000,110000000,145000000,120000000,92000000};
  const std::array<unsigned,7> shownMilli{0,0,2000,2700,4000,3000,2300};
  AdaptiveMultiplier counted,assumed;unsigned m=6,n=6,mTail2=0,nTail6=0;uint64_t now=0;
  for(unsigned i=0;i<600;++i){
   now+=period[m];const unsigned presented=(shownMilli[m]+(i%10)*100)/1000;
   m=counted.update(period[m],hz60,6,now/1000000,presented<1?1:presented,m);
   n=assumed.update(period[n],hz60,6,now/1000000);
   if(i>=400){mTail2+=m==2;nTail6+=n>=5;}
  }
  assert(mTail2>=170);(void)nTail6;
 }
 // GPU-bound fallback cycle (Radeon 860M trace, 7 December 2026, heavier
 // scene): from 4x up each generated batch (190 ms, m shown) is followed by
 // three real-frame fallbacks (48 ms, 1 shown each); 2x holds 62 ms with 2
 // shown. Fallback frames must report one shown frame, or 6x looks like
 // 72 fps instead of about 26 and the step never leaves 6x.
 {
  auto frame=[](unsigned m,unsigned i,uint64_t& period,unsigned& shown){
   if(m==2){period=62000000;shown=2;return;}
   if(m==3){period=110000000;shown=3;return;}
   const bool batch=i%4==0;period=batch?190000000:48000000;shown=batch?m:1;};
  AdaptiveMultiplier counted,stale;unsigned m=6,n=6,mTail2=0,nTail6=0,lastBatch=6;uint64_t now=0,nowN=0;
  for(unsigned i=0;i<4000;++i){
   uint64_t p;unsigned shown;frame(m,i,p,shown);now+=p;
   m=counted.update(p,hz60,6,now/1000000,shown,m);
   uint64_t q;unsigned shownN;frame(n,i,q,shownN);nowN+=q;if(shownN>1||n<4)lastBatch=shownN;
   n=stale.update(q,hz60,6,nowN/1000000,lastBatch,n); // pre-fix: fallbacks repeat the last batch
   if(i>=3000){mTail2+=m==2;nTail6+=n==6;}
  }
  std::printf("fallback cycle: counted 2x %u/1000, stale 6x %u/1000\n",mTail2,nTail6);
  assert(mTail2>=900);assert(nTail6>=700);
 }
 // Settling drift (Radeon 860M trace, 6 December 2026): each generated frame
 // costs about a rendered one (33 ms render, 35 ms per generated frame), and
 // after every change the real period starts near 50 ms and drifts toward its
 // steady value over seconds. All steps show about 29 fps, so 2x must win and
 // stay; measuring during the drift made 4x-6x look better and it wandered.
 {
  AdaptiveMultiplier a;unsigned m=6,last=6,k=0,at2=0,high=0,total=0;uint64_t now=0;
  for(unsigned i=0;i<6000;++i){
   if(m!=last){k=0;last=m;}
   const double steady=33e6+(m-1)*35e6,p=steady-(steady-50e6)*std::pow(0.85,double(k++));
   now+=uint64_t(p);m=a.update(uint64_t(p),hz60,6,now/1000000,m,m);
   if(i>=3000){++total;at2+=m==2;high+=m>=4;}
  }
  assert(at2*100>=total*70);assert(high*100<=total*10);
 }
 // GPU-bound iGPU (measured shape: generating costs about a real frame): every
 // step shows about the same output, so it sheds to 2x for the least latency.
 simulate({33000000,34000000,hz60,false},6,400,tail,200);assert(tail[2]>=170);
 // Fast GPU on 60 Hz: 2x already fills the refresh; more only lowers real fps.
 simulate({10000000,500000,hz60,true},6,400,tail,200);assert(tail[2]>=170);
 // Fast GPU on 240 Hz: 6x is needed to fill it and stays the main choice.
 simulate({20000000,1000000,hz240,true},6,6000,tail,3000);assert(tail[6]>=2400);
 // In between (144 Hz, 40 fps, cheap generation): 5x is the smallest step that fills.
 // Lower steps are re-probed (at least SkipMs+SettleMs each) once their record is stale.
 simulate({25000000,2000000,hz144,true},6,6000,tail,3000);assert(tail[5]>=2400&&!tail[6]);
 // Measured Radeon 860M shape (V-Sync off): real periods are not linear in the
 // count; 3x (70 ms) and 2x beat 4x-6x (~210-230 ms). Steps are compared globally.
 {const uint64_t measured[7]={0,0,50000000,70000000,211000000,227000000,215000000};
  AdaptiveMultiplier a;unsigned m=6;uint64_t now=0;std::array<unsigned,7> last{};
  for(unsigned i=0;i<600;++i){now+=measured[m];m=a.update(measured[m],hz60,6,now/1000000);if(i>=300)++last[m];}
  assert(last[2]>=270);}
 // Never above the request, 2x requests and unknown refresh pass through, and a
 // short session (the host test) keeps the request until it has measured.
 simulate({33000000,34000000,hz60,false},3,200,tail,100);assert(tail[2]+tail[3]==100);
 {AdaptiveMultiplier a;assert(a.update(8000000,hz60,2,0)==2&&!a.current());assert(a.update(8000000,0,6,0)==6&&!a.current());
  for(unsigned i=0;i<AdaptiveMultiplier::Skip+AdaptiveMultiplier::Settle-1;++i)assert(a.update(200000000,hz60,6,i*200)==6);
  // Out-of-range samples are ignored; a lower request clamps at once.
  assert(a.update(900000000,hz60,6,3000)==6);assert(a.update(200000000,hz60,4,3200)==4);}
}
