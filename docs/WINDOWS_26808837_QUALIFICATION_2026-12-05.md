# Windows/Radeon qualification, Steam build 26808837 — 5 December 2026

**dev.5 (as published on PR #62): PASS for startup, menus, FSR/Native SR, Anti-Lag 2, focus and
exit; FAIL for FSR frame generation in SDR.** Fixed and re-tested the same day as
**`0.5.0-integration.dev.5-native.1-install.1`**: FSR FG 2x now works in SDR, and standalone ↔
Vortex transitions work. See [Follow-up](#follow-up-dev5-native1). Bounded, one machine, one
stationary hub scene. Not a release qualification; no benchmark. **Linux requalification is
required** for the native change.

## Exact inputs

- Candidate `0.5.0-integration.dev.5-install.1`. Installers from
  [AMD development installer candidate run 47069980176](https://github.com/SpinGiantCRM/mcd2-graphics/actions/runs/47069980176)
  (artifact 15700813093, head `52d1a6b`). `MCD2-Graphics-Installer.exe` SHA-256
  `ff032da7069d2f2ba3c0b8901d466a646ee3acdb3bdcc45b29dcd85b2beb2aa7`, contract
  `72cace5988381007481c0bfc990c833831dacaa9c87d112ffa6a92b0ba88e8a2`.
- Native payload: run 47061639851, artifact 15697164382, source `4ab8e30` (tree identical to
  `d7a50a3`). This is the first time this exact payload has run in the game.
- Framework: `experimental-reshade/ReShade64.dll` from the same run, SHA-256
  `94f2543fd86d052b802e695bf7e3f336b81efacd84ef2971b2e1bedff45d3541` (matched).
- Blueprint Loader 2.8 archive `5531f449…6fd12`; DLSS Enabler 4.9.0 archive `6ff1ff8f…ade9f7`
  (both Nexus, both matched the lock).
- Steam build 26808837 (game 1.2.2.0), shipping SHA-256 `87ca655a…e0b4e0680` (matches the pin).
- Windows 11 build 26200, Radeon 860M, driver 32.0.32029.2010, 1920x1200 SDR, Windowed Full Screen.

Input was synthesized (Win32 mouse/keys and UI Automation) by the agent; no physical controller
or keyboard claim.

## Results

| Check | Result | Evidence |
| --- | --- | --- |
| Upgrade over dev.25 (standalone) | PASS | Installer detected the Steam game, refused Loader 2.6, accepted the imported framework, Loader 2.8 and DLSS Enabler 4.9.0, then **Update / Repair → "Installed and verified"**. 20/20 owned files match the receipt afterwards. |
| Startup on 1.2.2.0, Loader 2.8, NeoRune menu | PASS | Title screen showed "Blueprint Loader v2.8" and "1 NeoRune mod loaded"; main menu reached twice. |
| Mods page and three advanced tabs | PASS | MCD2 Graphics 0.5.0-integration.dev.5 listed; Upscaling, Frame Generation and Diagnostics tabs render. |
| Video rows | PASS | Anti-Lag 2, Upscaler, FSR preset, Render Scale, Sharpness, Frame Generation, FG Provider present. Upscaler cycles Native ↔ AMD FSR (DLSS skipped on Radeon). |
| FSR SR (custom 70%, 3.1.5) | PASS, bounded | SR evaluations advanced continuously (1470 → 2584 over ~25 s, about the game's frame rate). |
| Anti-Lag 2 | PASS, bounded | Overlay "Anti-Lag 2: On"; diagnostics `AmdFrames` advancing (4233 at sample). |
| Native | PASS, bounded | "Native – Active", zero SR evaluations, clear image. |
| Native → FSR switch | PASS | SR resumed (294 → 1010) after the switch and a focus change. |
| FG Off and recovery | PASS | Turning FG Off restored "Frame Generation: Off" and Anti-Lag 2 "On" (it reads "Off / unsupported" while FG is selected). |
| Focus loss | PASS, bounded | Four out/back pairs (three Native, one FSR); each return inspected; no lines, no crash, process responsive. |
| **FSR FG 2x (SDR)** | **FAIL** | After the required restart, FG stayed "Waiting / suspended" in gameplay. FG runtime `Phase=2` (on, ready, not active). The FG addon log shows 894 outcomes with `prepared 0, images 0, generatedPresents 0`; guides were produced. See defect below. |
| FSR MFG 3x-6x, frame order | NOT RUN | Blocked by the same SDR scene admission. |
| Save and quit to desktop | PASS ×2 | Held process handle: exit code `0x00000000` both times, ~10 s after Confirm. No new crash report. (dev.25 took ~89 s.) |
| Preferences restored | PASS | Decoded Settings, FG, Display and Diagnostics records equal the pre-test values; ProviderRequest differs only in revision/session counters and the dev.5 source tag (`0x374947`). |
| Resize, HDR switch, travel, long session, upgrade over dev.4 | NOT RUN | No HDR display; no dev.4 install present; travel and resize not exercised. |
| NVIDIA features | NOT AVAILABLE | Radeon hardware. |

## Defect 1: FSR FG never admitted the SDR scene on 1.2.2.0 (fixed in native.1)

`qualifiedSdrSceneShader` (`src/providers/fg_output_contract.hpp`) accepted only the two
Steam 25754144 tone-map permutations `088c6818` / `f7e35ae7`. With the shipped read-only capture
switch (`FGGuideCapture.ini` `Enabled=1`, restored byte-for-byte afterwards) the first draw into
the backbuffer each gameplay frame on 1.2.2.0 is a full-screen, unblended, RGB-mask, 3-element
indexed draw with pixel shader **`e4e617d7`** (game sharpening 0) or **`cc83726a`** (sharpening
51%), followed by the same UI shader `90a70e52` as 25754144. Leading bindings match (65536-byte
View b1 CBV, 1920x1200 scene input). Both were added; the runtime View b1 identity check still
gates admission. Shader bytecode signatures were not compared (no private inspection addon was
used). The Linux trial ran HDR only, which uses a different admission path.

The first diagnosis sample was taken while RenoDX was active (see Defect 3). RenoDX redirects the
tone map, so that sample showed no full-screen draw at all; the capture above was repeated with
RenoDX disabled, and FG still generated nothing on dev.5. RenoDX was therefore not the cause.

## Defect 2: a yielded RenoDX lease blocked removal forever (fixed)

ReShade rewrote `[ADDON] DisabledAddons` during play (to `Effect Runtime Sync,Generic Depth`),
dropping the mod's `RenoDX@renodx-ue-extended.addon64` token. The runtime correctly yielded the
lease (phase 4). Both the standalone installer and the Vortex companion then treated phase 4 as a
conflict, so **Prepare for Vortex and Uninstall failed every time** with "RenoDX activation
ownership could not be verified". A yielded lease owns nothing, so removal now retires only the
lease and never edits ReShade.ini. Covered by installer-core (Windows and Linux CI) and companion
tests.

## Defect 3: RenoDX active in SDR after ReShade's rewrite (open)

Because of that rewrite, RenoDX loaded in SDR sessions (backbuffer colour space 3, RenoDX shader
injection in ReShade.log) although HDR was Off. This test machine's ReShade.ini now has the token
back (`Effect Runtime Sync,Generic Depth,RenoDX@renodx-ue-extended.addon64`), matching the mod's
SDR intent. Why the framework's config save drops the token is not established; needs a source
look at the activation write versus ReShade's delayed save.

## Follow-up: dev.5-native.1

Inputs: FG Windows candidate run 47508093088 (artifact 15927986560, framework `82c97a35…`, a
non-reproducible rebuild of the same source); installers from AMD development installer
candidate run 47509401979 / 47509570657 (same product code). UI bytes are unchanged (dev.5).

| Check | Result | Evidence |
| --- | --- | --- |
| Upgrade dev.5 → native.1 (standalone) | PASS | First attempt refused the installed dev.5 framework ("An existing dependency differs"); fixed by admitting the dev.5 framework for upgrade. Then "Installed and verified". |
| **FSR FG 2x, SDR** | **PASS, bounded** | Overlay "Frame Generation: FSR Active". FG log: 1,271 generated presents for 1,272 provider frames, prepared = images = 1,272, 0 errors/faults/warnings. |
| FSR MFG 3x | FAIL on Radeon | Requires restart (RestartRequired=1). After restart the session routes through the NVIDIA swapchain path: `swapchain-rendering-adapter-support=6`, `pre-swapchain-device-binding=-1`, FG runtime Phase 6. Windows MFG needs NVIDIA (as documented); **the menu still offers 3x–6x on Radeon**, which is a UI capability defect. |
| 2x → 3x live switch | Stuck retirement, exit OK | The 2x presenter waited on one scene lease (`recordedSceneLeases:1, sceneGPUComplete:0`) and logged it on every present (~23,500 lines). Save and quit still exited 0. |
| Prepare for Vortex (with yielded lease) | PASS | "Ready for Vortex": owned files and private DLSS removed, shared requirements kept, lease retired, ReShade.ini untouched. |
| Vortex one-click install | PASS | Extension loaded, single Install dialog, bundled package imported and installed, private DLSS runtime downloaded from NVIDIA's pinned URL and verified, 20 files hardlinked, receipt `owner vortex, phase active`, startup keys applied. Second run (after fixes) reused the existing download and showed no deploy error. |
| Vortex removal | PASS | Removing the package restored startup keys and the previous `dxgi.dll` and kept the journal until the private DLSS requirement was removed; then ownership was fully released. |
| Game from Vortex deployment | PASS, bounded | FSR SR 1344x840 → 1920x1200, Anti-Lag 2 frames advancing, Save and quit exit 0. |
| Exits this session | PASS | Seven held-handle exits, all `0x00000000`, 8–16 s after Confirm (one recorder was interrupted). No new crash report. |

Not live-tested in Vortex: a clean machine without shared requirements (the Nexus `nxm` and
browser/Downloads routes are covered by fixtures; the `nxm` file ids were verified by real
downloads), profile switching, interrupted deployment and Vortex → standalone.

## Follow-up: dev.5-native.2 and native.3 (MFG, retirement, RenoDX, Vortex updates)

Inputs: FG Windows candidate runs 47514003053 (native.2) and 47520372281 (native.3), installers
from AMD development installer candidate run 47521125431. Framework `5a37435b…`, now committed
and downloaded directly from a fixed raw URL.

| Check | Result | Evidence |
| --- | --- | --- |
| MFG presenter on native Windows | FIXED | Owner-4 sessions now reach the MFG presenter (`AMD-owned-swapchain` 0, route 4). Before, Windows used the NVIDIA wrapper. |
| FSR MFG 3x crash (native.2) | FIXED in native.3 | native.2 crashed: Unreal fatal on `DXGI_ERROR_WAS_STILL_DRAWING` from a blocking Present after a late frame-latency slot. native.3 never fails a blocking Present for that. |
| **FSR MFG 3x (native.3)** | **PASS functional, slow** | MFG active, owner 4, 2 generated per real frame (56 real / 112 generated in one sample). About 5–6 real fps on the 860M (about 28 fps without FG). |
| FSR MFG 6x, live from 3x | PASS functional, phases dropped | Active at 6x; about 2.5–2.9 generated presented per real frame (the presenter skips phases it cannot fit). No crash; exit 0. |
| Keyboard input at 6x in world | **OPEN** (see native.4) | After the live switch, keyboard input stopped reaching the game (mouse still worked) until restart. Not attributed. |
| Live 6x → 2x at the main menu | FIXED in native.4 | Stepping down from 6x crashed at 3x → 2x with "GPU Crash dump Triggered" (`0x887a002b` right after the engine's `ResizeBuffers`). Not sent. Cause and fix below. |
| Live 2x → 3x retirement | FIXED | Retired immediately (`retired:1`) with one lease awaiting a reset the game never issues; 2 log lines instead of about 23,500. |
| RenoDX lease (normal path) | PASS | Fresh SDR start took a lease and wrote the token; ReShade kept it at exit; RenoDX not loaded next session. Reacquire on HDR toggle is covered by tests only (no HDR display). |
| Vortex update native.1 → native.2 → native.3 | PASS after fixes | native.2 exposed: a sign-in-only framework link (404), requirement rejection during updates, and two replace prompts. All fixed; native.3 updated with one click in about 14 s with no prompts. |
| Exits | PASS | Six more held-handle exits, all code 0 (8–16 s). Two crashes as listed above; both crash reports closed without sending. |

## Follow-up: dev.5-native.4 (live MFG → 2x/Off crash)

Inputs: FG Windows candidate run 47528350220 (artifact 15936576532, archive `d16094e3…`, source
`10a3598`), installers from AMD development installer candidate run 47529093579, framework
`5a37435b…` unchanged.

Cause: choosing 2x or Off during an MFG session sets MFG strategy 0, and the engine's next
`ResizeBuffers` (1920x1200 → 1904x1184 → 1920x1200) moved the MFG presenter from its virtual
buffers to the native swapchain route. On the Radeon 860M the device was removed at that point.
native.4 keeps the startup route until restart on native Windows. Real frames keep using the copy
path and the menu still says restart required. Wine/Proton keeps the live switch.

| Check | Result | Evidence |
| --- | --- | --- |
| Vortex update native.3 → native.4 | PASS | One click, no prompts; deployed MFG bridge matches the native.4 manifest hash. |
| Live 6x → 5x → 4x → 3x → 2x (main menu, 15 s steps) | **PASS** | Same engine resize as the crash; game alive, no crash reporter. Also 2x → 3x → 2x live, and 3x → FG Off in world. |
| FSR FG 2x (owner 2), world | PASS | 1,441 generated for 1,453 SR evaluations. |
| FSR MFG 6x, world | PASS functional, cadence-limited | "MFG phases" active or waiting; generated per real frame varied from about 1.1 to 4.4 between sessions on the 860M. |
| Keyboard, 12-key sequence in world (M ×6, I, Esc ×3, I, Esc) | **RESOLVED, not a mod defect** (6 Dec) | First run: 2x 12/12; MFG 3x (live) about 8/12; MFG 6x stopped responding after about 5 keys. Cause: the game samples keys on rendered frames, and MFG output is paced to the 60 Hz refresh, so rendered frames are limited to refresh ÷ total (6x = 10 rendered fps). A 60 ms harness tap can fall inside one rendered frame. Esc/Back fires only on a short tap (about 0.2 s), so the longer Esc holds used while diagnosing never trigger it, which looked like a stuck key. Retest at 6x: M 60 ms 6/20 and 5/20 dropped, 120 ms 0/20, 250 ms 0/20; Esc 100 ms 0/6, 150 ms 2/6, 300 ms 4/4. Control with FG Off: M 60 ms 3/20, Esc 300 ms 4/4, Esc 100 ms 0/4. Focus, activation and capture stayed on the game window; Windows reported Esc released. The FG count help now states the rendered-frame limit. Scripted keyboard checks should use 100–120 ms taps. |
| FG count changed from the in-world menu | Observation | The next start still used the previous owner (2x presenter, nothing generated at 6x). A second restart picked up MFG. Changes made at the main menu applied after one restart. |
| Exits | PASS | Held-handle exit `0x00000000`; no crash reports this round. |

## Follow-up: MFG refresh cap and adaptive FSR count (6 December 2026, local test builds)

Source-only so far: these were local builds of the MFG bridge (CI recipe via
`build_mfg_game_bridge.py`, llvm-mingw 20260922 clang-cl/lld-link, pinned NGX headers) swapped
into the native.4 install, then restored. They are not a CI artifact or a qualified package.
The in-game runs used a trace build (`MCD2_MFG_TRACE`, `bc757527…`). The matching clean build is
`1a9e4c51…`. Radeon 860M, 1920x1200 at 60 Hz, V-Sync off (the game presents sync 0 with
tearing), FSR 70%, 6x requested (FSR 5).

| Check | Result | Evidence |
| --- | --- | --- |
| Is 10 real fps at 6x a cap or the GPU cost? | Both; the cap binds | native.4 (capped): steady 9.3–10.2 real fps, ~5 generated per real frame (overlay SR/generated counters over 20 s). FG Off: ~30 real fps. |
| Lift the refresh cap with V-Sync off (experiment) | **FAIL, not shipped** | Real period ran away in a sawtooth, ~100 → 250 ms (4–7 real fps), at every count. The bridge's own calls took ~1 ms prepare and 0.1 ms Present. Anti-Lag 2 off did not change it. A forced software-history reset seemed to help once (12–15 fps) but did not reproduce. Wrapping `DLSSG.FrameIndex` did not help. |
| Adaptive FSR count under the cap | PASS (local build) | Settled on 4x with 6x requested: 13.8 real fps, ~55 shown fps. Measured shapes: 2x 58 ms, 3x 64 ms, 4x 72 ms, 5x 88 ms, 6x 106 ms per real frame. Stable for over 2 minutes with periodic re-probes, no faults. |
| Keyboard at adaptive 4x | Improved for short taps | M 60 ms: 1/20 dropped (6/20 and 5/20 at 6x). M 120 ms: 3/20. Esc 100 ms: 1/6. |
| GPU host suite, software 2x–6x, fast and slow cadence | PASS (10/10) | Clean local build; ABI and allocation tests PASS. |
| Exit | PASS | Held-handle exit `0x00000000`; no crash reporter. |

Not run: a CI build of this source, the menu/diagnostics text in game (the UI pak and overlay
add-on were not rebuilt locally), Linux/Proton, NVIDIA (adaptive is FSR-only), and a visual review
of count changes during play.

## Follow-up: dev.5-native.8 (menu text, performance review), 7 December 2026

Package: `0.5.0-integration.dev.5-native.8-install.1` from AMD development installer candidate
run 47674077144; native artifact FG Windows candidate run 47673262724 (archive `355ffed2…`,
source 8247735, merge 8852b93 with an identical tree). Native code is unchanged from native.7;
the UI payload was rebuilt on Windows (NeoRune 1.0.0, .NET SDK 10.0.402, tool hashes unchanged;
pak `67bf0669…`, ucas `26e28832…`, utoc `8005bf88…`).

| Check | Result | Evidence |
| --- | --- | --- |
| Vortex update native.7 → native.8 | PASS | One click; all 19 manifest files match on disk. |
| Menu text | PASS | The game font has no U+2192 glyph: the Mods description showed "Settings: Settings  Video" and the FSR count help "use Video  Frame Generation". native.8 shows "Settings > Video" and "Video > Frame Generation"; custom Frame Order labels use ">" too. |
| Menu layout review | PASS | Upscaling (DLSS Model Preset, FSR Upscaling Version), Frame Generation (DLSS/FSR counts, FSR Frame Count, Frame Order, DLSS FG Preset, FSR FG Version, allocation summary) and Diagnostics tabs fit without clipping; help panels scroll. Video: HDR rows follow Brightness and are disabled while HDR Output is Off; Anti-Lag 2 is hidden only while a pending FG change has not been confirmed compatible, and returns once FG runs. |
| MFG on the installed package | PASS | FG runtime Active=1, presenter route 4. |
| Exit | PASS | `0x00000000`, no crash reporter. |

**Performance review (local trace builds, Radeon 860M, 60 Hz).** In a lighter session the
Adaptive count holds the refresh cap: 4x, 5x and 6x all show ~55 fps, so Adaptive picks 4x
(13.8 real fps). Anti-Lag 2 Off changed nothing (12.0 real, 36 generated/s either way). The
GPU 3D engine is ~53% busy at 4x (+9% compute): the game is held ~28 ms per frame by the
one-batch backpressure, and some sessions instead hold it outside the bridge for the whole batch
(not the bridge lock, which measured 0 ms; cause not identified). Three pacing tweaks were tried
(issue-time spacing, a 15/16-refresh late-batch allowance, absorbing per-phase overhead): only
the variant that broke the host suite's minimum-interval check measured a gain (+2% at 4x, +6% at
5x), session-to-session variation was larger than the rest, so none shipped. A two-batch queue
would remove the idle GPU time at the cost of about one real frame of input delay; that is a
product decision, not made here.

**HDR.** Not testable on this SDR laptop. The MFG presenter accepts sRGB and PQ/BT.2020 output
(`mfg_game_bridge.cpp` colour checks); "SDR FG admission" (native.1) added SDR scenes, it does not
turn HDR off. No HDR code changed in native.5–native.8.

Not run: Linux/Proton, NVIDIA, HDR display, Game Pass, visual review.
Final machine state: Vortex owns native.8; FG Off, FSR generated frames 1, FSR Frame Count
Adaptive, diagnostics off, Anti-Lag 2 On.

## Follow-up: dev.5-native.7 (presenter cadence), 7 December 2026

Package: `0.5.0-integration.dev.5-native.7-install.1` from AMD development installer candidate
run 47663883945; native artifact FG Windows candidate run 47662419533 (archive `43fc5036…`,
source 51351a9, merge d2d9d4d with an identical tree; bridge `3f86b3e3…`). Same machine and
settings, 6x requested (FSR 5), in a heavier courtyard scene than the native.5 checks.

| Check | Result | Evidence |
| --- | --- | --- |
| Vortex update native.6 → native.7 | PASS | One click; all 19 manifest files match on disk. |
| Adaptive, 6x requested | PASS | Overlay: FSR Active, MFG phases Active; ~11.7 real fps, ~33.6 generated/s (~45 shown fps); timing status 6 (reduced). |
| Live toggle to Fixed and back | PASS | Fixed 6x: ~7.0 real fps, ~35.5 generated/s (~5 per real, ~42 shown fps), timing status 1; back to Adaptive without restart. |
| Exit | PASS | Held-handle exit `0x00000000`, no crash reporter. |
| GPU host suite (local build of 51351a9) | PASS | 2x–6x, fast and slow cadence, with and without `MCD2_OWNED_FIXED_COUNT=1` (20/20); ABI, allocation and timeline (`-Werror`) tests pass. |

**Presenter cadence (fixed in native.7).** Timed local trace builds (`MCD2_MFG_TRACE`, not
shipped) showed the game waiting for each batch outside the bridge's `Present` wait in this
scene. A late batch shifted all phases, so each measured period grew by the delay until the
250 ms limit reset it, at every count (~4.5 real fps); a paced period above twice the unpaced
one was also treated as a stall, so Fixed 6x cycled one batch and three real-frame fallbacks
(~26 shown fps), and fallbacks repeated the last batch's shown count, so Adaptive stayed at 6x.
native.7 keeps the real frame's slot (measured period less 1/16), compresses late phases
(never below one refresh interval), re-seeds the cadence on a longer period below the stall
limit, and counts a fallback as one shown frame. Same scene with local builds: Adaptive went
from the sawtooth to a steady 4x (~12 real, ~48 shown fps); Fixed 6x to 7.5 real and ~45 shown
fps with no fallbacks. In the lighter scene the native.6 source already held 4x (13.7 real fps)
and Fixed 3x/6x steadily; native.7 was not re-measured there.

**native.6** (run 47645510407, adaptive measurement from presented frames) was pinned and
installed through Vortex but superseded: in this scene its CI bridge stopped FG with a runtime
error (FG runtime phase 6) in two launches, while a local build of the same source generated
in the same scene (poorly, with the sawtooth). The difference was not isolated; native.7's CI
bridge and installed package generate normally. During that test a bridge swap wrote through
Vortex's hardlink into the staged native.5 copy and blocked the deploy; the staged file was
restored from the native.5 package before the update.

Not run: Linux/Proton, NVIDIA, visual review, native.7 in the lighter scene. Final machine
state: Vortex owns native.7 (all 19 files verified); preferences restored to FG Off, FSR
generated frames 1, FSR Frame Count Adaptive, diagnostics off, Anti-Lag 2 On.

## Follow-up: dev.5-native.5 (Adaptive/Fixed toggle), 6 December 2026

Package: `0.5.0-integration.dev.5-native.5-install.1` from AMD development installer candidate
run 47639026973; native artifact FG Windows candidate run 47638452587 (archive `cbda06cf…`,
source fb30883); UI payload rebuilt on Windows with NeoRune 1.0.0 (NuGet; all 11 tool hashes
equal the previous receipt) and portable .NET SDK 10.0.402 (SHA-512 checked). Same machine and
settings as above, 6x requested (FSR 5).

| Check | Result | Evidence |
| --- | --- | --- |
| Vortex update native.4 → native.5 | PASS | One click, no prompts; all 19 manifest files match on disk (bridge `0c955830…`, pak `23bbad7c…`). |
| FSR Frame Count row and help | PASS | Frame Generation tab: DLSS/FSR counts, **FSR Frame Count: Adaptive**, Frame Order. Help text complete; "Recommended: ADAPTIVE". |
| Live toggle Adaptive ↔ Fixed in world | PASS | Applied without restart or FG retirement; both directions. |
| Adaptive vs Fixed, same scene | **Adaptive worse here** | Adaptive: ~6.9 real fps, ~3.3 generated per real (~30 shown). Fixed 6x: ~10.9 real fps, ~1.3 generated per real (~25 shown, most phases dropped). |
| Exits | PASS | Four held-handle exits `0x00000000` (native.5 session timed out its 10-minute watcher before exit, then closed in 12 s without a crash reporter). |

Cause, from local trace builds of the next source (`MCD2_MFG_TRACE`, not shipped):

- **Presenter pacing sawtooth (fixed in native.7; see the 7 December follow-up).** At every count, including 2x
  and 3x, the real period starts near 60–70 ms after a reset and climbs over about 5 s to the
  250 ms admission limit, then the cadence resets (about 11 real fps unpaced) and it climbs
  again. Anti-Lag 2 Off: no change. Subtracting the full presenter wait from the measured
  period (instead of `blockedNs/4`): no change, not kept. In Fixed mode the cadence mostly
  stays reset, so pacing is off and most generated phases are dropped. Last session's scene
  measured steady periods (58–106 ms) with the same limiter; native.4 was not re-measured in
  today's scene.
- **Generation cost.** On this iGPU a generated frame costs about a rendered one (~35 ms), so
  every count shows about 30 fps; 2x is the right adaptive choice here.
- **Adaptive measurement (fixed in source, not yet a CI artifact):** native.5 assumed every
  generated phase was shown and measured after 3 frames, during the drift, so higher counts
  looked better and it wandered between 2x and 6x. The next source counts presented frames
  (`lastShown`), skips 12 frames after a change, keeps a fresh record when returning to a
  step, and re-probes lower steps after 60 s and higher ones after 30 s. Timeline tests cover
  the drift (settles on 2x), dropped phases (settles on 2x) and 240 Hz (97% at 6x). The trace
  confirmed the presented count; in game it still moves between steps because of the sawtooth.

Not run: a CI build of the adaptive measurement change, Linux/Proton, NVIDIA, visual review.
Final machine state: Vortex owns native.5 (bridge hash re-verified after the trace swaps);
preferences restored to FG Off, FSR generated frames 1, FSR Frame Count Adaptive, diagnostics
off, Anti-Lag 2 On.

## Other observations

- The overlay label alternates "FSR – Active" / "Waiting / suspended" while SR evaluations keep
  rising; cosmetic, counters are authoritative.
- With Vortex auto-install on, downloading DLSS Enabler through Vortex installs it as an ordinary
  mod into `~mods/version/version.dll`. Harmless but wrong; the Vortex work should claim it.

Final machine state (5 December): Vortex owned the native.4 install with preferences restored (FSR custom 70%, FG Off, FSR generated frames 1, diagnostics off). See the native.5 follow-up for 6 December.

Machine-readable record: [windows-2026-12-05.json](../qualification/providers/steam-26808837/windows-2026-12-05.json).
