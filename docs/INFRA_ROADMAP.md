# Harness 基础设施整改路线

更新：2026-11-18。来源是四份只读审计：核心层、工程检查、机构库与样例、文档与运维。审计时用到的复现脚本放在当次会话的 scratchpad 里。

目标：在做原子机构之前，先让 harness 满足两条要求。第一，凡是报告 pass 的，都确实验证过它声称的内容。第二，结构足够有序，原子机构可以按统一契约逐件加进来，并被更大的作品复用。推进顺序与作品阶梯一致：原子 → 组合 → 联动 → 变形。

## 阶段 1：消除虚假通过（2026-11-18 完成）

每项修复都配一个修复前失败、修复后通过的回归测试。验收结果：全量测试 276 项通过（原 233 项，新增 43 项回归测试）。用和 11-17 相同的输入重跑 `methods/verify_jaeger_engineering.py`，42 项结论的状态和预期值与修复前完全一致（`runtime/verification/jaeger-engineering/phase1-20261118`）。

遗留问题：
- 刚性配合只有声明了 `axis_sense` 才检查正反方向；两端端口都声明了 `ref`，才检查绕轴转角。三个原生样件和摆臂已经声明了方向（每个都实测过：一个方向通过，反方向失败），新样件应该一开始就声明。
- 零件守恒只有场景里有实例声明了 `"ground": true`，才检查每个分量是否接地；没声明时，覆盖范围里会写明未查。
- motion 检查的依赖列表为空，不会被失效。restore 不计算失效。
- 本次修复之前用 restore 恢复出的版本没有 build state，对它调用 motion 或 observe 会报错，需要重新 build。

| 问题 | 位置 | 处理 |
| --- | --- | --- |
| 零件守恒的完整性判断恒为真；两件一起脱落不报 | `modes.py` check_conservation | 每个连通分量必须含接地根件，`parent_id` 也算连接 |
| 刚性配合不查方向和绕轴转角；无配合的模式判 pass | `modes.py` check_mates | 刚性配合比较有符号轴向；端口声明参考方向时比较转角，否则在覆盖范围里写明未查；空模式判 not_checked |
| 有配合却没给 mode 时，mobility 忽略配合 | `mobility.py` | 判 not_checked；秩容差改为相对值 |
| Blender 守恒不约束根件位姿，可以瞬移 | `blender_conservation.py` | 默认限制相邻帧步长；没有位姿约束的零件不计入已验证 |
| 关节超限被夹紧后照样测量并记 pass | `runtime.py` measure / observe | 有 issues 不得 pass；error 时 ok 为 false |
| 证据不绑定姿态，后测覆盖先测 | `runtime.py`、`store.py` | check 和产物记录驱动值，id 含姿态哈希 |
| expected_revision 守卫有竞态；建库迁移并发失败 | `store.py` | BEGIN IMMEDIATE、条件更新、幂等迁移 |
| restore 后没有 build state，后续调用落到伪造目录 | `runtime.py` | restore 继承 build state，或缺失时明确报错 |
| mates、modes、drivers 等改动不触发失效 | `store.py` | 纳入变化检测，包含关系双向传播 |
| swept_clearance 缺驱动值崩溃；嵌入实体被证明为有净空；无关传动导致整体 not_checked | `swept_clearance.py` | 缺省补 0；包围盒重叠就算交体积；只拒绝真正相关的传动 |
| plan_clearance 全部路线失败仍报 not_checked | `swept_clearance.py` | 全部合法路线都失败时报 fail |
| 闸舌样件忽略 case；路径基准不一致；反例只看状态不看原因；样件模块重名 | `mechanism_library.py`、`native/*`、`examples/reversible_dock` | 统一 case 语义和结果结构；反例必须以声明的原因失败；按唯一模块名加载 |
| 测试需要手动设置线程数 | `tests/conftest.py` | 已加：测试自动限制 OpenBLAS 和 OMP 线程 |
| 测试用 MCP 配置没有线程限制 | `scripts/configure_clients.py` | 已加 |

## 阶段 2：统一结构

1. **统一结果信封**：所有检查返回 `{ok, status, coverage, evidence_path, inputs_hash}`，`status ∈ {pass, fail, not_checked, error}`。证据字段名、覆盖范围格式统一，重复的工具函数合并到一个模块（数值校验、交体积、刚体矩阵、并查集）。
2. **证据可查**：增加列出 checks、states、artifacts 的工具；文件型检查记录输入文件哈希；证据目录统一命名为 `<check>/<时间>-<sha7>/`，并维护一份索引。
3. **原子机构条目契约**（2026-12-04 完成）：`native/<slug>/` 下放 `entry.py`（参数表、`build_parts(prefix, **params)`、安装端口、对外接口）、`checks.py`（名义检查和带预期失败原因的反例）、`README.md`。harness 用一个通用的 `verify` 处理所有条目，替代现在按 id 写死的分支。三个原生件（`captured_hinge`、`recessed_double_axis`、`reversible_dock`）已全部迁移。
4. **子装配复用**（2026-12-04 完成）：`instantiate(id, prefix, params, at_port)` 和 `merge`，支持 id 命名空间、按端口放置；库文件（`entry.py`、`checks.py`）计入缓存指纹和源码快照。验收通过：`examples/two_hinges/build.py` 放入两个不同前缀、不同位置与轴向的铰链，两套 `pin_fit` 和 `trajectory` 全部通过，同前缀 `merge` 正确报 id 冲突。
5. **文档收拢**：重写当前契约文档并补全工具清单；AGENTS.md 只保留现行范围和必读清单，并写明模型约束只针对 campaign；过期文档移入 `docs/archive/`；清理旧路径。
6. **仓库卫生**：加 `.gitattributes` 并单独提交一次换行符归一化；生成的 MCP 配置移出版本库；建立 main 分支；把原仓库里两个未迁移分支（共 7 个提交）取回。

## 阶段 3：阶梯能力

1. **闭环**：把拓扑和求解拆开。build 接受闭环，增加闭环求解（先做四连杆和曲柄滑块的解析解），区分主动关节和被动关节，给出自由度诊断。swept 和 trajectory 在区间中点检查闭环残差，超差判 not_checked。
2. **分段动作和有意接触**：动作按 mode 分段，零件对可以声明按时间窗生效的允许接触（比如锁舌啮合），并在分段点检查配合。
3. **传动**：齿轮、丝杠这类线性传动给出位移上界，让 swept 可以证明；传动比和齿数、模数交叉核对；支持齿轮齿条。
4. **交接**：按 mode 切换零件的父节点，Blender 守恒支持声明交接时间窗。

## 验收方式

- 每个阶段结束都跑全量测试，并重跑 `methods/verify_jaeger_engineering.py`，确认原有的正例和反例结论不变；有变化的逐条说明原因。
- 阶段 1 修复后，原来判 pass 的结果里，可能有一部分会变成 fail 或 not_checked。这是在纠正以前的虚假通过，逐条记录，不回退。

## demo3 回流

[提案索引](proposals/2026-11-18-demo3/README.md)给出实施顺序和验收条件。外观验收接条目契约，逐帧干涉接结果信封与证据索引。查看器和功能演示共用场景与检查证据。demo3 机构来源已可[按用途检索](../methods/mechanism-library/README.md#按用途找机构)。
