# 本轮工作记录

2026-11-03。任务范围为成熟实现调研、GameCraft 方法迁移与落地计划。没有安装 CAD、修改用户已有模型、启动训练或运行机械 demo。

## 交付

- `../../VISION.md`：用户主线、作品范围与长期目标。
- `REPORT.md`：成熟组件、推荐路线、工作机制、bench/method/post-training 的衔接。
- `DEMO_PLAN.md`：从真实最小闭环到台虎钳、传动、腕甲和 Jaeger 的实施任务与验收。
- `TOOL_WORKFLOW.md`：拟定的源/产物关系、身份、状态、缓存、MCP 和多 agent 协议。
- `sources/`、`mature-source-manifest.json`：本轮新增六个上游项目的固定源码快照。
- `claude-consultation.md`、`deepseek-consultation.md`：按用户要求调用的咨询结果；相邻 metadata 保存实际模型与 usage。

## 已复用的调查

直接沿用 `../cad-harness-audit-20261103/` 的四套 harness 固定版本与阅读记录，重点重读测量、装配与修改协议相关部分。没有重新下载或全面审计四个仓库。

GameCraft 阅读范围：`SKILL.md`，`playbooks/trajectory.md`、`character-animation.md`，以及 `experience-qa.md` 中生产判断、外部观察、证据与迭代部分。迁移的是制作方法与可执行观察要求，未修改该 skill。

## 新增源码与关键发现

| 上游 | 固定 revision | 本轮查到的机制 |
|---|---|---|
| FreeCAD/FreeCAD | `219c9931212e48ffe12326d531c237857d80c62e` | 原生装配 solve，RackPinion/Screw/Gears/Belt 对接 Ondsel；Simulation/Motion 在 CommandCreateSimulation 中定义 |
| neka-nat/freecad-mcp | `8babe9927ce8e6e8fe7dd6ae2ffa2c93776e845a` | 现成执行桥、可选截图、零件库、async 和独立 headless 执行入口 |
| JakobThiessen/FreeCad_MCP_Server | `f1ca258fb1aa4cc60add294cf3b1090157073097` | 真实 Assembly/App::Link/Joint，五类结构化 joint，求解状态、限位与实体距离/布尔干涉 |
| seansackowitz/mcp-freecad | `685341437f26f2a62e0122cdb893d09ae30b5034` | 紧凑响应、显式截图、参数/表达式与代码出口；要求 GUI/Qt event loop |
| gumyr/bd_warehouse | `c88b9a4ac5d6b3c7365ec2910e3b5575596ee38e` | 参数化零件库；源码含 spur/helical/rack/worm/bevel/miter 等齿轮类 |
| looooo/freecad.gears | `83ec154b1925347622b61812f75d2ed51e956b9f` | 参数化齿轮及部分 master/slave 连接计算，不只提供静态齿形 |

FreeCAD 主分支快照作为源码机制依据；实施时另锁实际安装 release 并跑 preflight。文档镜像 FreeCAD/FreeCAD-documentation 已归档于 2026-04-01，本轮结合官方教程与当前源码核对能力，不将镜像当最新 API 保证。

其他一次资料阅读：build123d assemblies/joints、CadQuery assemblies、FreeCAD Parts Library/Fasteners、MCP tools/resources、SDFormat frames、FCL、Chrono gear 示例、MuJoCo actuator/equality、Blender Child Of、USD instancing、Articulate-Anything 官方仓库。报告给相应直接链接，未运行这些库。

## 模型咨询与取舍

用户已明确允许调用配置好的 Claude Code + DeepSeek，本轮完成：

1. Claude Code 只读查看本地 skill、固定源码与少量在线资料，输出实现建议。CLI 使用现有配置，metadata 显示实际推理后端为 **deepseek-v4-pro**。因此它是 Claude Code 执行环境下的源码咨询，不是 Claude 模型评审。
2. DeepSeek API 使用当前环境配置，`/models` 确认可用模型，实际响应为 **deepseek-v4-pro**。该次只收到任务 brief 和前四套源码调查，输出工程建议，没有执行 CAD 或观察图像。

两次咨询不能作为跨模型一致意见。最终方案由主执行者结合新增源码选择。

采纳：定义/实例分开，稳定 ID，关系与包含分开，局部上下文，图像实际反馈，完整动作检查，版本绑定，台虎钳→腕甲的递进作品。

调整：

- 两份意见都倾向 build123d 主线、FreeCAD oracle。随后找到已具备原生执行和装配桥的实现，最终选 FreeCAD 原生路线先 preflight，减少首版自写运动学与双后端适配。
- 缓存失效从“树下游”扩展到构建依赖、机械关系与共享定义的影响范围。
- 语义路径不充当永久身份；稳定 ID 与路径/label 分开。
- 几何源码是可编辑定义，几何文件/关系索引是产物；避免把同一关系维护成两个可编辑真值。
- 连续碰撞与采样检查分开记录，接合事件检查世界位姿连续性。

CLI 源码咨询经过 21 个回合，含较多文件和缓存输入；直接 API 咨询上下文更紧凑。后续沿用本次固定证据，使用定点检查或短稿审阅，减少重复全文调查。实际 usage 原样保存在 metadata。

## 成稿审阅与交付检查

实际将 REPORT、DEMO_PLAN、TOOL_WORKFLOW 三份稿件交给 DeepSeek 做一次内容与工程审阅，结果保存在 [draft-review.md](draft-review.md)。首次调用没有返回最终正文，未作为审阅意见；随后关闭 thinking，以有界的输出预算取得完整意见。没有追加多轮审阅。

据意见补充了 P0 的单位/方向契约、GUI/取图起跑检查、执行与机械验收证据分组、context/library 边界，以及失效检查去重与新碰撞候选的发现。审阅建议先探测 headless，结合当前主路线改为先验证实际选用的原生进程；缓存建议也保留了新包络引入新部件对的处理。

最终检查覆盖本项目六份文档的本地链接、新增六个上游仓库中 19 份源码的字节数/哈希和三个辅助脚本的语法。结果见 [verification.json](verification.json)，均通过。该检查仅对应研究资料完整性。

## 证据层级与下一步

已经确认的是文档和源码中的接口、调用与实现机制。当前关于 FreeCAD 路线的推荐尚待目标机器上的原生装配/驱动/测量闭环验证，P0 明确了该验证的输入、行为与判据。

尚未实施：CAD 部署、MCP 注册、harness runtime、零件缓存服务、台虎钳/腕甲生成、真实动作测量、bench 对照和训练。

下一轮从 P0 开始，先验证选定执行路线；把第一轮的实际 API、状态和反馈写回这里及 demo 记录，再推进 P1/P2。
