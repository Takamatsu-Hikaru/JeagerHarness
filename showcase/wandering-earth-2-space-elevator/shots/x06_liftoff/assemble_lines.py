"""Combine the three construction tracings into the project line-sheet format."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
doc = {"shot":"x06_liftoff","frames":{},"parts":{},"ratios":[]}
for stem in ("tower","car","bank","guide"):
    source = json.loads((HERE/f"{stem}_lines.json").read_text(encoding="utf-8-sig"))
    for frame,record in source["frames"].items():
        dest=doc["frames"].setdefault(frame,{"anchors":{},"lines":{}})
        for kind in ("anchors","lines"):
            dest[kind].update(record.get(kind,{}))
    doc["parts"].update(source.get("parts",{}))
    doc["ratios"].extend(source.get("ratios",[]))
(HERE/"LINES.json").write_text(json.dumps(doc,indent=1)+"\n",encoding="utf-8")
sections=["# Liftoff feature lines","The camera and the car have separate 87-frame solves. Tower dimensions are in model-0 units. Car measurements are taken in the moving model-1 basis."]
sections.append("## Moving guide links\nFour traced folds run from the pod clevises to the rail shoes. Each endpoint is triangulated through the moving camera solve. Barrels, piston rods, collars and crosspins follow those axes. The guide ropes descend through the moving sleeves along the pad vertical.")
for stem in ("tower","car"):
    section=HERE/f"{stem}_lines.md"
    if section.is_file():
        sections.append(section.read_text(encoding="utf-8-sig").strip())
sections.extend(["## Launch bank","The left bank silhouette controls the crown of four overlapping cool billows. A separate warm cluster rises from the starboard side. The foreground fold sets six spreading low lobes. The builder interpolates each traced curve at the lobe centre, unprojects the point to its depth layer, and keys the group's motion. Diffuse smoke edges move and change topology. Their silhouette is judged against the render. The rigid anchor residuals describe only the hardware.","Near to far: low drifting blanket, right bank and deck jaw, left bank, car and streamers, port jaw, rear pockets, distant shaded cumulus. The tilted camera opens clear sky behind the machinery."])
(HERE/"LINES.md").write_text("\n\n".join(sections)+"\n",encoding="utf-8")

