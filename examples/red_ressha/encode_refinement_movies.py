"""Encode only complete frame sequences and bind videos to native sources."""
from pathlib import Path
import sys,json,hashlib,subprocess,shutil
root=Path(sys.argv[1]);out=root/'delivery-door-face-v2'
ffmpeg='C:/Users/user/AppData/Local/Microsoft/WinGet/Links/ffmpeg.exe'
ffprobe='C:/Users/user/AppData/Local/Microsoft/WinGet/Links/ffprobe.exe'
shutil.copy2(root/'delivery-face-refined/transformation.ass',out/'transformation.ass')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
records=[]
for folder,count,rate,name in [('door-frames',120,24,'door-motion.mp4'),('frames',240,12,'transformation.mp4')]:
    files=[out/folder/f'{i:04d}.png' for i in range(1,count+1)]
    if not all(p.is_file() and p.stat().st_size>0 for p in files):raise RuntimeError('Incomplete '+folder)
    argv=[ffmpeg,'-hide_banner','-loglevel','error','-y','-framerate',str(rate),'-i',folder+'/%04d.png']
    if folder=='frames':argv+=['-vf','subtitles=transformation.ass']
    argv+=['-r','24','-c:v','libx264','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart',name]
    subprocess.run(argv,cwd=out,check=True)
    probe=json.loads(subprocess.check_output([ffprobe,'-v','quiet','-print_format','json','-show_format','-show_streams',str(out/name)]))
    native=out/('head-study.blend' if folder=='door-frames' else 'red-ressha.blend')
    records.append({'video':name,'video_sha256':sha(out/name),'model':str(native),'model_sha256':sha(native),
        'native_frames':count,'input_fps':rate,'encoded_fps':24,'duration_seconds':float(probe['format']['duration']),
        'frames_sha256':hashlib.sha256(''.join(sha(p) for p in files).encode()).hexdigest(),'probe':probe})
(out/'animation-export.json').write_text(json.dumps({'videos':records,'renderer_source_sha256':{p:sha(Path(__file__).with_name(p)) for p in ['deliver.py','render_door_movie.py','encode_refinement_movies.py']}},indent=2))
print(json.dumps([{k:r[k] for k in ['video','native_frames','duration_seconds']} for r in records]))
