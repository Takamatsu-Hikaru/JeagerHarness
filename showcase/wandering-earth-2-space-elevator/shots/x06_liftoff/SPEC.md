# x06_liftoff

Frames 660–746 inclusive at 30 fps. Blender 4.5 EEVEE Next, 1280 × 564, AgX day look. The camera holds on the launch trench through 720, then tilts after the ascending car. The rigid towers, moving car, guides and exhaust must remain legible as the smoke drops below the frame.

Use the 24.56 mm tower camera in scaffold 0 with the tower library at the identity transform. Place the shared SEV-02 with the independent camera in scaffold 1. The model scale is arbitrary. Trace data and sampled comparisons are in LINES.md and cmp/.

After rebuilding either library if needed, run `bash tools/bl.sh shots/x06_liftoff/build.py`. Use `tools/render.sh` for selected final frames. With the project Python, `shots/x06_liftoff/check_motion.py --render` rebuilds the full-speed preview in batches of twelve and checks the cuts.
