# JaegerHarness：给 agent 的入口

本仓库为 coding agent 提供做机械件和外观复刻的工具与经验：可复用的零件和机构、件树和关系、动作状态、实测几何、图↔代码转换工具、对照证据和修改历史。宿主 agent（Codex、Claude Code、Gemini 等）负责判断和编辑。这里提供执行工具、方法和案例。

## 开工前按任务读

| 任务 | 先读 |
|---|---|
| 外观复刻、曲面建模（玩具、车头、外壳） | [knowhow/form-first.md](knowhow/form-first.md)、[knowhow/anti-patterns.md](knowhow/anti-patterns.md)、[cases/toq-oh-noses.md](cases/toq-oh-noses.md) |
| 视频镜头复刻、运镜、光影、调色、特效 | [knowhow/film-replication.md](knowhow/film-replication.md)、[cases/shot-replica.md](cases/shot-replica.md) |
| 关节、联动、变形、拆装 | [knowhow/mechanisms.md](knowhow/mechanisms.md)、[docs/JAEGER_ENGINEERING.md](docs/JAEGER_ENGINEERING.md)、[机构库](methods/mechanism-library/README.md) |
| 照片头雕、局部修形 | [docs/VISUAL_RECONSTRUCTION_WORKFLOW.md](docs/VISUAL_RECONSTRUCTION_WORKFLOW.md)、[docs/VISUAL_TOOLS.md](docs/VISUAL_TOOLS.md) |
| 给其他模型派活 | [knowhow/orders.md](knowhow/orders.md) |
| 改 harness 代码 | [docs/READING_GUIDE.md](docs/READING_GUIDE.md)、[docs/IMPLEMENTATION.md](docs/IMPLEMENTATION.md) |

所有任务都先读一遍 [knowhow/README.md](knowhow/README.md) 的三条总规则：

1. 像不像用眼睛判；
2. 用没拟合过的视角和帧检查；
3. 开始反复打补丁就换方法。

## 工具在哪

- **Mechanical MCP**（`src/mechharness/mcp_server.py`）：project、build、motion、measure、observe、review_motion、engineering、mode、trajectory 等工具。
- **图↔代码工具**（`src/mechharness/vision/`）：描线、线分类、照片校正、多视图三角化、SfM、对比板、"一眼"定位信号、固定视角灰模和黑底成品图、工作台场景导出、视频抽帧、连续性检查、调色。用 `python -m mechharness.vision <tool>` 调用，说明见该目录的 README。
- **机构原子件**（`methods/mechanism-library/`）：用 `instantiate` 和 `merge` 放进自己的装配。
- **形体原子件**（`methods/form-library/`，库在 `src/mechharness/form/`）：命名形体曲线、分体截面体、体间交线；附两个圆角棱台嵌合、拉伸加斜切加台阶、镜像孪生三个样件。
- **工作台（Studio）**：`python -m mechharness workbench` → http://127.0.0.1:8765/

## 工作规则

- 用真实的 build123d/OCP 几何和实测值，关节函数要真正驱动几何。不支持或失败的检查，明确返回 `not_checked` 或 `fail`。
- 写死的检查要带反例，证明它会变红。外观指标只用来定位，不作为闸门。
- 启动了服务、写出了文件，不等于任务成功。
- Python 依赖和运行环境在仓库外的 `D:/Craft/runtime`。用配置好的环境，不用 WindowsApps 里的 python。测试前设 `OPENBLAS_NUM_THREADS=1`。生成的工作区、缓存、数据库、原始模型日志不进 Git。
- 跨项目找资源，从 [docs/CRAFT_WORKSPACE.md](docs/CRAFT_WORKSPACE.md) 和 `catalog/resources.json` 开始。项目的候选版本、已接受的局部修改、整合发布，三者分开保存。
- 头雕局部修形：用 `refine feedback/status` 接上保存的会话，在当前已审的资产上做原生 Blender 编辑，不在已接受的局部修改上整体重建。每次试改都要出原图、改前、改后、灰模和深度图，并留下接受或拒绝的记录。没审过的候选不能当下一轮的基线。
- 实现类任务：只改分配给你的文件，不改凭据和全局设置，不删用户数据，不替别人提交。
- `scripts/test_campaign.py` 的评测任务固定使用 gpt-6.1-terra、high reasoning、标准处理（非 Fast）。这条约束只针对 campaign。
