# 插舌和闸锁

装配与校验配方已移入机构库 [`methods/mechanism-library/native/reversible_dock/`](../../methods/mechanism-library/native/reversible_dock/)，让复制到别处的机构库自带全部文件。本目录的 `verify.py` 只是按文件路径加载该配方的兼容入口。

原生实体由固定导座、有通槽的插舌和独立闸锁组成。导座限制插舌姿态，插舌沿 X 轴进入。闸锁沿 Z 轴抬起让路，插舌对齐后下落穿过通槽，沿 X 向拔出会被闸锁挡住。装配与拆卸都用同一组零件和关节路径。

```powershell
& 'D:/Craft/runtime/venv/Scripts/python.exe' examples/reversible_dock/verify.py --output D:/Craft/runtime/verification/reversible-dock
```

`--case` 可重复传入，只跑 `nominal` 或某个反例（`premature_insertion`、`partly_seated_gate_closure`、`off_seat_datum`、`locked_withdrawal_probe`）。每个反例必须按声明原因失败才算符合预期：三条扫掠反例要求所有碰撞见证都是插舌与闸锁的正体积干涉，`off_seat_datum` 要求恰好三个座位基准因位置误差失败且运动学无异常。别的原因导致的失败（其他零件对、关节限位、未证明区间）记为不符合预期。

下闸后的三个非共线基准验证插舌端态。报告在下闸接合和抬闸释放时记录命令状态与真实零件姿态。三对实体的正向和反向扫掠均进入保守间隙检查。装配路径最低的已证明间隙下界为 0.10624 mm，抽出后插舌离开导座 2 mm。

闸锁未抬起就插入，两个端态都不相交，但中途在 0.75 秒产生 30 mm³ 干涉。插舌少入 1 mm 时关闸产生 12 mm³ 干涉，校验也拒绝当时的座位基准。锁态往外试拔 1 mm 同样相交 12 mm³，抬闸后该段顺利通过。

此样件验证固定姿态的直线装拆、名义尺寸和声明抽拔方向的刚性阻挡。闸锁由显式驱动保持，未验证手动弹簧、自锁、侧向取出、力、寿命与制造。模式事件记录在同一开放运动树的特定命令时刻。
