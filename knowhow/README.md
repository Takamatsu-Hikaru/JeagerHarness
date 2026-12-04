# Knowhow：做之前先读

这里放能直接照着做的原则，每条都来自真实做成或做砸的案例（见 [cases/](../cases/)）。工具清单见 `src/mechharness/vision/README.md` 和 [VISUAL_TOOLS](../docs/VISUAL_TOOLS.md)，可复用件见 [机构库](../methods/mechanism-library/README.md)。

**总的看法（用户提出）**：visual coding、real2sim、建模的各种 knowhow，说到底是同一件事：**代码和画面之间的转换**。图→代码：从照片和视频里读出结构，比如件树、刻线、相机、比例。代码→图：把模型渲回画面。两边再放在一起对照。做得好的轮次，结构是从图里读出来的，再用没参与拟合的视角检查。做砸的轮次，是把图直接编码进代码（逐点拟合、把物体钉在屏幕坐标上），而且只在拟合用过的那几张图上检查自己。

| 文件 | 什么时候读 |
|---|---|
| [form-first.md](form-first.md) | 任何外观复刻、曲面建模（玩具、车头、机甲外壳）开工前 |
| [anti-patterns.md](anti-patterns.md) | 开工前读一遍。做的过程中发现自己在打补丁、在报数字的时候再读 |
| [film-replication.md](film-replication.md) | 复刻视频镜头、做运镜、光影、调色、特效 |
| [mechanisms.md](mechanisms.md) | 做关节、联动、变形、拆装 |
| [orders.md](orders.md) | 把活派给 GPT/Codex、Gemini、DeepSeek 等执行模型时 |

三条贯穿全部的规则：

1. **像不像用眼睛判。** 数字只用来定位哪里不像，不用来宣布通过。用户说不像，就是不像。
2. **用没拟合过的视角和帧来检查。** 只在拟合用的那几张图上对得上，就是过拟合。换一个视角、换一帧、让它动起来，问题就会暴露。
3. **开始反复打补丁、测试一直 pass 但看着仍然不对，说明方法错了。** 停下来换方法，不要继续调参数。
