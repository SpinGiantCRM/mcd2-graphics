# Windows handoff for Steam build 26808837

Candidate `0.5.0-integration.dev.5-install.1`. Ready to **test**; nothing here is qualified on
Windows. Read `WINDOWS_COMPATIBILITY.md` and `STEAM_26808837_LINUX_TRIAL_2026-12-03.md` first.

## Get the files

1. From the latest passing **AMD development installer candidate** run on PR #62, download
   `amd-development-installers` (30 days). It holds the Windows and Linux installers, the Vortex
   package and the companion. Record the run and artifact IDs.
2. The framework is a separate download, kept outside the installers. From
   [run 47061639851](https://github.com/SpinGiantCRM/mcd2-graphics/actions/runs/47061639851), download
   `fg-windows-candidate` (GitHub login, expires **2 January 2027**) and extract
   `experimental-reshade/ReShade64.dll`, SHA-256
   `94f2543fd86d052b802e695bf7e3f336b81efacd84ef2971b2e1bedff45d3541`. Select that DLL in the installer. The copy
   on the Nexus page is a different build and is refused.
3. Blueprint Loader **2.8** (Nexus) and DLSS Enabler **4.9.0** (Nexus) are manual downloads. Other
   requirements download directly; their current bytes were checked against the pins on 3 December.
   RenoDX uses fixed `nightly-20260928`, because the rolling build no longer matches any pin. That
   version has not been run on game 1.2.2.0; an installed 0.2026.1023.0826 is also accepted.

The native payload is run 47061639851, artifact 15697164382, built from a tree identical to
`d7a50a3`. Local Linux trials used other binaries, so this exact payload has run nowhere yet.

## Test on Windows (Radeon)

Results: [Windows qualification, 5 December 2026](WINDOWS_26808837_QUALIFICATION_2026-12-05.md).

- [x] Upgrade over dev.25 and verify. Fresh install, repair, uninstall and dev.4 upgrade not run.
- [x] Startup on 1.2.2.0, Video rows, Mods page and the three advanced tabs.
- [x] Native and FSR SR. **FSR FG 2x FAILS in SDR** (scene never admitted on 1.2.2.0); MFG 3x-6x and frame order blocked.
- [x] FG Off and recovery, focus loss. Resize, HDR switch and travel not run.
- [x] Anti-Lag 2 when the driver reports support.
- [x] Save and quit to desktop with a held process handle: exit 0 twice, about 10 s.

## Vortex on Windows

- [ ] Real staging and hardlinks; standalone to Vortex and back.
- [ ] Disable/enable, purge/redeploy, profile switch, update, repair, interrupted write.
- [ ] Settings survive each step.

## Needs an NVIDIA Windows machine

DLSS SR, Reflex, DLSS 2x, DRS preset C, mixed modes, and optionally MFG Ada Unlock 1.12.1 for DLSS
3x-6x. A Radeon laptop cannot qualify these. Game Pass stays pinned to 1.1.3.0.

Re-run Linux for any change to native code, UI, shaders, engine layout or payload hashes.

## Current candidate: dev.5-native.8 (7 December 2026) — Linux retest only

`0.5.0-integration.dev.5-native.8-install.1`: installers run 47674077144, native run 47673262724
(source 8247735, merge 8852b93). Native code equals native.7 (presenter cadence fix, adaptive count
from presented frames, **FSR Frame Count: Adaptive / Fixed**); native.8 adds menu text the game
font can draw ("Settings > Video", "Video > Frame Generation", ">" in Frame Order labels; the font
has no arrow glyph). Windows / Radeon 860M: Vortex update native.7 → native.8, menu text and
layout, MFG active, exit PASS; native.7 checks (Adaptive/Fixed pacing, live toggle, GPU host
suite) carry over. Installed native.4–native.7 packages update in place. Fractional FG:
investigated, not implemented ([findings](MFG_FRACTIONAL_FG_INVESTIGATION.md)).

**Linux must be re-run** on this exact artifact before upload: GPU host suite with and without
`MCD2_OWNED_FIXED_COUNT=1` at 2x–6x (the fast 2x `next-batch-prepares-during-presentation` check
is timing-flaky on the Radeon laptop for every bridge), in-game MFG pacing in Adaptive and Fixed
(steady period, no climb to 250 ms, generated frames advancing), the toggle in both directions,
the menu text above (and that the Proton font renders ">"), HDR with FG if an HDR display is
available, and exit. NVIDIA and visual review remain unrun.

**Game Pass (not testable here).** PR 55 / PR 60 code is fully in this branch, and a code review
found nothing since PR 60 that drops Game Pass 1.1.3.0: edition paths are remapped by the
installer and Vortex, the `wingdk` engine layout is unchanged, SDR shader admission only gained
hashes, the shared menu has no game-version branching, and the GDK save bridge accepts the new
timing status and Fixed bit. Risks: the bootstrap now initialises only on a DXGI factory call from
the game executable, and MFG keeps its presenter route until restart on native Windows; both
were checked only on Steam. **But game update 1.2.2.0 shipped on 1 December 2026 for all
platforms**, so current Game Pass installs are almost certainly 1.2.2.0, while the package still
pins the Game Pass executable to 1.1.3.0 (`tools/assemble_amd_candidate.py` `GAME_PASS`) and
`wingdk` matches only the 1.1.3.0 image. A Game Pass 1.2.2.0 tester must supply the executable
hash and size and an `engine_layout_probe.py` capture before Game Pass can be supported again.

## Adaptive FSR count (source only, 6 December 2026)

The MFG bridge now shows an FSR-only count as a maximum (`AdaptiveMultiplier`), and diagnostics
gain timing status 6 ("Adaptive"). The refresh cap stays on with V-Sync off, because lifting it ran
away on the Radeon. It was tested on Windows with local builds only (see the qualification record).
It needs a pinned CI candidate, a Windows retest on that exact artifact (menu text, diagnostics,
4x-from-6x settling, keyboard, exit), and **Linux re-run**: GPU host suite (`short-session-keeps-request`,
counters per effective plan) and in-game MFG pacing. DLSS and mixed counts are unchanged.

## After dev.5-native.4 (6 December 2026)

Current candidate: `0.5.0-integration.dev.5-native.4-install.1` (FG Windows candidate run 47528350220,
installers run 47529093579, framework `5a37435b…` unchanged). It changes only the MFG presenter's
route on resize: native Windows keeps the startup route until restart, while Wine/Proton keeps the
live virtual ↔ native switch (`liveRouteSwitch`). **Linux must be re-run** on this exact artifact:

- [ ] GPU host suite, including `windows-off-keeps-virtual-route-until-restart` and the existing
  `off-resize-native-route` / `on-resize-custom-restored` checks.
- [ ] In game: live MFG → 2x/Off still recovers the native route after the engine resize, and
  MFG → Off → MFG resumes.
- [ ] Everything listed under native.3 below.

Windows keyboard input in MFG sessions is explained and is not a mod defect: rendered frames are
limited to refresh ÷ total, the game samples keys on rendered frames, and Esc fires only on a short tap
(FG Off control included; see the qualification record). Scripted key checks should use 100–120 ms taps. The new FG count help
sentence (rendered-frame limit) is source-only until the next installer build; check it in game then. Still open: an FG count change made from the in-world menu needs a second restart; MFG on NVIDIA.

## After dev.5-native.3 (5 December 2026)

Current candidate: `0.5.0-integration.dev.5-native.3-install.1` (FG Windows candidate run 47520372281;
framework `5a37435b…` from `qualification/fg-release/dependencies/framework/`). It changes native
MFG routing, latency waits, AMD retirement and HDR activation, so **Linux must be re-run**,
including the GPU host suite (its "failure" control now expects the non-fatal latency behaviour).
Also open on Windows: keyboard loss at 6x and a GPU crash on rapid live count changes from 6x (crash fixed in native.4).

### Earlier: dev.5-native.1

Candidate `0.5.0-integration.dev.5-native.1-install.1` changes native code (SDR FG admission), so
**Linux must be re-run** on that exact artifact (FG Windows candidate run 47508093088; the
framework is `82c97a35…` from that run):

- [ ] Startup, menus, DLSS SR and FSR SR on 1.2.2.0.
- [ ] FSR FG 2x in **SDR** and HDR; FSR MFG 3x-6x; DLSS FG 2x; mixed splits.
- [ ] Upgrade from dev.5 (framework replacement) and dev.4; Uninstall/Prepare for Vortex with a yielded RenoDX lease.
- [ ] Save and quit exit codes.

Windows still open: MFG on NVIDIA hardware; Vortex on a clean machine (Nexus and browser
routes), profile switch, interrupted deployment, Vortex → standalone; RenoDX token loss
(Defect 3); stuck 2x retirement on a live 2x → 3x switch; menu offering MFG counts a Radeon
cannot start.
