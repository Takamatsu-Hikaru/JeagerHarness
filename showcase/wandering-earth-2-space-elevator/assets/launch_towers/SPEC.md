# launch_towers

An identity-transform, camera-specific asset for the x06 tower solve (model 0), with actual depth between the recessed equipment, cross decks, guide flanges, jacks, launch jaws, bridge and guy wires. Frames 660–746 of the reference clip constrain its visible sides and colour roles. There are no moving tower parts in this shot.

Run the project Python on `assets/launch_towers/trace.py` to regenerate the triangulated traces, then `bash tools/bl.sh assets/launch_towers/build.py` and the standard asset preview. The shot builder can load the collection without applying any alignment. See PARTS.md and the shot's tower_lines.md for the feature correspondences.
