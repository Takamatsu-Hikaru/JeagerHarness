"""One bounded, explicitly authorized text review using the existing DeepSeek config."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
existing = ROOT.parent / 'mechanical-harness-plan-20261103/reviewers.py'
spec = importlib.util.spec_from_file_location('existing_reviewer_transport', existing)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
model = json.loads((existing.parent / 'deepseek-metadata.json').read_text(encoding='utf-8'))['response_model']
prompt = '''请对下面已经写好的研究调研报告做一次独立的内容审阅。读者是想做机械 harness / JaegerBench 的研究者，问题是 AgentCAD 的研究 novelty 怎样，以及面向 AI 的 OS/harness 与业界落地是否值得做。用户赞成复用成熟工作，重视机制、实际工程与表达，不希望把所有方向都用“已有工作做过了”否掉。
检查主张与证据是否相称、是否把业界工程材料或 workshop 说成主会、是否真的回答 AgentCAD 与我们该怎么做、是否不必要扩展成通用 OS 平台。你没有浏览/运行工具，不要自行编造论文或宣称核验过来源。只列最多 5 个影响结论的具体问题与最小修改；如果没有，说明可交付。800 字以内，不重写报告，不要求泛泛免责声明。
'''
prompt += '\n\n' + (ROOT / 'REPORT.md').read_text(encoding='utf-8')
result = module.deepseek_request('/chat/completions', {'model': model, 'messages': [{'role': 'user', 'content': prompt}], 'thinking': {'type': 'disabled'}, 'max_tokens': 2600, 'stream': False})
text = result['choices'][0]['message'].get('content') or ''
if not text.strip():
    raise RuntimeError('No final review returned')
(ROOT / 'review.md').write_text(text, encoding='utf-8')
metadata = {'actual_model': result.get('model'), 'usage': result.get('usage'), 'finish_reason': result['choices'][0].get('finish_reason'), 'scope': 'actual REPORT.md text review; no browsing, no CAD or experiment execution'}
(ROOT / 'review-metadata.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'ok': True, 'model': metadata['actual_model'], 'chars': len(text), 'finish_reason': metadata['finish_reason']}))
