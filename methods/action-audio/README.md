# 按动作事件生成拟音

适用于装配到位、机构启动、角色接触和其他一次性动作。事件由游戏状态机或原生关节轨迹给出。音色由独立合成器生成，音量、速度、声像可按项目调，离线试听复用同一个 PCM 源。短促金属声可以用滤波噪声、窄带共振和短衰减。更重的落点用低频主体和较短的表面瞬态。持续电机声另接运行状态和结束条件。

`render-cues.mjs` 接收一个导出 `renderPreview` 与 `encodeWav` 的 PCM 提供模块和一个 JSON 轨迹。轨迹有 `source`、`duration`、`cues`。每条 cue 有 `event`、`at`（秒）、`name`，可带 `gain`、`rate`、`pan`。输入来源和合成器 SHA-256 随试听文件保存。播放端可继续使用各自的实时声场与混音。

| 已接入样例 | 事件从哪里来 | 目前验证到哪里 |
| --- | --- | --- |
| Atlas 登乘 | 游戏 `Game.step` 处理交互并产生 `board`、`canopySeal`、`atlasControl`。读取游戏 `AudioEngine.event` 实际选出的音色与增益 | 受控登乘情景通过，产生三个不同音色并输出 WAV。采集点在 Web Audio 调度前，试听是干声，游戏运行的混响和战斗混音需在真实游玩中检查 |
| 烈车头部车门 | Blender 逐帧读取 `HEAD_door_L` 和 `HEAD_door_R` 的实际 Z 转角，标出开始离开闭合姿态和进入最终稳定姿态的帧 | 已在交付版 24 fps 场景采样。第 325 帧起动，第 336 帧到位。对应轻启声和到位拟音。0.05° 是识别姿态的阈值，声响为演示配音 |

2026-11-10 对实际试听文件解码复查。以 PCM 满幅约 0.2% 为起声阈值，Atlas 三处起声在 0.250、2.867、3.867 秒。烈车 3.25 秒的片段从原片 12.75 秒开始，两处声响在片段 0.750、1.209 秒，与采样帧的预定时点相差均小于 1 毫秒。此检查覆盖输出和对时。声音是否符合材质和动作重量仍由试听决定。

在 CAD 工作台根目录执行。`$game` 指向现有 Leviathan 游戏源码，`$out` 是任意已存在的输出目录。

```powershell
$pcm = Join-Path $game 'src/audio-synth.js'
node methods/action-audio/sample-atlas.mjs $game (Join-Path $out 'atlas.json')
node methods/action-audio/render-cues.mjs $pcm (Join-Path $out 'atlas.json') (Join-Path $out 'atlas.wav')

& $blender -b $blend --python-exit-code 1 --python methods/action-audio/sample-ressha.py -- (Join-Path $out 'ressha.json')
node methods/action-audio/render-cues.mjs $pcm (Join-Path $out 'ressha.json') (Join-Path $out 'ressha.wav')
```

`$blend` 使用 [烈车演示工程](../../workspaces/red-ressha-first-demo/red-ressha-demo.blend)。原型使用 Leviathan 的 `src/audio-synth.js` 作为音色提供方，并记录其内容哈希。替换提供方后重新试听。正式游戏应在正常镜头下检查重复使用、取消、暂停、近远距离和环境声掩蔽。机械演示检查动作前后画面和声音时点，并标清是实录、物理模拟还是拟音。
