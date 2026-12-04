# x04 gripper

The asset origin is the wrist pin at its seated stop. The asset uses metres, with +X towards the hydraulic eye, +Z up and the near pin caps facing −Y. The library opens in its seated pose. Its 2.77 × 0.51 × 2.32 m bounds include the off-screen ends of the boom and cylinder.

Build with `bash tools/bl.sh assets/x04_gripper/build.py`. The head builder reads the shot's five-frame tracing and constant-length solution. Rebuild the shot with `bash tools/bl.sh shots/x04_clamp/build.py` to attach the stationary receiver to the car and apply the carriage, rotary joint, hose and collar motion.

