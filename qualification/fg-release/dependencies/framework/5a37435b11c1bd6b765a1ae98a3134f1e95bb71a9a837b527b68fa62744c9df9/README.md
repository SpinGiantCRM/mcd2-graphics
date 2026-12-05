# ReShade PR435 framework for MCD2 Graphics 0.5.0-integration.dev.5-native.2

ReShade by crosire and contributors; PR435 implementation by JoeyDelp. This is a separate,
source-built dependency download (maintainer exception of 6 October 2026), not an official
ReShade release and not part of any MCD2 Graphics installer archive. Licence: `LICENSE.md`.

- File: `ReShade64.dll`, installed as `Dungeons/Binaries/Win64/d3d12.asi`.
- SHA-256: `5a37435b11c1bd6b765a1ae98a3134f1e95bb71a9a837b527b68fa62744c9df9`.
- Built by FG Windows candidate run 47514003053 (artifact 15930367959) from
  https://github.com/JoeyDelp/reshade/tree/4eb9056c76016aad6f98495d3bbda2d721106104 with
  `qualification/fg-release/reshade-reset-epoch.patch` and
  `qualification/fg-release/reshade-descriptor-heap-lifetime.patch`; see `build-receipt.json`.

It is committed here so both installers can download the exact tested bytes directly from
`raw.githubusercontent.com` at a fixed commit, with no GitHub sign-in or artifact expiry. The
installers still verify the SHA-256 before use.
