# x05_ignition — shot spec (frames 587-659)

From below a booster pod looking up while its two nozzles ignite and fire. Everything is bathed
in orange firelight and dense smoke; the camera shakes and the flames grow through the shot.
Reference: `ref/0587.jpg` .. `ref/0659.jpg` (extracted from `ref/source.mp4`).

## Screen layout (reference fractions)

| element | where |
|---|---|
| pod underside / square white housing | x 0.30-0.73, y 0.00-0.45; cropped at top |
| upper/right nozzle bell | centre ~(0.565, 0.145), diameter ~0.145 W |
| lower/left nozzle bell | centre ~(0.415, 0.305), diameter ~0.105 W |
| two flame columns | from the bells down-left, exiting at y=1 near x 0.33 and 0.47 |
| left white hull / vertical wall edge | equipment mass upper-left (x<0.30, y<0.30); bright wall edge at x 0.22-0.30 running to y 0.9 |
| right clamp arm / pipes | bent rod + pivot disc + flat blade, x 0.84-1.0, y 0.0-0.40 |
| teal sky patch | x 0.72-0.98, y 0.00-0.22, early frames only (warms away by ~630) |
| haze | dense orange-brown smoke everywhere; darkest bottom-left, brightest around the fire |

## Build (all local to this shot, no shared car asset)

- Booster pod built in pod-local coordinates around a 4.2 x 4.2 x 2.8 m square housing, placed at
  `POD_POS`, rotated `POD_ROT`; the underside carries a rounded-square dark plate, a pale rounded
  lip, lugs, hatches, two diagonal braces, and two flared nozzles (radii 0.62 / 0.52 m) with
  emissive throats.
- Flames: tapered, wavy emissive cones per nozzle (core + noise-gated translucent envelope) plus
  ragged tongues; material is noise-streaked, fresnel-tinted, and scales/grows over the shot.
  Orange point lights at the plume origins are keyframed up and noise-modulated.
- Left: hull wall, vertical polished edge, dark slots, equipment boxes, diagonal beam + dark bracket.
- Right: bent clamp rod, pivot disc, blade, vertical pipe, near lower-right pipe with clamps.
- Haze: a distant gradient/noise backdrop card, a soft teal sky patch that fades by 630, one large
  volume + three billow volumes, plus a warm area back-light / fill.
- Camera: 32 mm, at the origin looking up ~65 deg (roll -8 deg), static with growing shake
  (small, measured from the reference: ~1-2 px/frame drift).
- Compositor: neutral grade pushed warm (lift/gamma/gain), saturation 1.15, glow 0.95,
  vignette 0.28, grain 0.02, exposure -1.3.

## Render

`bash tools/bl.sh shots/x05_ignition/build.py` then
`bash tools/render.sh x05_ignition --frames ... --quality preview|final`.
Final: 1280x564, 64 samples, motion blur, 7.6-16.0 s/frame (mean 11.6 s) on this laptop.
