"""Validate all rendered frames, mux the score and decode the published movie."""
import json
from pathlib import Path
import subprocess
import numpy as np
from PIL import Image

root=Path(__file__).resolve().parents[2]
work=root/"notes/five"
media=work/"media"
delivery=work/"delivery"
live=root.parent/"toq-oh/export/scene_five_ToQOh"
animation=json.loads((live/"animation.json").read_text(encoding="utf8"))
count=animation["frame_count"]
fps=animation["fps"]
for i in range(count):
    with Image.open(media/"masters"/f"{i:04}.jpg") as im:
        if im.size!=(1280,720):
            raise ValueError(f"Invalid dimensions at {i}")
        rgb=np.asarray(im.resize((160,90)))
        strong=np.max(rgb,axis=2)>85
        chroma=rgb.max(axis=2)-rgb.min(axis=2)
        if strong.mean()<.012 or (chroma>36).mean()<.004:
            raise ValueError(f"Unlit or empty camera at frame {i}")
movie=delivery/"五车合体-ToQOh.mp4"
temp=work/"film/五车合体-编码.mp4"
subprocess.run(["ffmpeg","-v","error","-y","-framerate",str(fps),"-start_number","0",
    "-i",str(media/"masters/%04d.jpg"),"-i",str(media/"assembly-score.wav"),
    "-map","0:v:0","-map","1:a:0","-vf","hqdn3d=1.0:0.8:1.3:1.0,format=yuv420p",
    "-c:v","libx264","-threads","6","-preset","fast","-crf","17","-c:a","aac",
    "-b:a","192k","-movflags","+faststart",str(temp)],check=True)
streams=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(temp)]))["streams"]
video,audio=streams
assert int(video["nb_frames"])==count and video["r_frame_rate"]==f"{fps}/1"
assert audio["channels"]==2 and abs(float(audio["duration"])-count/fps)<.05
subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(temp),"-f","null","-"],check=True)
temp.replace(movie)
(work/"checks/movie.json").write_text(json.dumps(dict(
    video=video["codec_name"],audio=audio["codec_name"],frames=count,fps=fps,
    size=[video["width"],video["height"]],seconds=float(video["duration"]),full_decode=True
),ensure_ascii=False,indent=2),encoding="utf8")
print(movie, count, video["duration"],flush=True)
