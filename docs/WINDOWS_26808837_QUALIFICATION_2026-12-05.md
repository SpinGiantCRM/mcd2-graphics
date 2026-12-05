# Windows/Radeon qualification, Steam build 26808837 — 5 December 2026

**PASS for startup, menus, FSR/Native SR, Anti-Lag 2, focus and exit. FAIL for FSR frame
generation in SDR (and therefore FSR MFG 3x-6x) on this game build.** Bounded, one machine,
one stationary hub scene. Not a release qualification; no benchmark.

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

## Defect: FSR FG never admits the SDR scene on 1.2.2.0

`qualifiedSdrSceneShader` (`src/providers/fg_output_contract.hpp`) accepts only the two
Steam 25754144 tone-map permutations `088c6818` / `f7e35ae7`. With the shipped read-only capture
switch (`FGGuideCapture.ini` `Enabled=1`, restored byte-for-byte afterwards) a gameplay frame on
1.2.2.0 showed only UI quads and text (6-, 54-, 114-element indexed, blended) drawing into the
backbuffer — no full-screen 3-element tone-map draw at all. The scene appears to be composited
differently on this build, so no SDR frame is ever admitted. The Linux trial ran HDR only, which
uses a different admission path, so this was not visible there.

A fix needs the new SDR composition identified (shader identity, bindings and outputs) under the
same no-replacement rules, then Linux and Windows re-runs. Until then FSR FG/MFG on SDR displays
should be described as unavailable on 1.2.2.0.

## Other observations

- The overlay label alternates "FSR – Active" / "Waiting / suspended" while SR evaluations keep
  rising; cosmetic, counters are authoritative.
- With Vortex auto-install on, downloading DLSS Enabler through Vortex installs it as an ordinary
  mod into `~mods/version/version.dll`. Harmless but wrong; the Vortex work should claim it.

Machine-readable record: [windows-2026-12-05.json](../qualification/providers/steam-26808837/windows-2026-12-05.json).
