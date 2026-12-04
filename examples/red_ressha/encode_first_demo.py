"""Verify the complete native frame sequence, encode and validate the film."""
from pathlib import Path
import hashlib
import json
import subprocess

from PIL import Image

REPO=Path(__file__).resolve().parents[2]
OUT=REPO/'workspaces/red-ressha-first-demo'
FFMPEG='C:/Users/user/AppData/Local/Microsoft/WinGet/Links/ffmpeg.exe'
FFPROBE='C:/Users/user/AppData/Local/Microsoft/WinGet/Links/ffprobe.exe'

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    rendered=json.loads((OUT/'render-complete.json').read_text(encoding='utf-8'))
    plan=json.loads((OUT/'film-plan.json').read_text(encoding='utf-8'))
    assert sha(Path(plan['source']))==plan['source_sha256']
    paths=[OUT/'frames'/f'{f:04d}.png' for f in range(1,481)]
    for path in paths:
        with Image.open(path) as im:
            assert im.size==(1920,1080),(path,im.size)
            im.verify()
    assert rendered['sequence_sha256']==hashlib.sha256(''.join(sha(p) for p in paths).encode()).hexdigest()
    video=OUT/'red-ressha-first-demo.mp4'
    temporary=OUT/'encoding.tmp.mp4'
    subprocess.run([FFMPEG,'-hide_banner','-loglevel','error','-y','-framerate','24','-start_number','1',
                    '-i',str(OUT/'frames/%04d.png'),'-c:v','libx264','-preset','slow','-crf','17',
                    '-pix_fmt','yuv420p','-profile:v','high','-movflags','+faststart',str(temporary)],check=True)
    probe=json.loads(subprocess.check_output([FFPROBE,'-v','error','-count_frames','-show_entries',
        'stream=codec_name,width,height,r_frame_rate,nb_read_frames,pix_fmt:format=duration,size',
        '-of','json',str(temporary)],text=True))
    stream=probe['streams'][0]
    assert (stream['width'],stream['height'])==(1920,1080)
    assert stream['nb_read_frames']=='480' and stream['r_frame_rate']=='24/1'
    assert abs(float(probe['format']['duration'])-20)<.01
    subprocess.run([FFMPEG,'-v','error','-i',str(temporary),'-f','null','-'],check=True)
    temporary.replace(video)
    with Image.open(OUT/'frames/0336.png') as im:im.save(OUT/'poster.jpg',quality=95)
    (OUT/'index.html').write_text('''<!doctype html><html lang="zh"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>红色烈车 · 第一个 Demo</title>
<style>body{margin:0;background:#000;color:#ddd;font:16px/1.6 system-ui}main{max-width:1440px;margin:32px auto;padding:0 20px}video{display:block;width:100%;background:#000}h1{font-size:23px}a{color:#ccc}p{color:#888}</style>
<main><h1>红色烈车 · 第一个 Demo</h1><video controls playsinline preload="metadata" poster="poster.jpg" src="red-ressha-first-demo.mp4"></video>
<p>20 秒 · 1920 × 1080 · 24 fps · Cycles 完整渲染</p>
<a href="red-ressha-first-demo.mp4" download>下载视频</a> · <a href="red-ressha-demo.blend">Blender 演示场景</a></main></html>''',encoding='utf-8')
    report={'video':str(video),'sha256':sha(video),'probe':probe,'source_model_unchanged':True,
            'rendered_frames':rendered,'storyboard_review':'root + final_install_review accepted 8 original rendered keyframes',
            'validation':'480 PNGs decoded/verified at native resolution; encoded MP4 fully decoded without errors; fixed whole-model framing preflight passed; original geometry preserved',
            'sound':'silent','scene':str(OUT/'red-ressha-demo.blend')}
    (OUT/'video-delivery.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    (OUT/'README.txt').write_text('''红色烈车 · 第一个 Demo

red-ressha-first-demo.mp4：20秒 / 1080p / 24fps / H.264。
火车驶入、停稳、完整变形、转向正面，最后定格3秒。纯黑背景，全身镜头。
index.html：本地播放页。
red-ressha-demo.blend：可编辑的演示场景，时间轴1–480帧。
film-plan.json / video-delivery.json：镜头、源模型哈希和输出核对。

使用已验收的新脸+头盔+整车版本。只增加展示位移、时间重排和转正，不修改成品几何。
Cycles / OptiX逐帧渲染；最后72帧为相同正面定格。无音轨。
''',encoding='utf-8')
    print(json.dumps({'video':str(video),'probe':probe},ensure_ascii=False))

if __name__=='__main__':main()
