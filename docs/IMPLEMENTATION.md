# Mechanical harness v1：执行架构与交付

2026-11-04。用户授权从设计进入实现；主控负责架构/集成，代码委派给配置好的 Claude Code / DeepSeek，任务级测试固定 GPT-6.1 Terra、high、非 Fast。

## 当前目标

打通：Codex → MCP → 部件树/关系/状态/库 → 原生 3D 代码 → 实际几何/运动/图片 → 局部修改与版本。

首批对象为参数化零件、台虎钳、滑块曲柄联动、复杂传动，扩展任务为履带与机械臂。Jaeger 不进入本轮实现验收。

上轮方案优先检查 FreeCAD。实际本机未发现 FreeCAD，C 盘只余约 4.4 GB，D 盘余约 43 GB。本轮先将独立 Python/CAD 环境放 D 盘，以 build123d/OpenCascade 完成真实实体建模与测量；运动层明确支持有限的理想运动副与传动，后续可接 FreeCAD 原生装配求解。避免为第一轮额外搭 GUI/转发链。AgentCAD 保留为上游 MCP，实接其图纸/检查/导出能力；我们的 3D 工具与状态独立提供。

## 架构

```text
Codex（设计、编辑原生 Python，执行 hint workflow）
  ├─ AgentCAD MCP（真实上游，发现/图纸/验证/导出）
  └─ mechanical MCP（本项目，紧凑领域接口）
       ├─ Store：SQLite / JSON manifest / revisions
       ├─ Library：定义版本与实例、端口、参数、产物
       ├─ Backend：build123d 原生 shape → STEP/STL + tessellation
       ├─ Kinematics：joint/gear/screw/slider-crank → 实际变换轨迹
       ├─ Measure：几何距离/布尔交/尺寸 + 轨迹残差
       └─ Observe：真实 mesh 的多视图与动作帧
```

源码是可编辑定义；SQLite 保存版本化索引、关系、状态、证据及任务分工，不另存一份需要人工同步的几何程序。定义 id、定义版本、实例 id、label/path 分开；包含树与跨分支机械关系分开。变更影响沿关系/依赖传播，闭环依赖不简单按树下游处理。

## 实现模块与所有权

- Worker A（Claude Code，现有 DeepSeek 配置）：`src/mechharness/store.py`、`tests/test_store.py`。实现下面固定 Store 契约。
- Worker B（Claude Code，现有 DeepSeek 配置）：`src/mechharness/backend.py`、`src/mechharness/kinematics.py`、`src/mechharness/render.py`、`tests/test_backend.py`、`examples/`。实现原生几何、关节/传动和实际测量。
- 主控负责契约、环境、MCP/CLI 集成及测试调度的设计；集成代码继续委派给 worker。worker 不提交 Git、不改其他 worker 文件，完成后由主控集成提交。

运行环境、upstream 和评估产物不进 Git；源码、任务、配置模板、证据摘要和设计进 Git。

## Scene 构建契约

agent 在自己的项目中写 Python 文件并定义 `build()`。它返回 dict：

```python
{
  "definitions": [
    {"id": "plate", "name": "base plate", "shape": native_build123d_shape,
     "parameters": {"width": 80},
     "ports": {"mount": {"position": [0,0,0], "axis": [0,0,1]}}}
  ],
  "instances": [
    {"id": "base", "definition_id": "plate", "parent_id": None,
     "pose": {"position": [0,0,0], "rotation": [0,0,0]}}
  ],
  "relations": [],
  "drivers": {},
  "states": {}
}
```

长度 mm，关节坐标角度 rad；为了方便 CAD 创建，静态 `pose.rotation` 使用 XYZ degrees 并在 schema 中明确。运动输出统一 4x4 世界矩阵、时间 s，并标注单位与坐标轴。primitive/world axis 是右手坐标。缺少/歧义引用、树环、unsupported relation、依赖未解算明确报错，不能静默忽略。

定义 shape 在生成后导出。写入 Store 的 scene 为 JSON 可序列化 manifest（移除 shape，加入实际 volume、bounds、geometry hash、STEP/STL 路径），引用稳定 id。一个定义可有多个实例。

关系最小 schema：

```python
# parent 必须是已有实例；无关节的根实例通过自己的 pose 放在 world。
{"id":"hinge", "type":"revolute", "parent":"base", "child":"door",
 "origin":[0,0,0], "axis":[0,0,1], "limits":[0,1.57]}
{"id":"slide", "type":"prismatic", "parent":"base", "child":"jaw",
 "origin":[0,0,0], "axis":[1,0,0], "limits":[0,40]}
{"id":"ratio", "type":"gear", "input":"j1", "output":"j2", "ratio":-0.5, "phase":0}
{"id":"feed", "type":"screw", "input":"spin", "output":"slide", "lead":4}
{"id":"link", "type":"slider_crank", "input":"spin", "output":"slide", "radius":10, "rod_length":35}
```

fixed/revolute/prismatic 先建立变换树；gear/screw/slider_crank 在关节坐标间传播。`drivers={joint_id: q}` 给输入，禁止对同一输出重复冲突驱动。gear 输出 `ratio*q+phase`；screw 输出 `lead*q/(2*pi)`；slider_crank 输出 `r*cos(q)+sqrt(l*l-r*r*sin(q)**2)`，输出是相对 parent origin 的绝对行程坐标。需要偏移时明确用 origin/offset，文档示例一致。关节 limits 作用于最终 q。未约束实例采用自己的 pose；child pose 是相对 joint 输出 frame 的 offset。世界变换为 parent * T(origin) * motion_about_parent_axis(axis,q) * child_pose；q=0 时 axis 不额外旋转子件。静态姿态与关节运动只有这一条组合路径。

## Store 固定 Python 契约

`Store(root: str|Path)`，DB 在 root 下；所有返回值 JSON 可序列化。实例/关系 id 在 project 内唯一。

- `create_project(name, project_id=None) -> dict`：含 id、name、current_revision。
- `projects() -> list[dict]`；`get_project(project_id) -> dict`。
- `import_scene(project_id, scene, source_hash='', message='', expected_revision=None) -> dict`：检查 JSON scene，事务写入 definitions/instances/relations/states；创建不可变 revision。返回 revision、changed、invalidated。
- `scene(project_id, revision=None) -> dict`：返回 revision snapshot。
- `context(project_id, scope_id=None, depth=1, limit=20) -> dict`：局部 tree、boundary relations、parameters/ports、state、相关 check；明确 truncation，不灌全量 scene。
- `library(project_id=None, query='', limit=20) -> list[dict]`：可复用 definition 与来源/版本。
- `diff(project_id, before, after=None) -> dict`：对象与关系级差分。
- `restore(project_id, revision, expected_revision=None) -> dict`：产生新的恢复 revision，保留历史。
- `record_artifact(project_id, revision, kind, path, metadata=None) -> dict`。
- `record_check(project_id, revision, check_id, status, result, dependencies=None) -> dict`：status pass/fail/error/not_checked，绑定 revision。
- `checks(project_id, revision=None) -> list[dict]`。
- `record_state(project_id, revision, name, payload) -> dict`；`states(project_id, revision=None) -> list[dict]`。
- `put_task(project_id, task_id, payload) -> dict`；`tasks(project_id) -> list[dict]`：模块任务范围、接口、状态与版本。

schema 用 `PRAGMA user_version` 迁移，外键开启，WAL、短连接或显式 transaction。定义参数/端口/几何改变以及 relation 改变时，用包含关系+机械关系+共享定义找到影响闭包；检查和 evidence 不能跨已失效依赖自动声明 pass。允许机械 relation 的环，运动执行器对不支持的闭环另给明确诊断。

## Backend 固定 Python 契约

- `build_scene(source_path, output_dir) -> dict`：真正调用 build()，导出每个定义 STEP/STL、manifest.json、assembly.step；返回 JSON manifest。参数 geometry 保存可定位的文件路径；原文件 hash+build123d/OCP 版本进 cache key。
- `load_shapes(manifest) -> dict[definition_id, native_shape]`：从实际 STEP 读取。
- `evaluate(manifest, drivers=None) -> dict`：kinematics，返回 coordinates、transforms、issues；错误不会变成正确静态 scene。
- `sample_motion(manifest, inputs: list[dict]) -> list[dict]`：每项输入含 t 与 drivers，输出 poses/coordinates/limit issues。
- `measure_scene(manifest, query:dict, drivers=None) -> dict`：types 至少 bounds/volume/distance/interference；distance/interference 使用实际已变换的 shape，返回部件、距离/交体积与状态。
- `render_scene(manifest, output_path, drivers=None, view='iso', highlight=None) -> dict`：从实际 geometry tessellation 作 headless PNG，不能画符号示意替代生成的 geometry。

几何缓存可由 build_scene 自管理。原生 shape 的实际测量和串行化/重读是验收关键，不能仅测生成参数。

## MCP 与升级

mechanical MCP 常驻小工具：project、context、library、build、motion、measure、observe、revision、tasks、upstream。observe 返回原生 MCP Image；长轨迹/完整表通过文件引用+局部查询。

AgentCAD 用真实 stdio MCP initialize/list/call；优先 discovery profile，连接结果在诊断与任务记录中可查。宿主也可同时挂两个 server，不把 AgentCAD 2D 当 3D 求解器。

升级路线：v1 部件/关系/状态/证据/修改；v2 模块包导入导出和多 agent 接口提交；v3 闭环/更复杂传动与运动包络；v4 电机载荷/接触及仿真；v5 Three.js/Blender 表现。SQLite migration 和公开 schema 随版本升级。

## 验收与任务调度

确定性单元/集成检查验证代码；真实 agent 任务全部使用 `gpt-6.1-terra`、`model_reasoning_effort=high`，禁用 fast/priority，记录实际 CLI 请求与执行事件。主控先看最小任务的工具、生成、测量、修订是否发生，再启动同一 scheduler 的后续任务；无第二层守护或无限重试。

按从零件、虎钳、滑块曲柄到复杂齿轮传动、履带、机械臂设计分级任务。agent 获得 MCP、generic schema 示例和拆解/复用/组装/查询/观察/修改的 hint；不给该任务的完整现成解。每个任务独立 workspace，保存源码、STEP、PNG、轨迹、检查和模型事件。模型不编辑 harness/评估器；改动这些文件将该次标为基础设施修复，不能算任务能力通过。
