# demo3 回流交付报告

分支 `codex/demo3-feedback`，基于 `340cd4eafc3249b2e5a72b164c046cc0cbd92cf1`。本轮改动留在工作树。

- [提案索引](README.md)串起经验、外观验收、功能视频、查看器和逐帧干涉。
- [机构目录](../../../methods/mechanism-library/catalog.json)新增 10 个参考级条目。[机构库说明](../../../methods/mechanism-library/README.md)记录固定用途词表。[检索测试](../../../tests/test_mechanism_library.py)覆盖 12 个用途、目录完整性和旧版目录。
- [路线图](../../INFRA_ROADMAP.md)增加入口。

## 验收结果

在仓库根目录运行全量测试。

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
& D:/Craft/runtime/venv/Scripts/python.exe -m pytest -q
```

```text
290 passed in 180.30s (0:03:00)
```

原有 276 项，新增 14 项。重叠复验时，MCP 子进程遇到 OpenBLAS 内存分配失败。结束重叠运行后，最终版本串行复跑全部通过。逐个运行 `action("search", {"query": 用途})` 得到下表。21 个条目都带 `uses`，空标签为 0。

| 用途 | 命中数 | 返回的条目 ID |
| --- | ---: | --- |
| 收纳 | 6 | `native.recessed-double-axis`、`reference.g1-inset-dual-axis`、`reference.demo3-hatch-stowed-head`、`reference.demo3-folding-foot-slab`、`reference.demo3-toe-flap`、`reference.demo3-sliding-fist` |
| 翻折 | 10 | `native.captured-hinge`、`native.recessed-double-axis`、`reference.g1-inset-dual-axis`、`reference.boxee-snap-latch`、`reference.joint-schematics`、`reference.demo3-flip-crank`、`reference.demo3-u-channel`、`reference.demo3-hatch-stowed-head`、`reference.demo3-folding-foot-slab`、`reference.demo3-toe-flap` |
| 滑动遮盖 | 1 | `reference.demo3-sliding-band` |
| 关节换位 | 1 | `reference.demo3-flip-crank` |
| 单向限位 | 1 | `reference.demo3-u-channel` |
| 可拆 | 2 | `native.reversible-dock`、`reference.demo3-removable-helmet` |
| 两轴关节 | 3 | `native.recessed-double-axis`、`reference.g1-inset-dual-axis`、`reference.demo3-cap-clevis` |
| 末端切换 | 4 | `reference.demo3-roll-sleeve`、`reference.demo3-folding-foot-slab`、`reference.demo3-toe-flap`、`reference.demo3-sliding-fist` |
| 直线导向 | 5 | `native.reversible-dock`、`freecad.lm8uu`、`reference.bosl2-dovetail`、`reference.demo3-sliding-band`、`reference.demo3-sliding-fist` |
| 同步联动 | 2 | `reference.bosl2-gears`、`reference.fourbar-pmks` |
| 轴向止脱 | 5 | `native.captured-hinge`、`native.recessed-double-axis`、`native.reversible-dock`、`reference.boxee-snap-latch`、`reference.twisty-snap-rotation` |
| 轴向旋转 | 2 | `reference.twisty-snap-rotation`、`reference.demo3-roll-sleeve` |

检查了 9 份文档的 108 处本地链接，共 50 个不同目标。全部存在。另核实既有路线图中的 13 处本地入口及资料位置、目录中的 10 个本地资产、7 个 demo3 来源文件及 20 处函数引用。场景包读到了 34 个刚体、108 个网格引用、2503 帧。逐帧矩阵长度和网格路径均已核对。

## 已有证据的范围

- 外观、逐帧检查、查看器和视频在本轮形成提案。工具能力按实现代码核对。阈值仍待在目标件上试跑。
- demo3 源材料只读。量测来自现有记录。限位表与量测在目录中分字段保存。未重跑 demo3 的实体和视频验收。
- 最终干涉日志到约 38 秒都没有命中，三个分片均无最终 JSON。导出还有重播映射，旧检查跳过了脱离的头盔。完整的显示帧覆盖仍缺证据。 [最终分片 0](<D:/Craft/projects/kabutack-demo3/checks/path_final_s0.log>) · [最终分片 1](<D:/Craft/projects/kabutack-demo3/checks/path_final_s1.log>) · [最终分片 2](<D:/Craft/projects/kabutack-demo3/checks/path_final_s2.log>)

## 请所有者定的事

1. 外观首例是否用超级头？可用的深度基准是什么，例如实物尺寸、可定标侧视或扫描。
2. 首条逐帧验证是否截取开舱和翻头？如果还要覆盖摘盔，需要明确脱离件与哪些物体继续配对。
3. 哪个 demo3 条目优先做原生样件？选中后再定名义尺寸、装入步骤和对应反例。
