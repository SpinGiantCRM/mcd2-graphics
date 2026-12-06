# Fractional frame generation: investigation (6 December 2026)

Question: can the MFG bridge offer non-integer multipliers (for example 2.5x),
or fill the display refresh exactly instead of using whole counts?

## What the generator accepts

Every generated frame, DLSS or FSR (DLSS Enabler headless), is requested through
the DLSSG parameters `MultiFrameCount` and `MultiFrameIndex`
(`mfg_game_bridge.cpp`). The interpolation point is therefore always
`index / (count + 1)`: a uniform grid between two rendered frames. The software
backend reports `MultiFrameCountMax` = 5, so the finest grid is sixths. There is
no parameter for an arbitrary time such as 0.37.

## Options considered

| Approach | Result |
|---|---|
| True fractional (LSFG-style), output at refresh cadence | Needs arbitrary interpolation points and must sometimes **not show a rendered frame** (2.5x shows real frames only every other interval). The game presents its own frame; dropping it means swallowing the game's Present, which the native route cannot do and the virtual route was never qualified for. Not feasible safely. |
| Fractions on the sixths grid (choose a subset of grid points per interval) | Only 6/5, 5/4, 4/3, 3/2, 5/3 and 5/2 are exact, and every one of them also needs rendered frames hidden. Same blocker. |
| Alternate whole counts (2x, 3x, 2x, 3x… = 2.5x average) | Possible today, but the spacing changes every interval (T/2 then T/3), which is visible microstutter. Worse than either neighbouring whole count. |
| Round arbitrary points to the nearest sixth | Up to T/12 timing error per frame; judder. |

## Conclusion

Not implemented. The useful part of "fractional", using fewer generated frames
when the display cannot show more, is delivered by the Adaptive FSR count
(`AdaptiveMultiplier`), which keeps even spacing because each interval still
uses one whole count. Revisit only if a backend accepts an arbitrary
interpolation time **and** the presenter can skip a rendered frame on both
native Windows and Wine/Proton routes; both would need full requalification.
