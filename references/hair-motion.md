# 发束参数、物理与烘焙

[返回角色制作入口](../SKILL.md) · [闭合发束](hair.md) · [横向约束](connections.md) · [弹簧估算](spring.md) · [本地命令](local-tools.md)

先判定问题出在哪里。静止时已经成团，优先分开截面、减少重复上游和调整遮挡。转身时发梢一起僵硬，先减弱末端连接。手臂离开后有一帧跳动，再看碰撞和速度。只有成片出现高频跳动时才增加平滑。已有可信的角色专用求解器时，优先使用下面的局部接口，保留原有支撑、风场、尾巴和衣摆逻辑。

## 从现有 JSON 开始

使用原画分区和已有引导线可以直接进入 [studio_hair.solid](hair.md)。有经授权的本地预测结果时，用下面的命令生成可编辑的分束配方。工具只读本机 JSON，不联网、不加载 AI 权重。输入格式参考 [HairDeck 的发片结构](https://github.com/hyz317/HairDeck/blob/main/hairdeck/cards/mesh.py)、[链条格式](https://github.com/hyz317/HairDeck/blob/main/hairdeck/vrm/prep.py) 与 [CHARM 的输出](https://github.com/hyz317/CHARM/blob/main/infer.py)。

```powershell
$studio = Join-Path $HOME '.codex\skills\anime-character-studio\scripts\studio.py'
python -B -X utf8 $studio hair_guides .\cards_seed0.json --chains .\chains_seed0.json --basis y-up --scale 1 --shift 0 0 0 --out .\locks.json
```

- 每个发片有 `shape` 和 `seq`。每行的前五列为 XYZ、全宽、厚度。八列格式还会从首行读取宽度方向。五列没有该方向，配方中会记为推断。零宽发尖按 `--minimum` 保留有限截面，默认 0.0002 个目标单位。负尺寸、重复点需在源副本清理。
- `y-up` 把面向 +Z 的 XYZ 变成 Blender 的 X、−Z、Y，`z-up` 保持原轴。缩放后平移。用头宽和发际线定比例与位置，确认角色左右。预测的头部局部坐标不能直接当世界坐标。单张图缺失的深度结合侧、背视图校正。
- 每个独立锁保留原索引、截面来源、根轴、颜色及可编辑的行。闭合截面重新构造，三角截面近似为偏脊，五列 CHARM 不复刻其法线求解。颜色齐全的发束输出线性空间点属性 `HairColor`，由材质读取或用 [UV 工具](atlas.md) 转贴图。混合来源缺色时保留配方中的原始色样。
- 可选 `--plan .\forks.json`。以下示例只导入三束。在 0 号的第 2 行共用上游，沿宽度负向到正向，依次采用 0、3 号从第 3 行开始的尾段。8 号独立。索引均从零开始，切掉的部分不会再次生成。主干末行需覆盖所有分出的横截面。先调整分叉行宽度，再改各下游行的第七列扭转角。选择卡片不自动筛选独立骨链。

```json
{"include":[0,3,8],"forks":[{"stem":0,"at":2,"tips":[[0,3],[3,3]]}]}
```

用下面的本地制作配方配合 `studio.py build`。在现有角色副本上通过 `patch()` 调用时，先确认目标物体名称未用。副本中预览骨链是隐藏渲染的折线，保留来源刚度，不能据编号直接绑定发片。对根部、刘海、盘髻、耳饰和发尖分别归类，再安排蒙皮。

```python
import json
from pathlib import Path
import hair_guides

def build():
    data = json.loads(Path(__file__).with_name("locks.json").read_text(encoding="utf-8-sig"))
    hair_guides.build(data, guides=True)
```

保留实际交叉和反卷的负空间。正式绑定前按全长原色、灰模、分区、截面及独立发尖形变检查，并关注肩袖空隙。装饰和随身体遮挡的头发要分开。真实分叉与动画链的数量可以不同。

## 最小改动已有求解器

在 Blender 的制作配方中 `import studio_swing as swing`。只处理需要的环节，保持原运动轨道。

1. 复用 [距离连接](connections.md)。从中单独挑选相邻且同向的段做速度共享，避免跨层、跨身体、跨独立反卷。不要重复投影同一对距离连接。
2. 初始化时建立 `share = swing.Share(names, [(left, center, 3.0)])`。名字必须在末端数组中，3.0 是每秒交换率的试调值。所有点用同一坐标系，在扣除刚性跟随和直接推出量以后，每个物理子步仅调用一次 `v = share.apply(v, dt, blocked=indices)`。输入为 N×3 数组，禁用集合填入固定点及接触点的零基索引。分叉前可适当增加交换率，越接近自由尖端越弱。交换率独立于距离约束强度。
3. 手臂和手的柔性推出按每个点每个子步共用一个行程预算。可从 2.5 m/s × dt 开始，8 轮不能领 8 次预算。软接触允许残余穿透，另做报告。头、肩、颈和后背先用普通胶囊。仍穿模时，局部选用朝外封闭代理的最近三角面。
4. 离线镜头使用 `swing.smooth(q, amount, protected=indices)`，输入为逐帧、逐段的局部附加四元数 WXYZ。权重可用每段一个 0 至 1 的数组。0 保留原曲线，1 采用三帧 1∶2∶1 同半球归一化加权。保护索引为零基，按剪辑点分段处理。原系统按平滑姿势重算接触、关节角限、长度与局部旋转。需要保留角色专用修正时，使用原系统的投影函数。
5. 运动跟随过强或发尖相位消失，先把末端共享和平滑调到零。折线本身已相交则回到静态截面。避免通过统一加大阻尼掩盖局部问题。

## 独立候选烘焙

下面的配方用于 Blender 支持分槽 Action 的版本。选择有独立 SIM 辅助骨的本地副本，按工程替换名称、区间、参考站姿和接触尺寸。输入是未经物理叠加的动画。SIM 骨应采用单位缩放、无约束、四元数中性姿态、标准父级继承，确保没有其他曲线或驱动器写相同通道。已有定制混合控制器的角色优先接上面的单项函数。

```python
import bpy, json, studio_links, studio_swing as swing

def patch():
    scene = bpy.context.scene
    rig = scene.objects["Rig"]
    spec = studio_links.read(rig)
    # 自定义清单也可直接传入其已解码的 chains 和 stitches。
    plan = swing.from_layout(rig, spec, {"Rear.L":"long", "Rear.C":"long", "Side":"side"},
        velocity=[("SIM-Rear.L.01","SIM-Rear.C.01",3.0)],
        overrides={"SIM-Rear.L.01":{"limit":8,"radius":.012}},
        push_speed=2.5, probes=3)

    def capsules(ob, t):
        for key, radius, soft in [("Head",.085,False), ("UpperArm.L",.037,True)]:
            bone = ob.pose.bones[key]
            yield (key, tuple(ob.matrix_world @ bone.head),
                   tuple(ob.matrix_world @ bone.tail), radius, soft)

    clip = swing.bake_scene(plan, rig, scene, first=1, last=120, rest=0,
        capsules=capsules, meshes=(), substeps=4, passes=4, preroll=30,
        smoothing=.35, protected=[30,60], repairs=3)
    take = swing.action(rig, clip, "Hair • Candidate 01")
    report = bpy.data.texts.new("Hair • Contacts 01.json")
    report.write(json.dumps({"action":take.name, "frames":clip["contacts_sampled"],
        "residuals":clip["unresolved"]}, ensure_ascii=False, indent=2))
    report.use_fake_user = True
```

- 参考帧 `rest` 决定倾斜重力的零点。时间使用场景的 fps/fps_base，1 单位对应 1 米。变换后的胶囊端点、半径、BVH 和风力用世界坐标。风输入 `wind(t)` 返回加速度向量。按需把 `meshes` 换成独立碰撞物体的元组。三角面只在成片修正时采样，薄双层、法线错误或高速扫过需要检查中间帧。真实发束外表面仍需另查。
- `from_layout` 读取已选链的名字、真实祖先、横向连接、半径和角限。模板给其余参数赋初值。已有自定义标签可通过 `swing.Hair(names,parents,profiles,...)` 直接组织。每条链先父后子，根索引为 −1。传入姿势时保留所有需要参与运动的上游链。
- 默认输出独立且未挂载的 Action，带假用户。原轨道保持原样，挂到副本未占用的 SIM 四元数通道后才会影响画面。保留原动作和原烘焙。用 `stage="raw"` 和 `stage="filtered"` 可分别取未滤波和滤波后未修正的候选。修正选择采样接触中最大残余再总残余最小的迭代。保护帧跳过滤波，仍接受碰撞修正。
- `contacts_sampled` 为空表示没有碰撞证据。每段 `probes` 在不含根、含末端的轴段采样，半径为近似包络。报告单位为毫米。零残余只描述已测部位。循环动画要给子帧采样保留末端衔接键，预热时回绕，避免把重复尾帧计算两次。

## 参数和调试

| 用途 | 初始选择 | 调整重点 |
|---|---|---|
| 刘海、侧发 | side | 小角限，迅速停稳，防止遮眼 |
| 中央长发 | long | 上游维持层次，下游给反卷留空间 |
| 盘髻、发饰、独立发尖 | 单独设置或从网络排除 | 避免共享拖带刚性件 |
| MV | film | 可预热和修正，按镜头保护节拍 |
| 实时参考 | game | 8 ms 固定步、4 轮，切镜重置，保留因果性 |

- 课件的侧发和长发 `back,calmed,air,down` 分别是 `32,.95,1.4,21` 与 `12.3,.38,.4,10`。此处 back 是角频率，求纯弹簧 Hz 时除以 2π。与旧版含惯性跟随的 [spring](spring.md) 分开调参。保持上游稳定优先调角限，再一次只变一个参数。
- 课件的 60 fps 样例对普通发束每帧 4 步，长发 6 步，正式约束可试 8 轮。预热 150 帧相当于 2.5 秒。混合链网使用共同时间步。根据镜头、初始速度和接触范围选择参数，保留关闭滤波的基准。
- 实时参考用 `plan.reset(reference, start)` 后逐步调用 `plan.step(pose, .008, mode="game", passes=4)`，返回本地旋转增量。采样器按时间累计运行，帧率变化时不得把整帧时长直接传入。模式切换或瞬移要重置。该分支使用刚性跟随、相对速度阻尼、回姿、可选直线化和硬角限。默认直线化为零以保留反卷。与课件的软角限、引擎性能及导出兼容性分开看待。Python 参考实现没有注册实时播放器。
- 复查顺序为站立、0.25 秒转头 30° 急停、快速摇头、低头、抬臂、手扫发束、转身、风和循环。单段参考约 1.35° 与 8.11° 超调只用于理解两组响应。模型用同一角色同一动作做对照。记录发尖延迟、恢复、间隙、最差角度、残余碰撞帧和关闭物理后的静态形状。
- 用 `swing.compare(clip, bone, (1,0,0), start=31, stop=55)` 测单段局部旋转向量沿指定轴的有符号最大绝对峰、峰帧与三阶差分。接触统计覆盖整段。可把几个单变量候选报告组成字典，调用 `swing.shortlist(reports, peak_range=(lo,hi), peak_frames=(a,b), max_depth_mm=depth)`。仅比较帧率、区间、骨段、轴向和碰撞范围一致的结果。它根据项目提供的限制排除超标或缺证的候选，再按高频变化排序。真实末端回弹另用 [运动探针](acceptance.md)。审美与最终采纳保留人工判断。
