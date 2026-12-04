"""Render the head task state without claiming completion from artifact presence."""
import json, html, argparse
from pathlib import Path

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    data=json.loads(Path(__file__).with_name('head_checkpoints.json').read_text(encoding='utf-8'))
    cards=[]
    for n in data['nodes']:
        checks=''.join('<li>'+html.escape(x)+'</li>' for x in n['checks'])
        evidence=''.join('<a href="'+Path(x).as_uri()+'">证据 '+str(i+1)+'</a> ' for i,x in enumerate(n['evidence']))
        note='<p class="note">'+html.escape(n.get('progress_note',''))+'</p>' if n.get('progress_note') else ''
        cards.append(f'<article class="{n["status"]}"><small>{n["id"]} · {n["status"]} · 前置 {", ".join(n["depends"]) or "无"}</small><h2>{html.escape(n["name"])}</h2>{note}<p>{html.escape(" / ".join(n["tools"]))}</p><ul>{checks}</ul>{evidence}</article>')
    rules=''.join('<li>'+html.escape(x)+'</li>' for x in data['rules'])
    refs=''.join(f'<a href="{Path(x).as_uri()}"><img src="{Path(x).as_uri()}" alt="原始参考"></a>' for x in data['references'])
    reviews=''.join('<p>'+html.escape(str(x))+'</p>' for x in data['reviews']) or '<p>尚未接受新候选。当前输入仍是 candidate-08。</p>'
    snapshot=data.get('progress_snapshot',{})
    summary='<section><h2>当前进度 · '+html.escape(snapshot.get('date',''))+'</h2><p>'+html.escape(snapshot.get('summary',''))+'</p></section>' if snapshot else ''
    candidates=[]
    for item in snapshot.get('candidates',[]):
        image_uri=Path(item['image']).as_uri()
        candidates.append('<article class="active"><h2>'+html.escape(item['title'])+'</h2><a href="'+image_uri+'"><img class="candidate" src="'+image_uri+'" alt="'+html.escape(item['title'])+'"></a><p>'+html.escape(item['note'])+'</p><a href="'+Path(item['path']).as_uri()+'">候选 blend</a></article>')
    summary+='<div class="grid">'+''.join(candidates)+'</div>'
    page='''<!doctype html><html lang="zh"><meta charset="utf-8"><title>头雕复刻工作台</title><style>
    body{margin:0;background:#11151b;color:#e6ebf0;font:16px/1.65 system-ui,"Microsoft YaHei"}main{max-width:1200px;margin:auto;padding:36px}h1{font-size:32px;margin:0}h2{font-size:19px}small{color:#aab8c8}header p{color:#aab8c8}.refs{display:flex;gap:16px}.refs img{height:240px;max-width:100%;object-fit:contain;background:#232a35}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(330px,1fr));gap:16px;margin:24px 0}article{padding:20px;background:#1b222d;border-top:4px solid #4c5563;border-radius:8px}.active{border-color:#f4b75c}.accepted{border-color:#57c6a0}.rejected{border-color:#ef7180}article p{font-size:14px;color:#a9c9e8}ul,ol{padding-left:22px}a{color:#9ecbff}section{padding:20px;background:#1b222d;margin-top:24px;border-radius:8px}.route{padding:18px;background:#222b38;color:#a9c9e8;font-weight:600}
    .refs{overflow-x:auto}.refs a{flex:none}.candidate{width:100%;height:300px;object-fit:contain;background:#12161c}article .note{color:#f3d7a6;border-left:2px solid #f4b75c;padding-left:12px}
    </style><main><header><small>REFERENCE → STRUCTURE → EDIT → CHECK → REVIEW</small><h1>'''+html.escape(data['title'])+'</h1><p>'+html.escape(data['scope'])+'</p></header>'+summary+'<div class="refs">'+refs+'</div><p class="route">C0 参考 → C1 控制网格 → C2 眼睛/镜片 → C3 鼻子与下巴复查 → C4 嘴周；C5 头盔与 C7 门片并行候选 → C6 整合与全头验收</p><div class="grid">'+''.join(cards)+'</div><section><h2>执行约束</h2><ol>'+rules+'</ol></section><section><h2>独立复查与候选决定</h2>'+reviews+'</section></main></html>'
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(page,encoding='utf-8');print(a.out)
if __name__=='__main__':main()
