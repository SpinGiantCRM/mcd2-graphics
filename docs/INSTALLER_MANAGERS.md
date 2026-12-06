# Standalone and Vortex installation

These changes are in the **PR60 development installer**, not the published 0.4.0 installer. The new packages need Windows and Linux installation/game checks before release. Get public downloads from [Nexus Files](https://www.nexusmods.com/minecraftdungeons2/mods/87?tab=files); do not substitute source archives or files awaiting moderation.

## Standalone

Extract the whole installer folder and open the Windows or Linux application. No separate .NET or Python installation is needed.

1. Confirm the game. A single detected Steam installation is selected automatically; otherwise choose its folder or shipping executable. Game Pass on Linux uses the existing Xodus prefix.
2. Choose **Get missing requirements** if needed. Recognised installed files are reused. Approved publisher downloads are verified in a local cache; Nexus/login/licence prompts open in the browser. Return to the installer after downloading. **Import downloads** accepts multiple files and also works offline.
3. Choose **Install**, then start the game from its usual launcher.

**Update / Repair**, **Uninstall** and **Prepare for Vortex** stay on the installation page. Unsupported versions and individual requirement controls are under Advanced; file hashes are in the support report. Installation verifies files and startup settings, not rendering activity or performance.

## Vortex

The development companion works alongside [ewanhowell5195's game extension](https://www.nexusmods.com/site/mods/2402). It does not replace or redistribute that extension.

**One-click setup (development build):**

1. Download `MCD2-Graphics-Vortex-Extension.zip` from the development build. In Vortex open **Extensions**, drop the ZIP onto the page and restart Vortex when asked.
2. Manage Minecraft Dungeons II. Vortex shows **Install MCD2 Graphics**; choose **Install**.

That one click installs the bundled package and every pinned requirement, verifies each file, enables them and deploys:

- Approved publisher files (NVIDIA DLSS and Streamline, AMD FSR, RenoDX, the tested framework) are downloaded by the companion, hash-checked and handed to Vortex.
- Nexus files (Blueprint Loader, DLSS Enabler) use your Vortex login. Premium downloads start by themselves; free accounts click **Slow download** once per file on the page Vortex opens.
- The tested ReShade framework is downloaded directly from this repository at a fixed commit and hash-checked. If a build only has it as a CI artifact, its page opens in your browser instead (GitHub sign-in required) and Vortex picks the download up from your Downloads folder.
- Hardlink Deployment is selected automatically if no method was chosen. If another method is active, the companion explains how to switch.
- If a standalone installation is present, setup stops and asks you to choose **Prepare for Vortex** in the standalone installer first. Then choose **Install** in the MCD2 Graphics notification.

Requirements already present in the game folder (for example shared files kept by Prepare for Vortex) are reused, not downloaded again. Updating works the same way: install the newer extension and choose Install; requirements the new version still accepts are kept, and the old package is disabled. If setup is interrupted, the notification offers **Resume**.

**Manual route:** the separate companion ZIP plus `MCD2-Graphics-Vortex.zip` still work as before: install the companion as an extension, then install the Vortex package as a mod. Installing the package also starts the automatic requirement step.

Vortex owns hardlinks and deployment manifests. The companion checks the game, staged files, requirements, process state and ownership at stock hardlink transaction boundaries. It records and restores only its two project startup keys and the owned RenoDX activation lease. It never runs a second installer behind Vortex or edits staging hardlinks in place.

Disable MCD2 Graphics and **Deploy** to remove it, or use **Purge**. Keep the companion enabled until removal finishes. Shared requirement packages remain under Vortex control: don't disable a requirement another enabled mod needs. Profile changes, interrupted deployments, Windows paths and real Vortex behaviour remain part of qualification.

Official Vortex distribution currently targets Windows. Linux users have the independent installer; Vortex under a compatibility layer and Game Pass through Xodus need their own checks.

## Switch managers without losing settings

| Current installation | Next action |
| --- | --- |
| Old or current standalone → Vortex | Close the game. Use **Prepare for Vortex** in the new installer, or **Uninstall** in the original installer. Keep shared requirements and downloads. Then import/enable the matching Vortex package and Deploy. |
| Vortex → standalone | Close the game. In Vortex, disable MCD2 Graphics and its private DLSSRuntime requirement (nvngx_dlss.dll), then Deploy, or Purge. Keep the companion enabled until this finishes. Open standalone, choose the same game and **Check again**, then Install. |
| Interrupted removal | Retry removal through the recorded manager. The ownership journal is retained until configuration and deployment cleanup complete. |
| Unknown or edited receipt/payload | Keep the files and restore a trusted backup or use the original installer. Neither manager adopts unknown files. Do not delete DLLs or edit receipts to force a takeover. |

Preferences and saves are not installer-owned. Removal restores startup values only while still owned; unrelated configuration and player edits are retained. Standalone removes its private DLSS copy, while shared dependencies remain available. Vortex removes only files owned by its deployed packages. The receiving manager rechecks all requirements before writing.

The synthetic cross-adapter test exercises legacy standalone → Vortex → standalone using the real managed engine and JavaScript adapter. It is filesystem evidence; it does not establish live Vortex UI, Game Pass or graphics compatibility.

## Package identities

`mcd2-install.json` is generated from the selected manifest and platform lock. Standalone embeds the same contract as the distributed sidecar; the Vortex ZIP contains the contract and `payload/` only. Both routes use identical graphics bytes. Frameworks and vendor runtimes stay separate.

An `-install.N` suffix identifies an installer-only revision. The manifest separately records the native/UI candidate version; graphics binaries are not rebuilt or relabelled merely to change installation. Published 0.4.0 archives remain unchanged.

Developer builds of the GUI require the generated embedded contract: use `build_installer.py` with the selected manifest/lock. A bare `dotnet build` is a compile check, not a runnable installer package.

When switching to standalone, the private DLSS requirement must also be released by Vortex because standalone owns that private copy. Other shared requirements may remain enabled and be reused. If a shared requirement needs replacing while Vortex still owns it, the standalone installer asks you to update or release it through Vortex first.
