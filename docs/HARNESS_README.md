# JaegerHarness · Mechanical workbench

**先读**：[AGENTS.md](AGENTS.md)（按任务指路）→ [knowhow/](knowhow/README.md)（怎么做才像、哪些坑别踩）→ [cases/](cases/README.md)（特急王车头、流浪地球镜头的成败）。图↔代码工具在 `src/mechharness/vision/`，机构原子件在 [methods/mechanism-library/](methods/mechanism-library/README.md)，旧调研与旧提案在 `archive/`。

Codex 驱动的机械工作台：从可复用零件开始，逐步完成台虎钳、联动机构和复杂传动。项目保留组件树、跨组件关系、运动状态、几何证据和修改历史。当前实现到理想运动学；履带与机械臂是扩展任务。

找 Jaeger、CAD、GameCraft 的源码、实拍、工具、光影算法或案例交付，从 [制作工作目录](docs/CRAFT_WORKSPACE.md) 进入。原版烈车头雕、Fable 两题及 Atlas 的来源和版本分支见 [制作轨迹](docs/CRAFT_TRAJECTORIES.md)。

## 架构与数据

```text
Codex / Claude Code
  ├── mechanical MCP ── Runtime ── SQLite Store
  │                       ├── build123d / OpenCascade → STEP、STL
  │                       ├── 运动副 / 传动 → 世界变换、采样轨迹
  │                       └── 实体测量 / 实际网格 PNG → revision evidence
  └── AgentCAD MCP ── 上游原生 2D 图纸与检查
```

Python `build()` 是设计源；定义与实例分离，`parent_id` 表示包含层级，`relations` 保存跨部件连接和运动关系。SQLite 使用 WAL、事务和 schema version，保存不可变快照、定义版本、状态、检查、任务与产物引用。局部查询只返回当前组件及其边界关系；修改沿共享定义和机械关系传播失效信息。

支持 fixed / revolute / prismatic，以及 gear / screw / slider_crank。长度 mm，关节转角 rad，静态姿态 XYZ degrees。`motion` 的通过表示所采样的理想运动学及限位检查通过；碰撞需要另外调用实体测量。闭环装配、力、接触、电机和控制见升级路线。

## Craft 中的本机入口

回到 [Craft 根目录](../README.md)，执行 `./ops/bootstrap.ps1` 按当前位置恢复环境和 MCP。可运行项目在 `../projects/`，共享资产在 `../assets/`。用 [恢复与验证](../VERIFY.md) 检查工具及具体项目。

## 任务运行

任务级 agent 固定 **gpt-6.1-terra / high / service_tier=default**，使用保存的 ChatGPT 登录。每项最多 1200 秒，独立工作区、单一顺序队列，保存真实模型事件与几何；不会无限重试。

```powershell
# 首个真实闭环
& $py scripts/test_campaign.py run --case part-revision --runs-root D:/cadjeagerbench-runtime/campaigns
# 后续后台队列
& $py scripts/test_campaign.py start --cases vise,slider-crank,compound-drive,track-drive,robot-arm --runs-root D:/cadjeagerbench-runtime/campaigns
& $py scripts/test_campaign.py status --runs-root D:/cadjeagerbench-runtime/campaigns
& $py scripts/test_campaign.py stop --runs-root D:/cadjeagerbench-runtime/campaigns
```

测试任务与检查条件见 [mechanical-v1.json](tasks/mechanical-v1.json)。`stop` 在当前任务结束后停止派发。每项保留源码、STEP、图片、轨迹、DB、调用事件和独立检查。复杂任务按实际已验证项目报告；无法求解或未检查的项目保留对应状态。

## 升级路线

1. 本轮：版本化组件、关系与状态，原生几何，理想运动学，MCP 和局部修改闭环。
2. 组件包与协作：按接口分工，模块提交、复用导入、版本升级与冲突处理。当前 `tasks` 只提供分工记录，执行主体由 Codex 管理。
3. 复杂机械：闭环装配求解、齿轮啮合及运动包络、履带路径与接触。
4. 驱动与控制：电机边界、载荷、摩擦、仿真和反馈。
5. Three.js / Blender 表现，再进入 Jaeger 场景。

设计契约和数据库接口见 [IMPLEMENTATION](docs/IMPLEMENTATION.md)。
