# Custom frame-generation modules (experimental)

Not yet run with a real module. Nothing is bundled, downloaded or endorsed, and
OptiScaler itself is not required. Use modules only from authors you trust: they run
inside the game. Online use is at your own risk.

1. Put the module at `MCD2Graphics/custom/<name>/dlssg/nvngx_dlssg.dll` beside the game executable.
2. Create `MCD2Graphics/custom/provider.cfg`, using the module's lowercase SHA-256:

```text
schema=1
name=<name>
sha256=<64 hex characters>
```

The module must export the `NVSDK_NGX_D3D12_*` functions `Init_Ext`,
`PopulateParameters_Impl`, `GetScratchBufferSize`, `CreateFeature`, `EvaluateFeature`,
`ReleaseFeature` and `Shutdown1`. It takes the software (FSR) count's place, so it uses
the FSR row for 3x to 6x. A malformed file, changed hash or missing export disables MFG;
it never falls back silently. Delete `provider.cfg` to return to the default.
