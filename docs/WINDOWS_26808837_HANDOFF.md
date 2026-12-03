# Windows handoff for Steam build 26808837

Not ready to qualify until the build below exists. Read `WINDOWS_COMPATIBILITY.md` and
`STEAM_26808837_LINUX_TRIAL_2026-12-03.md` first.

1. Commit and push `compat/steam-26808837`. Let CI produce one native artifact; local binaries are not inputs.
2. Rebuild the checked-in UI archive and receipt from that source. Assemble with the new game pin
   and Blueprint Loader 2.8 (SHA-256 in the private staged lock), then package Linux, Windows and Vortex together.
3. Windows/Radeon: install, verify, repair, uninstall; startup; Native/FSR SR; FSR FG 2x; Anti-Lag 2; normal
   exit with a held process handle. The laptop cannot qualify NVIDIA paths.
4. Vortex on Windows: real staging and hardlinks, standalone to Vortex and back, disable/enable, purge/redeploy,
   profile switch, update, repair, interrupted write, and confirmation that settings survive.
5. Re-run Linux for any change to native code, UI, shaders, engine layout or payload hashes.
