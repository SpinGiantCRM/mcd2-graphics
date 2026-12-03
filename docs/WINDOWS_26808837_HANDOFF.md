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

- [ ] Fresh install, verify, repair, uninstall; upgrade over dev.25 and dev.4 if one is present.
- [ ] Startup on 1.2.2.0, Video rows, Mods page and the three advanced tabs.
- [ ] Native and FSR SR; FSR FG 2x; FSR MFG 3x-6x; frame order.
- [ ] FG Off and recovery, focus loss, resize, HDR switch where available, travel.
- [ ] Anti-Lag 2 when the driver reports support.
- [ ] Normal exit with a held process handle and recorded exit code.

## Vortex on Windows

- [ ] Real staging and hardlinks; standalone to Vortex and back.
- [ ] Disable/enable, purge/redeploy, profile switch, update, repair, interrupted write.
- [ ] Settings survive each step.

## Needs an NVIDIA Windows machine

DLSS SR, Reflex, DLSS 2x, DRS preset C, mixed modes, and optionally MFG Ada Unlock 1.12.1 for DLSS
3x-6x. A Radeon laptop cannot qualify these. Game Pass stays pinned to 1.1.3.0.

Re-run Linux for any change to native code, UI, shaders, engine layout or payload hashes.
