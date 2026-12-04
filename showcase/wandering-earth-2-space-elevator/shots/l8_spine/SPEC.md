# L8 station flyby

Frames 2805–2984, 1280 × 564, 30 fps. The 98.61 mm, 36 mm-sensor camera progresses from the cable forest across two transfer rings, the central drum stack and the slab machinery, then passes under the first illuminated deck of the L9 sweep. See [shot breakdown](NOTES.md) and [feature traces](LINES.md).

Run `bash tools/bl.sh assets/spine/build.py`, then `bash tools/bl.sh shots/l8_spine/build.py`. The build uses the checked-in dense camera keys, directional light, deck reflections and animated focal distance. Run `.venv/Scripts/python -B shots/l8_spine/densify_cam.py` to repeat the camera survey from the extracted film frames.
