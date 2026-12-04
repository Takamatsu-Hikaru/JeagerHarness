# 程序化资产的制作与复查

雨港（用户提供的《几猫》HTML，内部为 Saltline）和 Leviathan / Atlas 是两个可运行的例子。前者把道具、动作和场景拆成检查入口。后者把同一机甲部件、地图碰撞和登乘状态接进不同的视角与表现。下面记录从交付代码和实际运行能确认的做法。

| 对象 | 雨港的构造和接线 | Atlas 已有的办法与可以继续做的事 |
| --- | --- | --- |
| 枪与手 | `mi` 定枪口、抛壳口、瞄线、弹匣、握把、枪机行程。`w_` 用截面挤出、轮廓开孔和重复齿做枪身，顶部一段代码排 49 个导轨齿。模型保留枪机、弹匣等活动件，发射从同一枪口变换发出曳光、灯和声音事件。展示能切换侧视、手部、瞄具、换弹时点等 | `src/weapon.js` 保留枪口与世界射线的注册，`src/mech.js` 的 `cannonAssembly` 由外部机甲与第一人称座舱共用。可以把枪口、握持点和枪机行程作为可复用装配接口，检查近景和动作 |
| 音效 | `KR` 把短滤波噪声、低频冲击、共振和尾声叠成枪声，`Go` 给出变体、采样率、总线和并发上限。脚步会查询积水，碰撞按表面选音，室内外切换卷积混响，敌人马达循环带位置和强度。`audio.selfTest` 用同一混音路径跑固定场景 | `src/audio.js` 已从真实游戏事件调度音色，`src/audio-synth.js` 与离线试听共享 PCM。下一层可补表面接触、远近和室内外同一轨迹复查。参见 [动作拟音](../action-audio/README.md) |
| 集装箱 | `zA`、`M3` 是同族工厂。按箱型选择 20 尺、40 尺或高箱；重复截面生成波纹板，种子控制几何凹陷和顶点色污迹，再放标识、门杆与门角。箱型和摆放服务玩法，另交简化碰撞 | `src/map.js` 有容器的占地、尺寸、高度，`src/world.js` 读同一 `solids` 构造画面。可将容器造型从渲染分支变成独立资产工厂，以布局的尺寸和朝向作输入 |
| Gull 无人机 | `j_` 建外壳、四个旋翼、云台、灯和武器的层级。运行时油门驱动旋翼，云台分别控制俯仰和偏航，巡航或绕飞由目标位置、速度阻尼和前向探测控制；受损可丢一只旋翼并改变行为和音调 | 外壳、轴、转子、云台可以沿用建模工作台的刚体树和轴点。游戏装上位置控制和反馈；机械验证另接实际包络和间隙 |
| Hound 四足 | `iM` 等代码建机体、每条腿的髋／大腿／小腿和武器骨骼。网格导航决定往哪里走，单腿足端目标和 IK 决定腿怎么摆，落脚派发声音事件 | `src/creature-gait.js` 已把实际位移、支撑足、摆动和接地分开。有测试对真实 Three.js 脚部变换与触地点，也覆盖停步、冻结和原地转身，可作为更直接的复用起点 |
| 塔吊 | 钢梁截面、斜撑、护栏、缆索以尺寸和循环生成，主结构按材质收批。`crane-spreader` 作为独立子件保留，其摆动由动画驱动，结构另有碰撞盒。单独背景场可查轮廓和尺度 | `src/mech.js` 的 `mergeStatic` 同样允许指定活动组，避免把旋转炮管、舱盖或肢体合死。可把梁、桁架和连接点做成复用模块，分别输出游戏网格和需要测量的实体 |
| 地图 | `C1` 组合入口、堆场、仓库和码头。布局代码有摆放坐标、地面与空中出生点、掩体、任务点和固定相机路线。现场记录 47 个集装箱、298 个 props、96 张合图标牌，静态几何按材质等属性合批 | `src/map.js` 和 `src/world.js` 共用布局，检索、射线、碰撞与出图来自同一批 `solids`。`?qa=boss` 可设定遇敌情景，再通过普通按键触发实际战斗。布局比较时同时查人、机甲和敌人的路线 |

## 接到一个新项目

1. 先挑一个会在正常镜头下反复看到的动作或地点，比如开舱登乘、集装箱间的遭遇或四足落地。定镜头、尺度、关键事件和交互结果。
2. 资产工厂接收尺寸、材料和种子。输出渲染件、活动组、轴和挂点、碰撞代理。布局只调用工厂、放置实例并提供路线与玩法位置。CAD 需要尺寸或间隙证据时，从原生实体和关节重测。
3. 同一状态同时供模型、声音、特效和相机使用。Atlas 用 `src/atlas.js` 统一登乘进度，`src/mech.js`、`src/weapon.js`、`src/main.js` 消费它，`src/sim.js` 发出封舱与控制移交事件。用正常输入检查成品。
4. 给每个重要模块留下一个可以直达的检查场和一条实际动作。固定随机种子、相机与动作帧；做材质或打光对照时再锁曝光。比较受影响的层，并回到真实镜头与事件重查。

## 可直接使用的检查入口

| 验什么 | 已有工具 |
| --- | --- |
| 雨港造型、材质和关节 | 在原 HTML 路径加 `?show=weapon&wpose=side`、`?show=props&names=container20`、`?show=backdrop&bshow=crane` 或 `?show=enemies&eshow=gull`；敌人展示另支持 `hound`、`fight`、`dead`。固定镜头性能用 `?bench=1&q=high` |
| 雨港实况的光照贡献 | [capture-views.cjs](capture-views.cjs) 锁场景时间、相机、曝光、画质和 HUD，只改主方向光强度。输出原图和状态。体积散射也读取同一主光，因此变化同时包含直射光及其体积贡献。天空、环境反射和场景几何照常运行 |
| 雨港音色与整段混音 | 浏览器控制台调用 `await __G.audio.selfTest({interior:false})`，用 `interior:true` 比室内。已实跑两段 10 秒固定事件轨迹，室外峰值 0.777、室内 0.803，均无满幅与非法采样；波形数据用于检查电平，材质、距离感和疲劳仍由听感验收 |
| Atlas 正常镜头与开火 | [capture-views.cjs](capture-views.cjs) 先走入口，再用独立页面启动 `?qa=boss` 的诊断情景，按 F 走真实输入，记录 `__rlenv.observe()`。已验证开火计数 0→1、音频事件 0→2。机甲登乘和四足接地的八项既有测试通过 |

```powershell
# $html 为原始附件，$atlas 为 Leviathan 的游戏源码目录，$out 为截图目录。
# 本机的可选参数可指向 Playwright 包目录与 Chrome 程序。
node methods/procedural-assets/capture-views.cjs saltline $html $out $playwright $chrome
node methods/procedural-assets/capture-views.cjs atlas $atlas $out $playwright $chrome
```

可优先复用 Three.js 的 [BufferGeometryUtils](https://github.com/mrdoob/three.js/blob/r180/examples/jsm/utils/BufferGeometryUtils.js) 合并同材质的静态几何、用 [InstancedMesh](https://threejs.org/docs/pages/InstancedMesh.html) 复用一套网格的多处摆放，用 [Reflector](https://github.com/mrdoob/three.js/blob/r180/examples/jsm/objects/Reflector.js) 理解平面反射。合批边界应由动作、材质和可见性决定。记录接入的是哪一层及正常画面中的效果。
