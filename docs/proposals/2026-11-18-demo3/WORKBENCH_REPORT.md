# 机构工作台 MVP 验收

2026-11-18，Windows，工作树 D:/Craft/repo-workbench，分支 codex/workbench。

## 启动

```powershell
Set-Location D:/Craft/repo-workbench
$env:PYTHONPATH = 'D:/Craft/repo-workbench/src'
$env:OPENBLAS_NUM_THREADS = '1'
& 'D:/Craft/runtime/venv/Scripts/python.exe' -m mechharness workbench --port 8765
```

在浏览器打开 http://127.0.0.1:8765/。配置默认登记 demo3 项目和当前工作树。通过重复指定 `--project DIR` 增加项目。服务只监听本机地址，页面资源随源码交付。 [项目配置](../../../config/workbench.json)

派发时，在同一环境运行以下命令。将 `DIR`、`FILE` 和 `M` 换成已登记目录、登记范围内的任务说明和所需的 Codex 模型。 `--title` 可覆盖从任务说明提取的标题。

```powershell
& 'D:/Craft/runtime/venv/Scripts/python.exe' -m mechharness workbench dispatch --project DIR --cd DIR --order FILE --model M --effort high
```

## 页面数据

| 页面 | 读取与显示 |
| --- | --- |
| 任务 | 项目 `orders/<run-id>/` 的说明、运行记录、日志和可选报告。每 4 秒刷新任务状态及选中任务。Git 工作目录在派发时保存基线，在进程退出后保存结束比较。文件列表排除派发前已存在且未再变化的改动，统计使用派发时的 HEAD 比较这些文件。 |
| 素材库 | 现有机构库的搜索和条目详情。用途芯片走机构库的用途匹配，层级筛选也由机构库执行。状态、范围和覆盖取自目录声明。 |
| 经验 | 各提案的 `LESSONS.md`，按通用和专用分组，可搜规则、证据和项目。证据和进入 harness 的位置随原行展示。 |
| 提案 | 有 `README.md` 的提案目录及其 Markdown 文档。实施顺序的状态来自同目录的 `status.json`，格式示例为 `{"1":"已验收"}`。当前 demo3 没有状态文件，五个步骤均显示“未开始”。 |
| 模型 (3D) | 显示占位页并打开现有查看器方案。 |

任务页按原位置读取用户指定的三份历史任务，也显示目录中已有的工作台任务。它们缺少可核查的退出码和进程记录，状态显示“未知”。历史任务按说明文件的修改时间排序。工作台任务的补充说明显示在对应任务下。

## 实际 HTTP 响应

验收服务由 `python -m mechharness workbench --port 0` 启动，本次端口为 62358。下文保留实际响应的部分字段，长文本只取开头，日志行数由返回的数组计数。

### 页面和项目

```text
GET / → 200 text/html; charset=utf-8
<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>机构工作台</title>
```

```text
GET /api/projects → 200
{"projects":[{"id":0,"name":"kabutack-demo3","path":"D:\\Craft\\projects\\kabutack-demo3"},{"id":1,"name":"repo-workbench","path":"D:\\Craft\\repo-workbench"}],"viewer":"/#document?project=1&path=docs%2Fproposals%2F2026-11-18-demo3%2FVIEWER.md"}
```

### 任务

```text
GET /api/runs → 200
{"runs":[
  {"id":"legacy:step2_appearance_gate","legacy":true,"model":"gpt-6.2-sol","status":"unknown"},
  {"id":"legacy:dashboard","legacy":true,"model":"gpt-6.2-sol","status":"unknown"},
  {"id":"legacy:harness_feedback","legacy":true,"model":"gpt-6.2-sol","status":"unknown"},
  {"id":"legacy:refine1","legacy":true,"model":"gpt-6.2-astra","status":"unknown"}
]}

GET /api/run?project=0&id=legacy:refine1 → 200
{"id":"legacy:refine1","status":"unknown","model":"gpt-6.2-astra","effort":"high","exit_code":null,
 "order_html":"<h1 id=\"order-kabutack-refine-round-1\">Order: Kabutack refine round 1</h1>",
 "report_html":"<h1 id=\"卡布达第一轮修形与验收\">卡布达第一轮修形与验收</h1>",
 "git":{"available":false}}
log 返回 40 行
```

### 素材库

```text
GET /api/library?q=翻折&tier=native_template → 200
{"status":"pass","count":2,
 "use_tags":["收纳","翻折","滑动遮盖","关节换位","单向限位","可拆","两轴关节","末端切换","直线导向","同步联动","轴向止脱","轴向旋转"],
 "entries":[
   {"id":"native.captured-hinge","tier":"native_template","uses":["翻折","轴向止脱"]},
   {"id":"native.recessed-double-axis","tier":"native_template","uses":["收纳","翻折","两轴关节","轴向止脱"]}
 ]}

GET /api/entry?id=native.captured-hinge → 200
{"id":"native.captured-hinge","title":"双耳支承铰链与 C 形止脱件","tier":"native_template",
 "source_files":[{"role":"nominal","path":"methods/mechanism-library/native/captured_hinge/assembly.py"}],
 "coverage":"名义实体、轴孔和离散翻折。C 形件弹性装入、扣合力、止脱力和循环寿命待实体评估。"}

GET /api/entry?id=reference.demo3-flip-crank → 200
{"id":"reference.demo3-flip-crank","title":"180° 翻转换位曲柄","tier":"reference",
 "uses":["关节换位","翻折"],"declared_ranges":{"演示换位角_deg":180},"status":"demo 级，未做反例"}
```

### 经验和提案

```text
GET /api/lessons?q=膝肘 → 200
{"lessons":[{"group":"通用","proposal":"2026-11-18-demo3","columns":[
  {"label":"demo3 发生了什么","html":"复盘记录膝肘 1.45 rad 和外展 ±0.8 rad 来自扫查，关节表沿用了这些上限。 <a href=\"/#document?project=0&amp;path=notes%2FLESSONS_for_harness.md\">复盘</a> · <a href=\"/#document?project=0&amp;path=cad%2Fassembly.py\">关节表</a>"},
  {"label":"规则","html":"关节限位带上扫查条件。多轴联合活动时复查相邻件，实体止挡另验。"},
  {"label":"进 harness 的位置","html":"<a href=\"/#document?project=1&amp;path=methods%2Fmechanism-library%2FREADME.md\">机构库</a>和<a href=\"/#document?project=1&amp;path=docs%2Fproposals%2F2026-11-18-demo3%2FPATH_CHECK.md\">逐帧干涉</a>"}
]}]}

GET /api/proposals → 200
{"project":1,"proposals":[{"id":"2026-11-18-demo3","title":"demo3 回流提案",
 "documents":[{"name":"README.md"},{"name":"APPEARANCE_GATE.md"},{"name":"DEMO_VIDEO_PRINCIPLES.md"},{"name":"LESSONS.md"},{"name":"PATH_CHECK.md"},{"name":"REPORT.md"},{"name":"VIEWER.md"},{"name":"WORKBENCH_REPORT.md"}]}]}

GET /api/document?project=1&path=docs/proposals/2026-11-18-demo3/README.md → 200
{"title":"demo3 回流提案","path":"docs/proposals/2026-11-18-demo3/README.md",
 "html":"<h1 id=\"demo3-回流提案\">demo3 回流提案</h1>…<th>状态</th>…<td>未开始</td>…"}
```

## 浏览器检查

用 D:/Craft/dependencies/browser 下的 Playwright 驱动本机 Chrome 157.0.8103.79，逐页打开并查看截图。点击用途、切换层级和主题、按关键词筛查经验并打开 demo3 的关节表、查看实施进度列和打开查看器方案。任务日志轮询请求返回后，报告保留展开状态。页面错误和外部资源请求均为 0。

[任务](workbench/01-tasks.png) · [素材库](workbench/02-library.png) · [经验](workbench/03-lessons.png) · [提案](workbench/04-proposals.png) · [模型](workbench/05-model.png)

## 测试

同一进程运行全量 pytest，**309 项通过，用时 163.64 秒**。原有 290 项，工作台新增 19 项。Python 实际导入了 `D:\Craft\repo-workbench\src\mechharness\__init__.py`。也使用 `python -S` 成功创建本机监听，验证了工作台启动无需加载第三方包。

首轮有两项既有 MCP 测试在子进程初始化时报 OpenBLAS 内存不足。测试环境现在把工作树的 `PYTHONPATH` 和线程限制传给 MCP stdio 子进程。后续复跑还观察到既有 STL 导出访问冲突和 Blender 子进程退出。最终通过的全量运行将本轮测试进程的 CPU 亲和性限制为 24 个逻辑处理器中的 2 个，并设置 `OPENBLAS_NUM_THREADS=1` 和 `OMP_NUM_THREADS=1`。该设置作用于本轮测试，不改机器配置。

## 范围与待验证

3D 场景播放、关节操作、反馈写回和二进制附件预览留待后续。浏览器页面只读，派发入口为 CLI。

派发用模拟 Codex 验证了标准输入、参数、运行中 PID、成功和失败退出、结束时间及 Git 比较。真实模型调用和 Windows 以外的平台本轮未测试。


## 复查后补充（2026-11-18，review 时手工加的）

第一版任务单漏了“交付与预览”，旧任务的状态也全部显示未知。这两处在复查时补上。

| 补充 | 做法 | 怎么验证的 |
| --- | --- | --- |
| 交付与预览页 | 新增 `deliverables.py`、`/api/deliverables`、`/file`（只放行图片和视频，支持分段请求）。按项目列出 `releases/<版本>/`：留档说明、可播放的视频、预览图缩略图、模型文件和复制路径；再加最近的检查报告摘要和最新预览图。素材条目指向某个项目时，详情里多一条到该项目交付页的链接。 | 用卡布达项目的真实归档调接口：1 个版本、1 段视频、9 张图、36 个模型文件。整段取视频 21711945 字节，与磁盘文件大小一致；分段请求返回 206 和正确的范围；STEP 文件被拒（403）。在本机 Chrome 里打开：视频已加载（83.43 秒，960x540），21 张图 0 张损坏，外部请求 0。截图见 [交付与预览](workbench/06-deliverables.png)。 |
| 旧任务状态 | 只按能观察到的事实判断：收尾消息文件存在记为已完成（注明退出码未记录）；日志 3 分钟内有更新记为运行中；否则未知。页面显示“状态依据”。 | 当时四个旧任务显示为 2 个运行中、2 个已完成，与实际一致。 |

新增 2 项测试（归档列表与媒体分段、素材到交付的链接），并改了旧任务导入的断言。

没做的：3D 查看器仍是占位页；页面里不能派任务（只读，派发走命令行）；真实模型的派发命令还没有用真的 Codex 跑过。
