# Tether guide rings

The library collection contains three variants displayed in a row for the eight-view sheet. Use `from assets.ring.parts import load_ring`, then `load_ring(variant, name, radius, loc=(0,0,0), rot=(0,0,0))` for a single centred station. Rotation uses Blender XYZ degrees. Each mesh remains editable and instances of a variant share mesh data.

* `lattice` is the open ring seen at 1878–1920.
* `star` is the triangle-braced station. Its three outer joint centres sit at R 40, Z 0, polar angles 0°, 120° and 240°. The hub is centred on the tether.
* `clamp` is the split ring seen from the lane interior. The open sector faces +Y. Its largest cradle sits at −72° in the XY plane, beside the bifurcated bottom fork at −99°.
