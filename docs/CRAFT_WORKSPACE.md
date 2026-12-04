# Jaeger、CAD 和 GameCraft 工作目录

[资源清单](../catalog/resources.json)是本项目的共用入口。每条记录有稳定 ID、职责、状态、现有位置和相邻入口。源文件仍在各自的项目中，目录只记录这些文件如何接起来。

| 负责什么 | 现在去哪儿 | 验收依据 |
| --- | --- | --- |
| **CAD Harness** 管部件定义、实例、装配关系、接口、姿态、实体与检查 | [mechharness 源码](../src/mechharness) · [实现约定](IMPLEMENTATION.md) · [视觉工具](VISUAL_TOOLS.md) | 原生实体或评估网格、部件对、关节量、修订号和检查覆盖 |
| **JaegerHarness** 管跨部件机械制作与验证流程，把 CAD、Blender、参考素材、动作和交付接起来 | [架构设计](references/jaegerharness-architecture-20261104.md) · [CAD–Blender 复刻流程](VISUAL_RECONSTRUCTION_WORKFLOW.md) | 同一套零件驱动动作，视觉对照和配合检查与实际版本一致；当前执行来自 CAD Harness、Blender 与各案例脚本 |
| **变形机构设计与验收** 管原图量测、机构选型、转轴与支承、动作路径 | [设计与验收](JAEGER_ENGINEERING.md) · [机构库](../methods/mechanism-library/README.md) · Mechanical MCP 的 `engineering` | 正反样件、真实零件对和失败姿态。检查结果绑定 CAD 修订 |
| **GameCraft** 管游戏制作与体验，从动作、地图、角色到声画、状态反馈和实机验收 | 安装的 `procedural-game-craft` 及其 playbooks，用 `game.craft` 查；Atlas 是现行示例，VibeWorldBench 是历史基准 | 用正常控制、真实镜头、运行事件和完整经过检查体验；公开候选时注明运行版本与情景 |
| **工具和算法** 分别管操作入口与可复用实现 | [methods](../methods/README.md) · CAD 使用 Mechanical MCP 和 Blender；游戏使用 Node、渲染器和浏览器检查入口 | 工具记录输入、命令和输出；算法记录依赖、用法及已通过的场景 |
| **素材、Demo 与过程记录** 管照片、模型、示例、发布和生产决策 | `jaeger.ressha-assets`、`jaeger.ressha`、`cad.earbuds`、`game.atlas` · [制作轨迹](CRAFT_TRAJECTORIES.md) | 输入来源、版权或使用范围、模型版本、可运行产物、测试和改动证据各有记录 |

## 当前目录

- [Craft 总入口](../../README.md) 说明主仓库、项目、共享素材、依赖和运行层。
- Atlas 的维护源是 `projects/atlas/game/`，发布号、早期通关和 Fable 候选结果分别放在项目内。
- 红色烈车和耳机各自携带作品、参考与可恢复反馈。原版烈车和 Fable 独立比较分开放置。
- [共享素材包](../../assets/README.md) 包含物理素材、独立样件与验收。GameCraft 固定副本在 `skills/`。

## 光影、素材和声音的实际成熟度

| 条目 | 现状 | 复用入口 |
| --- | --- | --- |
| Atlas 天空、太阳、栅格光影与后处理 | 已接进游戏，天空与地面来自 Saltline 参考的适配。迁移需要同时带 shader 参数、运行环境和关联的渲染步骤 | `game.atlas-sky`、`game.atlas-lighting`，含实际源码和固定镜头对照 |
| 路径追踪与反弹光 | WebGL2/BVH 路径追踪在独立武器样件跑过。West Cargo 的 SH9 栅格反弹是另一项实验，有实测画面对照和首轮开销，未合入游戏 | `game.raytracing`、`game.raster-bounce` |
| 地图表面、材质、机甲和生物 | Atlas 有已接线的项目内源码。素材工厂的可迁移做法和检查已有示例，具体造型、材质及交互仍由游戏维护 | `game.atlas-assets`、`game.procedural-assets` |
| 动作声音 | 事件转试听的接口已跨 Atlas 登乘和 Blender 烈车门复用。音色来自 Atlas 的 PCM 提供方，播放与混音留在各项目 | `shared.action-audio`、`game.atlas-audio` |

新资产或算法升为可复用条目时，在原维护位置留下入口、版本、依赖、输入输出约定、固定样件和一次真实调用的证据。当前目录区分 `reference`（参考）、`prototype`（原型）、`integrated`（已接入）、`reusable`（有复用接口和样件），以及 `candidate`、`baseline`、`released`、`accepted` 等交付状态。路径存在只说明文件可访问，实际通过的检查仍看对应证据。

## MCP 与日常查法

从 Craft 根目录执行 `./ops/bootstrap.ps1`。配置根据当前位置生成。用 `catalog_search` 找条目，用 `catalog_get` 取维护源、版本、证据和包内路径；机械实体与二维图纸分别走 `mechanical` 和 `agentcad`。更多见 [恢复与验证](../../VERIFY.md)。
