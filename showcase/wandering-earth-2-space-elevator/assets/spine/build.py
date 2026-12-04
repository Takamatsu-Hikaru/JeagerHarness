import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
import importlib
from pathlib import Path
import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
PARTS = ("cables","rings","slabs","bulkhead")

def main():
    scene = sr.scene.reset("l8_spine")
    enabled = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else PARTS
    for part in enabled:
        if part not in PARTS:
            raise ValueError(f"Unknown spine subassembly {part}")
        importlib.import_module(part).build()
    import finish
    finish.apply()
    finish.edge_finishes()
    import inspection
    inspection.compose()
    scene.frame_set(2805)
    coll = sr.geo.collection("spine", list(scene.objects))
    sr.asset.save(coll,"spine")

if __name__ == "__main__":
    main()
