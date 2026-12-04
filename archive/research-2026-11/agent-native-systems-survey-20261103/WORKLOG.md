# 工作记录

2026-11-03。本轮回答 AgentCAD 的研究 novelty，并调研 AI-native OS、agent 接口、运行时、harness 与产业对接。

## 执行与证据

- 复用已有 AgentCAD 固定源码审计，重读作者 benchmarks 的口径和正负结果。
- 阅读/核查 ACI、API-first 应用、AgentOS、声明式 OS 接口、持久状态和近期 harness 训练/优化工作；以正式 proceedings、出版方页面和官方文档作为正文来源。
- 补查最近半年公开工作：Harness-1、Self-Harness、RHO 修订与发表、HarnessDev、Harness-Zero、OpenClaw-RL 修订，以及 10 月理论/综述工作。
- 发现并核实 DMI 的 EuroSys 2026 正式接收，AgenticOS 在 ASPLOS 与 SOSP 2026 的两次 workshop。
- 未部署或复现这些系统，没有把作者成绩当成本项目结果。没有联系作者、设计伙伴或提交外部 PR。

## 发表口径

主会、Findings、期刊、workshop 和预印本分开记录，详见 SOURCES.md。UFO² 的 TMLR 2026 状态使用作者机构发表页；DMI 使用会议正式接收目录；RHO 使用 ACL Anthology 正式页面；AgentGym-RL 使用正式版论文内容与预印本交叉定位。旧匿名稿或二手聚合页未被当作正式接收依据。

本轮未找到 lizaixi01/AgentCAD 对应正式论文或接收记录，报告仅陈述检索结果。

## 成稿审阅

按已有授权通过配置好的 DeepSeek 接口，对实际 REPORT.md 做了一次有界的文字审阅，实际模型为 deepseek-v4-pro。原文在 review.md，usage 和范围在 review-metadata.json。审阅者没有浏览/运行工具，其意见用于检查论证与表达，不作为发表状态或技术机制的证据。

采纳：给出更明确的 AgentCAD 当前 novelty 判断；把收益机制标为待建立的研究主张；明确先做可交付工作链，再做研究对照；标明 AgentFS Beta。

未采纳：压缩掉 OS 方向调研。用户明确要求调研该方向，保留分层综述，同时将实际实施收回既有机械工作链。审阅者对 RHO/AgentGym-RL 状态的条件性质疑已由一次资料解决，不额外降低已核实状态或反复添加免责声明。

novelty-check 技能指定的 Codex MCP 当前不可用，未执行指定 GPT-5.4 MCP 交叉核查。没有将本次文字审阅称为该项检查。

## 交付

- REPORT.md：判断、先例、业界实现及项目落点。
- SOURCES.md：来源与发表状态记录。
- 项目 README 增加入口，原有 VISION 和工程实施范围保持沿用。
- 本地链接、Markdown 文件编码和辅助脚本语法检查记录在 verification.json。
