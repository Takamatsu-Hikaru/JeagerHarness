"""Deterministic original/before/after contact sheet, no per-image warping."""
from pathlib import Path
import argparse, json
from PIL import Image, ImageDraw, ImageFont

def main():
    p = argparse.ArgumentParser(); p.add_argument('--trial', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True); a = p.parse_args(); a.out.mkdir(parents=True, exist_ok=True)
    session = json.loads(Path('D:/cadjeagerbench-runtime/red-ressha/.mechanical/visual/feedback-274c39edce5b4add9b1e6af9a20b274d/session.json').read_text())
    trial = next(t for t in session['trials'] if a.trial.name in json.dumps(t))
    # The before render may be a cached preview in a previous feedback run.
    before = Path(trial['before']['images']['reference_view']['path'])
    original = Path('D:/Temp/codex-clipboard-32459e61-76d3-446a-b0fd-8e72f0749932.jpg')
    after = a.trial/'after/reference_view.png'
    imgs = [Image.open(x).convert('RGB') for x in (original, before, after)]
    width=600; header=50; canvas=Image.new('RGB',(1816,1000),(22,27,34)); draw=ImageDraw.Draw(canvas)
    font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',22)
    small=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',17)
    for k,(img,title) in enumerate(zip(imgs,['原始实物照片','本轮修改前','本轮候选 · 连续下盔'])):
        x=8+k*600; draw.text((x+10,12),title,font=font,fill='white')
        canvas.paste(img.crop((180,665,780,975)),(x,header))
        # Same 40 px reference grid; not silhouette fitting or rescaling.
        for yy in range(680,961,40):
            y=header+yy-665; draw.line((x,y,x+600,y),fill='#61717c',width=1)
            draw.text((x+4,y+1),str(yy),font=small,fill='#a3c4dc')
        crop=img.crop((205,680,375,960)).resize((340,560),Image.Resampling.LANCZOS)
        canvas.paste(crop,(x+125,390))
        draw.text((x+10,365),'左侧局部 · 三栏使用相同裁切和倍率',font=small,fill='#b9cbd9')
    draw.text((16,965),'先看红壳→银颈→横轨→槽面→底沿的连续关系，再看交界高度、宽度与侧向包覆。',font=font,fill='#e0eaf1')
    canvas.save(a.out/'lower-helmet-reference-before-after.png')
    print(a.out/'lower-helmet-reference-before-after.png')

if __name__ == '__main__': main()
