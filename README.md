# JaegerHarness

A workbench for coding agents that build mechanical parts and replicate real objects and film shots in code: reusable mechanisms, part trees and relations, motion states, measured geometry, image↔code tools (line tracing, multi-view triangulation, SfM, comparison boards, continuity and grade checks), and the know-how of what worked and what failed.

用于 coding agent 做机械件、按实物和镜头用代码复刻的工作台，包括：

- 可复用机构；
- 件树与关系、动作状态、实测几何；
- 图↔代码工具：描线、多视图三角化、SfM、对比板、连续性和调色检查；
- 成功与失败的经验（`knowhow/`、`cases/`）。

## 致敬与非商用声明 / Tribute and non-commercial notice

本仓库中的复刻案例全部是爱好者的**致敬**和技术研究，**不用于任何商业用途**。涉及的作品：

- 电影《流浪地球 2》的太空电梯镜头；
- 玩具"特急王"（ToQ-Oh）烈车；
- "卡布达"；
- 变形金刚 G1 擎天柱；
- 机甲（Jaeger）题材。

相关作品、角色、名称、外观设计的一切权利归原权利人所有。本仓库只包含我们自己写的代码、规格和说明，不包含原片画面和原玩具照片。如果权利人认为不妥，请联系我们，我们会删除。

All replicas in this repository (the space-elevator shots of *The Wandering Earth 2*, the ToQ-Oh toy trains, Kabutack, G1 Optimus Prime, Jaeger-style mechs) are fan **tributes** made for technical study, **not for any commercial use**. All rights in those works, characters, names and designs belong to their owners. The repository contains only our own code, specs and notes, and no film frames or toy photographs. Rights holders who object can contact us and the material will be removed.

## 许可证 / License

代码、文档和我们自己做的模型以 [MIT](LICENSE) 许可发布。复刻对象本身（上面列出的作品、角色、外观设计）的权利不在此许可范围内，仍归原权利人所有。

Our code, docs and models are released under the [MIT License](LICENSE). The replicated works themselves (the films, toys, characters and designs listed above) are not covered by this license; their rights remain with their owners.

## 入口 / Start here

- `AGENTS.md`：给 agent 的入口，告诉它按任务先读什么。
- `knowhow/`：可以照着做的原则；`cases/`：成功和失败的案例。
- `src/mechharness/`：Mechanical MCP 和图↔代码工具（`vision/`）。
- `methods/mechanism-library/`：机构原子件。
- `showcase/`：两个复刻案例的代码和规格（流浪地球 2 太空电梯镜头、特急王车头与五车合体）。

Harness 原有的中文说明见 `docs/HARNESS_README.md`。
