"""Run explicitly requested read-only research consultations; never log credentials."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent.parent


def deepseek_request(path, payload=None, timeout=240):
    base = os.environ.get('DEEPSEEK_BASE_URL', 'https://api.deepseek.com').rstrip('/')
    key = os.environ.get('DEEPSEEK_API_KEY')
    if not key:
        raise RuntimeError('DEEPSEEK_API_KEY is not set')
    request = urllib.request.Request(
        base + path,
        data=None if payload is None else json.dumps(payload).encode('utf-8'),
        headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def consult_deepseek():
    available = [row['id'] for row in deepseek_request('/models', timeout=30)['data']]
    requested = os.environ.get('DEEPSEEK_MODEL')
    choices = [requested] if requested else ['deepseek-v4-pro', 'deepseek-reasoner', 'deepseek-chat', 'deepseek-flash']
    model = next((name for name in choices if name in available), None)
    if not model:
        raise RuntimeError('Configured/default DeepSeek model is not in models list')
    prompt = (ROOT / 'brief.md').read_text(encoding='utf-8')
    prompt += '\n\n已完成的源码调查：\n' + (PROJECT / 'outputs/cad-harness-audit-20261103/REPORT.md').read_text(encoding='utf-8')
    prompt += '''\n\n请作为机械软件/训练工程师给出独立落地建议，中文 2000 字左右。你没有实际 CAD、图像或浏览工具，本回答只是基于提供材料的工程分析。重点：
1. 比较 FreeCAD 原生装配路线与 build123d 几何+薄层路线，选主线并给出最小真实 preflight；
2. tree、机械连接、跨支关系、状态、缓存、稳定 ID 与局部修改怎么协同工作，尤其避免多个重复真值；
3. 首个 demo 选台虎钳、齿轮组或千斤顶，给关键实测与故意错误；第二个如何自然变成好玩的腕甲展开；
4. 同一个模型/预算下，如何验证 harness 增益与方法，而不只做到更多工程；
5. 点出 5 个最会让项目走弯路的设计选择并给简洁替代。
不要捏造运行结果、软件 API 或引文；不要泛泛新颖性批判。直接给机制、选择和实施次序。'''
    payload = {'model': model, 'messages': [
        {'role': 'system', 'content': 'You are a practical mechanical CAD and ML systems engineer. Distinguish supplied source facts from your proposed design. Give concrete, concise recommendations.'},
        {'role': 'user', 'content': prompt},
    ], 'max_tokens': 11000, 'stream': False}
    start = time.time()
    result = deepseek_request('/chat/completions', payload)
    message = result['choices'][0]['message']
    content = message.get('content') or ''
    if not content.strip():
        raise RuntimeError('DeepSeek returned no final answer')
    (ROOT / 'deepseek-consultation.md').write_text(content, encoding='utf-8')
    metadata = {'provider': 'deepseek', 'requested_model': model, 'response_model': result.get('model'),
                'usage': result.get('usage'), 'finish_reason': result['choices'][0].get('finish_reason'),
                'elapsed_seconds': round(time.time()-start, 2), 'review_type': 'text-only supplied-source engineering consultation'}
    (ROOT / 'deepseek-metadata.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'ok': True, 'provider': 'deepseek', 'model': metadata['response_model'], 'chars': len(content), 'finish_reason': metadata['finish_reason']}), flush=True)


def review_draft():
    available = [row['id'] for row in deepseek_request('/models', timeout=30)['data']]
    model = os.environ.get('DEEPSEEK_MODEL') or next(name for name in ['deepseek-v4-pro', 'deepseek-reasoner', 'deepseek-chat', 'deepseek-flash'] if name in available)
    prompt = '''请审阅以下即将交给用户的机械 harness 工程调研与计划。读者是用户本人和后续实现 agent。用户已确定从零件→传动→功能装配→驱动→多状态装备→Jaeger 的路线，强调 tree、跨分支关系、状态、组件缓存、测量、上下文效率、修改追踪，已有能力直接复用；认可审美 bias；本轮允许只做调研，不要求部署。不要另做文献调查。
请检查：明确方向是否被保留、FreeCAD 主路线与预飞行是否具体、是否有双真值/拓扑引用/合法闭环/缓存失效/假成功问题、demo 的实际行为是否能被验收、是否有不必要架构或反复防御。不要凭空质疑已有源码事实，不要以审美主观为由删视觉目标。只列至多 6 个会影响实现的具体问题（位置+成因+最小修改）；没有则说明通过。约 800 字，不重写全文。
'''
    for name in ['REPORT.md', 'DEMO_PLAN.md', 'TOOL_WORKFLOW.md']:
        prompt += '\n\n===== ' + name + ' =====\n' + (ROOT / name).read_text(encoding='utf-8')
    start = time.time()
    result = deepseek_request('/chat/completions', {'model': model, 'messages': [
        {'role': 'system', 'content': 'Review the actual supplied draft for material engineering issues. Concise, concrete, proportional; do not invent test results.'},
        {'role': 'user', 'content': prompt}], 'max_tokens': 3500, 'thinking': {'type': 'disabled'}, 'stream': False})
    content = result['choices'][0]['message'].get('content') or ''
    metadata = {'model': result.get('model'), 'usage': result.get('usage'), 'finish_reason': result['choices'][0].get('finish_reason'), 'elapsed_seconds': round(time.time()-start, 2), 'review_type': 'actual three-document draft review, text only'}
    (ROOT / 'draft-review-metadata.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8')
    if not content.strip():
        raise RuntimeError('Draft review returned no final answer')
    (ROOT / 'draft-review.md').write_text(content, encoding='utf-8')
    print(json.dumps({'ok': True, 'provider': 'deepseek', 'review': 'draft', 'chars': len(content), 'finish_reason': metadata['finish_reason']}), flush=True)


def consult_claude():
    prompt = '''你是只读的机械 CAD harness 实现调研者。请先读 outputs/mechanical-harness-plan-20261103/brief.md 与 outputs/cad-harness-audit-20261103/REPORT.md。
然后详细参考 C:/Users/user/.codex/skills/procedural-game-craft/SKILL.md 以及 playbooks/trajectory.md、character-animation.md、experience-qa.md 中与机械动作和分层制作相关的部分。
按需要读取 outputs/cad-harness-audit-20261103/sources/ 下的已固定源码，重点是 CAD-Harness 的 measurements、workflow/runner 和 CADCLAW 的装配连接语义。可以有限使用 WebSearch/WebFetch 核查 FreeCAD 原生 Assembly、齿轮/丝杆/台虎钳示例；不要重复全面文献综述。
请输出中文工程建议约 2000 字：
1. GameCraft 哪些具体机制值得迁移为 skill，哪些应落入 runtime；
2. 成熟实现哪些可以直接使用、哪些只借设计，FreeCAD 原生装配 vs build123d 哪个更符合用户的递进路线；
3. 组件 tree、跨支关系、状态切换、零件缓存与局部修改的最小一致性协议；
4. 三个递进 demo，逐一给“实际应发生什么、怎样测、出现什么错误要回到哪层”；
5. 审查可能的过度架构或弱验收，最终回到 JaegerBench 的好看模型+动态机械设计与后训练。
把源码事实和你的建议分清。给少量可追溯文件路径或官方链接，不编造 API 和运行结果。只读取与分析，不编辑文件、不安装、不启动仿真、不运行 shell、不调用其他模型或子 agent。直接返回最终研究意见。'''
    empty_mcp = ROOT / 'empty-mcp.json'
    empty_mcp.write_text('{"mcpServers": {}}', encoding='utf-8')
    cli = Path(os.environ.get('USERPROFILE', 'C:/Users/user')) / '.local/bin/claude.exe'
    args = [str(cli), '-p', '--output-format', 'json', '--no-session-persistence', '--disable-slash-commands',
            '--strict-mcp-config', '--mcp-config', str(empty_mcp), '--tools', 'Read,Glob,Grep,WebSearch,WebFetch',
            '--allowedTools', 'Read,Glob,Grep,WebSearch,WebFetch', '--add-dir', 'C:/Users/user/.codex/skills/procedural-game-craft',
            '--setting-sources', 'user', prompt]
    start = time.time()
    result = subprocess.run(args, cwd=PROJECT, capture_output=True, encoding='utf-8', errors='replace', timeout=600)
    (ROOT / 'claude-output.json').write_text(result.stdout, encoding='utf-8')
    # Preserve stderr locally; terminal output is limited to status, avoiding provider/auth diagnostics.
    (ROOT / 'claude-stderr.log').write_text(result.stderr, encoding='utf-8')
    if result.returncode:
        raise RuntimeError('Claude Code returned a nonzero exit; inspect local stderr without exposing secrets')
    output = json.loads(result.stdout)
    content = output.get('result') or ''
    (ROOT / 'claude-consultation.md').write_text(content, encoding='utf-8')
    metadata = {k: output.get(k) for k in ['subtype', 'is_error', 'num_turns', 'duration_ms', 'usage', 'modelUsage', 'total_cost_usd', 'permission_denials']}
    metadata.update({'elapsed_seconds': round(time.time()-start, 2), 'review_type': 'read-only source and skill consultation'})
    (ROOT / 'claude-metadata.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'ok': not output.get('is_error', False), 'provider': 'claude-code', 'chars': len(content), 'subtype': output.get('subtype')}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('provider', choices=['models', 'deepseek', 'claude', 'draft'])
    args = parser.parse_args()
    if args.provider == 'models':
        print(json.dumps([row['id'] for row in deepseek_request('/models', timeout=30)['data']]))
    elif args.provider == 'deepseek':
        consult_deepseek()
    elif args.provider == 'draft':
        review_draft()
    else:
        consult_claude()
