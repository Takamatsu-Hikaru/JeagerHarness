# Harness 代码阅读指南

写于 2026-11-18，对应分支 `codex/demo3-feedback`。目的：让你把整套 harness 从头到尾读一遍时少走弯路。
文中出现的路径、函数、命令都用 `scripts/check_reading_guide.py` 核对过存在；行数是当天实际统计。

## 1. 一页总览

**它是什么。** 给 agent 用的机械设计反馈环：agent 用 Python 写一个场景（零件、关节、端口），harness 把它变成
真实的 CAD 几何，量它、渲染它、检查它，并把每次检查的结论和证据按版本存下来。agent 根据结论改下一版。

**一个循环。** 建模 → 观察和量测 → 检查 → 改。

**"pass"在这里的意思。** 只表示"这一项确实量过，而且过了"。没量的写 `not_checked`，算不出来的写 `error`。
整套代码里最重要的纪律就是这一条；第一阶段整改修的全是把没量的东西报成 pass 的地方。

**分层。**

```
场景源码（.py，build() 返回场景字典）
   │  backend.build_scene            真实几何：STEP/STL、体积、包围盒、几何哈希
   ▼
清单（manifest，去掉了形状对象的场景 + 实测属性）
   │  store.Store.import_scene       版本、变化检测、让旧检查失效
   ▼
项目库（SQLite：版本、检查、状态、产物、事件、任务）
   │  runtime.Runtime.*              把上面两层接起来的一组动作
   ▼
三个入口：命令行 cli.py ｜ MCP 服务 mcp_server.py ｜ 工作台 workbench/
```

**规模。** `src/mechharness` 29 个模块共 11502 行；`workbench` 子包 10 个模块 1813 行，另有页面
`index.html` 和 `static/` 下 4 个文件（样式、页面逻辑、三维查看器，共 1654 行）。测试 42 个文件，342 项，全量跑一次约 3 到 4 分钟。

## 2. 目录地图

| 目录 | 放什么 |
| --- | --- |
| `src/mechharness/` | 全部产品代码。下一节逐个讲。 |
| `tests/` | 测试。`conftest.py` 自动限制数值库线程数，并把线程限制和源码路径传给 MCP 子进程。 |
| `methods/` | 可重跑的验证方法，不是库代码：`verify_jaeger_engineering.py`（整套工程验证，42 项结论）、`mechanism-library/`（机构库目录和三个原生样件）、`appearance-gate/`（外观验收门在卡布达超级头上的实跑）、`jaeger-blender-conservation/`、`geometric-fidelity/`。 |
| `examples/` | 场景源码样例。先看 `plate.py`（最小场景）和 `transformation_motion/swing_arm.py`（带关节、配合、模式）。 |
| `catalog/` | `resources.json`：项目里工具、素材、方法、证据的只读索引，由 `craft_catalog.py` 读。 |
| `docs/` | 设计和流程文档。`INFRA_ROADMAP.md` 是整改路线；`proposals/2026-11-18-demo3/` 是卡布达 demo 回流的提案和实施状态。 |
| `scripts/` | 运维脚本：`configure_clients.py`（生成 MCP 客户端配置）、`verify_case.py`、`bench/optimization_review.py`（基准量测）。 |
| `config/` | `runtime.json`、`workbench.json`（工作台登记的项目）。 |
| `tasks/` | `mechanical-v1.json`：评测任务定义。 |
| `knowhow/`、`cases/` | 做事的原则和成败案例，开工前先读（见 `AGENTS.md`）。 |
| `src/mechharness/vision/` | 图↔代码工具：描线、校正、三角化、SfM、对比板、一眼信号、灰模出图、场景导出、抽帧、连续性、调色。说明见该目录 README。 |
| `archive/` | 早期调研（`research-2026-11/`）和带日期的旧提案、审计，读代码时可以跳过。 |

## 3. 阅读顺序

时间按"认真读一遍"估算，合计约 9 小时。标"可跳"的第一遍不用读。

### 第一段：一个场景怎么变成几何和结论（约 3.5 小时）

| # | 模块（行数） | 它回答的问题 | 重点函数 | 测试 |
| --- | --- | --- | --- | --- |
| 1 | `examples/plate.py`、`examples/transformation_motion/swing_arm.py` | 场景长什么样 | `build` | — |
| 2 | `kinematics.py`（709） | 关节怎么把零件摆到位 | `validate_scene`：查 id、父子、关节类型、环；`solve`：从驱动值解出每个关节坐标和每个实例的 4×4 矩阵；`sample_motion`：对一串输入逐个求解。约定：世界 = 父 · T(原点) · 运动 · 位姿。只支持开链，一个实例只有一个入关节。 | `tests/test_backend.py` 里带关节的用例 |
| 3 | `backend.py`（773） | 真实几何从哪来、怎么量 | `build_scene`：执行源码、导出 STEP/STL、写清单，带缓存（`compute_cache_key`）；`load_shapes`：从 STEP 读回来再量，不信参数；`measure_scene`：包围盒、体积、距离、干涉；`_intersection_volume` 和 `_occ_common_volume`：干涉体积，布尔失败时抛 `BooleanFailure`，不返回 0。 | `tests/test_backend.py`、`tests/test_boolean_failure.py` |
| 4 | `store.py`（1445） | 版本和证据怎么存、检查何时作废 | `Store.import_scene`：写新版本，用 `_compute_changes` 找出变了什么，用 `_affected_closure` 沿包含和关节关系扩散，把依赖这些对象的旧检查标成失效；`Store.record_check` / `Store.checks`；`Store.restore`；`Store._transaction`（`BEGIN IMMEDIATE`，防并发分叉）。前 340 行是场景校验，可以快读。 | `tests/test_store.py`、`tests/test_store_integrity.py` |
| 5 | `runtime.py`（1229） | 动作怎么把上面三层接起来 | `Runtime.build`、`Runtime.measure`（检查编号带姿态哈希，见 `_measure_check_id`、`_pose_record`）、`Runtime.observe`、`Runtime.motion`、`Runtime.engineering`（工程检查的总分发）、`Runtime.revision`、`Runtime.mode`。`Runtime.upstream` 是转接 agentcad 的，可跳。 | `tests/test_runtime.py`、`tests/test_runtime_evidence.py` |
| 6 | `render.py`（193）、`raster.py`（117） | 灰模图怎么来 | `render.render_scene`、`raster.rasterize`：自带的正交 z-buffer 渲染，不依赖 Blender。 | `tests/test_raster.py` |

### 第二段：工程检查（约 2.5 小时）

每个都是"给清单和一份说明，返回带状态和覆盖范围的结果"。入口都在 `Runtime.engineering`。

| # | 模块（行数） | 查什么 | 重点 | 测试 |
| --- | --- | --- | --- | --- |
| 7 | `pin_fit.py`（202） | 销轴在孔里的真实支承长度 | `review_pin_fit`；`_cylindrical_bands` 直接读 STEP 的圆柱面，不靠参数。 | `tests/test_engineering.py` |
| 8 | `motion_review.py`（388） | 给定一串姿态，零件对的距离和干涉 | `review_motion`：采样检查，结论只对采到的姿态成立。 | `tests/test_motion_review.py` |
| 9 | `trajectory_review.py`（341） | 一段分段线性的驱动路径 | `review_trajectory`；`_requires_split` 决定哪里要加密；`_end_mode_review` 在端点查配合。 | `tests/test_trajectory_review.py` |
| 10 | `swept_clearance.py`（253） | 整段运动的净空，保守证明 | `review_swept_clearance`：区间中点的真实距离减去由 `_speed_bound` 给出的位移上界；`plan_clearance`：在几条候选路线里找能证明的。只有它给的是"证明"，其余都是"采样"。 | `tests/test_swept_clearance.py`、`tests/test_swept_regressions.py` |
| 11 | `modes.py`（371） | 变形前后零件有没有丢、配合对不对 | `validate_modes`、`check_mates`（声明了 `axis_sense` 才查正反，两端端口都有 `ref` 才查绕轴转角）、`check_conservation`（声明了接地件才查每个分量是否接地）。 | `tests/test_modes.py`、`tests/test_conservation.py` |
| 12 | `mobility.py`（122）、`static_load.py`（233）、`axis_fit.py`（82） | 自由度、单关节静载、从标记点拟合转轴 | `review_mobility`、`review_static_load`、`fit_revolute_axis`。 | `tests/test_mobility.py`、`tests/test_static_load.py` |
| 13 | `blender_conservation.py`（512）及 `blender_conservation_worker.py`（126） | Blender 场景里的零件和 CAD 是否还是同一批刚体 | `review_blender_conservation`；worker 在 Blender 里跑，只读网格和位姿。 | `tests/test_blender_conservation.py` |

### 第三段：外观（约 1.5 小时）

| # | 模块（行数） | 做什么 | 重点 | 测试 |
| --- | --- | --- | --- | --- |
| 14 | `reference.py`（1136） | 照片登记、相机拟合、同相机对比 | `reference_action` 的三个动作 `register`、`fit`、`compare`。拟合部分（`_dlt_init` 一带）是数值细节，第一遍可跳。 | `tests/test_reference.py` |
| 15 | `geometry_review.py`（292） | 同一图像坐标系里的轮廓重合度、边界误差、比例表 | `geometry_review` | `tests/test_geometry_review.py` |
| 16 | `geometry_3d.py`（498） | 毫米坐标系里比两套几何；截面；带符号的局部深度 | `geometry_review_3d`；`_section_depth` 是外观验收门新加的深度探针，没给目标值时返回 `not_checked`。 | `tests/test_geometry_3d.py` |
| 17 | `feedback.py`（426）、`refine.py`（228） | 参考 → 修改 → 预览 → 显式复查的闭环 | `feedback_action` 的四个操作 `begin`、`status`、`trial`、`review`；`_review_measurement`：接受时必须带同一候选的量测，缺项或不合格就拒绝，硬放行要留名留理由。`blender_worker.py`（582）、`blender_native_edit.py`（274）在 Blender 里执行，可跳。 | `tests/test_feedback_measurement.py`、`tests/test_feedback_candidate.py`、`tests/test_refine.py` |

### 第四段：入口和周边（约 1.5 小时）

| # | 模块（行数） | 做什么 | 重点 |
| --- | --- | --- | --- |
| 18 | `mcp_server.py`（263） | 把 `Runtime` 的动作暴露成 17 个 MCP 工具 | `build_server`。工具名：project、context、library、build、motion、measure、measure_batch、observe、reference、refine、review_motion、engineering、revision、tasks、mode、trajectory、upstream。最后一个是异步的，转接 agentcad，第一遍可跳。 |
| 19 | `cli.py`（249） | 命令行，子命令和上面基本一一对应，多一个 `workbench` | `build_parser`、`main` |
| 20 | `mechanism_library.py`（470） | 机构库：查、取、验 | `action`。三层：参考链接、已检查资产、原生模板。只有原生模板能 `verify`；参考级返回 `not_checked`。 |
| 21 | `workbench/`（1813 + 页面） | 本机工作台 | 见第 7 节 |
| 22 | `craft_catalog.py`（130）、`topology_score.py`（62） | 资源索引、连接结构打分 | 可跳 |

## 4. 一次调用怎么走

### 4.1 `build`

1. `cli.main` 或 `mcp_server.build_server` 里的 `build` 工具 → `Runtime.build`。
2. `backend.build_scene`：`_load_source` 执行源码拿到场景字典；`compute_cache_key` 用源码和依赖的指纹判断能否复用；
   `_export_shape` 导出每个定义的 STEP 和 STL；`_build_manifest` 写清单，体积、包围盒、几何哈希都从形状实测。
3. `Store.import_scene`：在一个 `BEGIN IMMEDIATE` 事务里写新版本；`_compute_changes` 比较新旧场景；
   `_affected_closure` 扩散；依赖受影响对象的旧检查被置为失效。返回新版本号、变化清单、失效清单。
4. `Runtime.build` 再登记产物和构建状态（`Store.record_artifact`、`Store.record_state`），写一条事件。
5. 产物位置：工作区下的 `.mechanical/`（`Runtime.__init__` 里的 `mech_root`）。

**一条检查怎么变成"过期"**：它记录了自己依赖哪些对象；之后任何一次 `import_scene` 只要动到这些对象或它们的
上下游，这条检查就被标失效。已知例外见第 9 节。

### 4.2 工程检查：`pin_fit` 和 `swept_clearance`

1. `Runtime.engineering(action, spec, project_id)`：校验动作名；取当前版本的清单；为这次运行建目录
   `.mechanical/engineering/<动作>/<运行号>/`；按动作名分发。
2. `pin_fit` → `pin_fit.review_pin_fit`：用 `kinematics.solve` 把关节摆到位，`_cylindrical_bands` 从 STEP 里
   找出销和孔的圆柱面，沿轴线求重叠的支承长度，和要求比较。
3. `swept_clearance` → `swept_clearance.review_swept_clearance`：把路径切成区间；每个区间在中点做一次真实
   B-rep 距离；用 `_speed_bound` 算这个区间里零件最多能移动多远；距离减上界仍为正才算这一段有净空。
   经过传动的运动给不出上界，返回 `not_checked`。
4. 回到 `Runtime.engineering`：把结果连同依赖写成一条检查（`Store.record_check`），写事件。

### 4.3 带量测门的 `feedback` 复查

1. `Runtime.refine(action="feedback", spec)` → `refine.refinement_action` → `feedback.feedback_action`。
2. `begin`：锁定参考图、相机、基线 `.blend`（`lock_file` 记 SHA-256），登记必测指标（`_required_metrics`）。
3. `trial`：对候选做同相机预览，生成对比板（`make_board`）。
4. `review`：`_review_measurement` 核对量测报告是否绑定同一个候选的哈希、必测指标是否齐全且通过。
   通过才能 `accept`；否则拒绝。带名字和理由的放行会被记成 override，量测结论保持原样。
5. 实跑例子：`methods/appearance-gate/run_gate.py`，说明在同目录的 `README.md`。

## 5. 状态与证据

- **四个状态**：`pass`、`fail`、`not_checked`、`error`。
- **结果里要看的字段**：`status`；`coverage`（这次到底查了什么，没查什么）；证据路径；对检查而言还有依赖和是否失效。
- **"结论只和调用方声明的一样强"的地方**（读代码时留意）：
  - `modes.check_mates`：不声明 `axis_sense` 就不查装反；端口不给 `ref` 就不查绕轴转角。
  - `modes.check_conservation`：不声明接地件就不查分量是否接地。
  - `feedback`：必测指标由调用方在 `begin` 时登记，没登记的不会被要求。
  - `geometry_3d` 的深度探针：不给目标值只报数，不判。
- **采样和证明**：只有 `swept_clearance` 是保守证明；`motion_review`、`trajectory_review` 和 demo 里的逐帧检查
  都是采样，结论只对采到的姿态成立。

## 6. 机构库与提案

- 目录：`methods/mechanism-library/catalog.json`，21 个条目，三层（`reference`、`inspected_asset`、
  `native_template`）。每个条目有 `uses` 用途标签，词表共 12 个，写在目录顶部的 `use_tags`。
- 按用途查：`mechanism_library.action("search", {"query": "收纳"})`。查询词等于某个标签时按标签精确匹配，
  否则在标题、摘要、标签里做子串匹配。
- 原生模板的验证：`action("verify", {"id": ..., "case": "all"})`。`all` 要求名义件全过，且每个反例只因它声明的
  原因失败。三个样件在 `methods/mechanism-library/native/`。
- 卡布达 demo 留下的 10 个机构是参考级，状态"demo 级，未做反例"，源码在 `D:/Craft/projects/kabutack-demo3`。
- 提案集：`docs/proposals/2026-11-18-demo3/README.md`，含实施顺序；进度在同目录的 `status.json`。
  目前第 1 步完成；第 2 步深度门可用，照片对比部分未通过。

## 7. 工作台

- 启动：`python -m mechharness workbench`（默认端口 8765），浏览器打开 `http://127.0.0.1:8765/`。只监听本机，只读。
- 页面和各自读的东西：
  - Demo（首页）：每个登记的项目一张卡片，分两样东西：能拖着看的模型，和成片视频。封面取 `export/scene/cover.png`。
  - 观测：左上角选一个项目，看它的模型是怎么做出来的。六个分页：
    - 模型：读场景包（默认 `export/scene`：`scene.json`、`meshes/` 里的 STL、`animation.json` 的逐帧矩阵），
      在浏览器里旋转、播放变形、隐藏零件、拆开看、固定机身看相对运动。显示的是导出那一刻的模型，不是实时几何。
    - 视频：项目里所有视频。`releases/`、`film/`、`output/` 下的算成片，修改时间最新的一段放在最上面；
      参考目录下的算参考视频，其余算过程视频。
    - 过程：按时间排的事实。过程图取自 `notes/`、`preview/`、`previews/`、`renders/`、`evidence/`、`output/`、`candidates/`，
      同一目录里隔 10 分钟以上算新的一组；
      另有检查报告、项目自己的 Git 提交、归档和派出去的任务。
    - 参考图：`references/`（或 `refs/`）下的图片，按子目录分组，顶层的算总览图。
    - 检查：`checks/` 下写明了状态的报告。
    - 交付：`releases/<版本>/`（视频可播、预览图、模型文件路径）。
  - 任务：各登记项目下的 `orders/`。新任务一个目录一条记录（`run.json`、`log.txt`、`order.md`）；早期平铺的文件按事实推断状态。
    选中一条能看到它运行期间那个项目里产生的图、检查和提交，以及参考图、日志、说明、报告、改动。
  - 素材库：机构库目录。上面是 12 种用途的图例，下面按可信程度分三组（原生模板、已检查资产、参考）。
    条目的图和三维视图写在 `catalog.json` 的 `preview` 字段里；没有图的外链条目只显示用途图例。
  - 经验：各提案集里的 `LESSONS.md`，分通用和专用。
  - 提案：提案文档和实施顺序表。
- 派任务：`python -m mechharness workbench dispatch --order 任务单.md --model 模型名 --cd 工作目录`。
  会建运行目录、后台启动 Codex、记录进程号，结束时回写退出码。网页本身只读，不能派任务。
- 把 Blender 文件接进来：`blender -b 模型.blend --python scripts/blend_to_scene.py -- --out 项目/export/scene`。
  只导刚体运动：同一个父物体下的网格并成一个零件，逐帧记父物体的世界矩阵，时间轴标记变成事件，
  渲染关闭的集合导成默认隐藏的一组（比如 CAD 骨架），中途隐藏的零件记下隐藏的帧段。`--skip 名字` 跳过摄影棚地板这类物体。
  有形变（骨架、形态键）的物体只导第一帧的形状，并写进 `scene.json` 的 `warnings`。
- 给素材配图：`python scripts/library_previews.py --scenes --catalog --shoot http://127.0.0.1:8765`。
  `--scenes` 把原生模板和导入的轴承导出成场景包，`--catalog` 写 `preview` 字段，`--shoot` 通过正在运行的工作台逐张截图
  （这一步需要 node 和 Playwright）。
- 代码：`workbench/server.py`（路由和安全头）、`workbench/data.py`（各页面的数据）、`workbench/observe.py`
  （过程时间线、参考图、场景包、缩略图）、`workbench/runs.py`（任务状态）、`workbench/deliverables.py`（归档和媒体）、
  `workbench/dispatch.py`、`workbench/paths.py`（越界检查）。页面在 `workbench/index.html` 和 `workbench/static/`：
  `app.js` 是各页面，`viewer.js` 是不依赖外部库的 WebGL 查看器，`app.css` 是样式。
- 登记项目：`config/workbench.json`。每项是一个目录，或者 `{"path": 目录, "title": 显示名}`。

## 8. 测试地图

| 想确认的行为 | 看哪个测试 |
| --- | --- |
| 建模、量测、缓存 | `tests/test_backend.py` |
| 布尔失败不当成 0 | `tests/test_boolean_failure.py` |
| 版本、并发、恢复、失效 | `tests/test_store.py`、`tests/test_store_integrity.py` |
| 超限姿态不记 pass、证据带姿态 | `tests/test_runtime_evidence.py` |
| 模式、配合、守恒 | `tests/test_modes.py`、`tests/test_conservation.py`、`tests/test_mode_tool.py` |
| 扫掠净空及其回归 | `tests/test_swept_clearance.py`、`tests/test_swept_regressions.py` |
| 机构库反例必须因声明的原因失败 | `tests/test_library_negative_controls.py`、`tests/test_mechanism_library.py` |
| 参考图、几何对比、深度门 | `tests/test_reference.py`、`tests/test_geometry_review.py`、`tests/test_geometry_3d.py`、`tests/test_feedback_measurement.py` |
| MCP 端到端 | `tests/test_mcp.py`、`tests/test_mode_mcp_e2e.py` |
| 工作台 | `tests/test_workbench.py`、`tests/test_workbench_observe.py` |

运行：`D:/Craft/runtime/venv/Scripts/python.exe -m pytest -q`（先设 `OPENBLAS_NUM_THREADS=1`）。
只跑一部分：在后面加文件名或 `-k 关键词`。机器内存紧张时，启动真实 MCP 子进程的那项测试会偶发失败，单独重跑即可。

## 9. 已知缺口

- **闭环机构不支持**：一个实例只能有一个入关节（`kinematics.validate_scene`）。四连杆、剪叉要自己解。
- **传动只有三种**（齿轮、丝杠、曲柄滑块），经过传动的运动 `swept_clearance` 证明不了。
- **没有时间线**：harness 不认识整机翻转、可脱离的零件、贴地。卡布达 demo 是在项目里自己写的。
- **逐帧干涉检查还不在 harness 里**，只在 demo 项目的 `checks/` 下；提案见 `docs/proposals/2026-11-18-demo3/PATH_CHECK.md`。
- **外观**：深度可量；和照片比轮廓、比比例在卡布达超级头上没过（相机拟合误差超限），目前不可信。
- **失效不完整**：`motion` 检查的依赖为空，不会被失效；`restore` 不计算失效。
- **一个刚体多种颜色**：harness 的定义只有一个形状，没有带材质的子件。
- 其余见 `docs/INFRA_ROADMAP.md` 阶段 2、阶段 3。

## 10. 术语表

| 中文 | 代码和文档里的词 | 意思 |
| --- | --- | --- |
| 场景 | scene | `build()` 返回的字典：定义、实例、关系、驱动、状态 |
| 定义 / 实例 | definition / instance | 可复用的形状 / 它在装配里的一次摆放 |
| 关系 | relation | 关节（fixed、revolute、prismatic）和传动 |
| 驱动 | driver | 关节坐标的输入值 |
| 端口 | port | 零件上的命名坐标系，用来对接 |
| 配合 / 模式 / 转换 | mate / mode / transition | 端口间的约束 / 一组生效的配合 / 模式间的切换步骤 |
| 清单 | manifest | 去掉形状对象、加上实测属性的场景 |
| 版本 | revision | 每次导入场景产生的编号 |
| 检查 | check | 一条带状态、结果、依赖的结论 |
| 失效 | invalidated | 检查依赖的对象后来变了 |
| 覆盖范围 | coverage | 这次检查实际查了什么 |
| 证据 | evidence | 检查留下的文件 |
| 反例 | negative control | 故意做错的样件，必须因声明的原因失败 |
| 扫掠净空 | swept clearance | 整段运动的保守净空证明 |
| 守恒 | conservation | 变形前后零件不丢不多、连接成立 |

## 写这份指南时做过和没做过的

- 做过：模块行数、公开函数、MCP 工具名、命令行子命令、工程动作名都是用脚本从源码里取的；全量测试 330 项通过；
  第 4 节三条链路里的函数名逐个对过源码。
- 没做过：没有逐行重读每个模块，各模块的"重点函数"是按调用关系和我做第一阶段整改时的了解选的；阅读时间是估算。
  `blender_worker.py`、`reference.py` 的拟合细节、`craft_catalog.py` 我没有细读。
- 一处更正：MCP 工具是 17 个。我之前在对话里先说过 19 个，后来又说 16 个，两次都错。16 是因为统计脚本漏了
  用 `async def` 定义的 `upstream`；实际启动一个 MCP 会话列出来是 17 个，核对脚本已改成也认异步函数。
