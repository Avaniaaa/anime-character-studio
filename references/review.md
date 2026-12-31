# Targeted review on a saved Blender copy

For a saved scene use [the launcher](local-tools.md). `review` reads one saved scene in a fresh background Blender process with auto-execution disabled. Each plan selects checks for a specific task. A scene with scripted drivers may need a separate verification in its trusted runtime. Project checks run without saving the scene.

## 只读检查与独立复核

只检查时先锁定文件、版本、帧和保护项。用下方方法复现，测试输入限于内存，输出放在新目录。只收到画面时只评可见现象。独立复核交给未参与该版本制作且未接触先前结论的评审者，根据原始输入和验收条件自行判断，先记录结论再看已有诊断。收到匿名 A/B 图时直接使用[盲审说明](blind-review.md)。

| 问题 | 检查方法 | 结论边界 |
| --- | --- | --- |
| 张口、眨眼带动其他部件 | 同时用 `rules` 查形态键范围、用 `controls` 实际施加控制。列出预期移动区和保护网格，验证复位 | 同名键检查会漏掉异名驱动。核实被驱动的键和目标后再归因 |
| 后发穿肩、衣摆穿腿 | 同角度对照静止、抬臂或迈步、最差帧前后与回落。看实际变形表面，必要时测间隙并注明坐标系、单位与采样范围 | 发束截面重叠不能代表跨部件穿透。链条数量和连接正确也不能证明动作无碰撞 |
| UV、描边或接缝异常 | 比较相同角度和分辨率下的几何与材质表现，追踪 UV 层、遮挡和法线 | 采样未命中可能漏掉亚像素问题。未提供相应证据时标为未验证 |

按问题记录通过、发现异常或证据不足，附文件版本、复现条件、具体部件、测量结果或画面位置及未覆盖项。对照原件哈希，区分检查发现和运行失败。只读请求至此结束。若另有修复委托，修后在新副本重跑同一检查并复核保护项。

## Exercise the complete route

The [original fixture recipe](../scripts/study_example.py) makes three separate test objects, including a face cage, a closed fork and a skinned skirt ring. The [example plan](example-review.json) runs all five modules. Use it as an example of expected names and limits, never as a requirement for a real character.

```powershell
$tools = Split-Path -Parent $studio
$skill = Split-Path -Parent $tools
python -B -X utf8 $studio build --script "$tools\study_example.py" --out .\study.blend
python -B -X utf8 $studio review .\study.blend --plan "$skill\references\example-review.json" --out .\study-check --strict
```

Open `review.json` and associated charts or CSVs. A malformed request or invalid input stops the run. Recorded issues set `passed` to false. With `--strict` the CLI also exits nonzero after writing those findings. A dry run without `--strict` can inventory an unfinished model.

Each of `hair`, `face`, `uv`, `expressions`, `dynamics` takes one object or an array of check objects. A top-level integer `frame` controls evaluated tests. Select mesh objects by exact `objects` and/or `collections` lists. Their union includes nested collection members. Omitting both selects all scene meshes. Restrict hair and atlas checks to corresponding surfaces. Do not mix unrelated atlases in one overlap pass.

| Need | Procedure |
| --- | --- |
| New face cage or boundary review | [Face guide](face.md) |
| Closed forks, horizontal sections and occlusion | [Hair guide](hair.md) |
| Unwrap, pack, bind and verify colors | [UV workflow](atlas.md) |
| Hair and skirt links on a candidate | [Connections](connections.md) |
| Driven edits, trajectories and blind comparison | [Acceptance](acceptance.md) |

## Locate unintended deformation

Inventory all shape keys before narrowing a problem. For object-level checks include protected body and clothing meshes in the selection. A region is a named Blender vertex group. Keys and selectors use case-sensitive shell patterns. A region map uses exact mesh names and group pattern lists.

```json
{
  "expressions": {
    "inventory": true,
    "tolerance": 0.000001,
    "rules": [
      {"key":"Open", "allow":["Cage"], "require":["Cage"],
       "regions":{"Cage":["Mouth"]}, "protected_groups":{"Cage":["Eye.*"]}},
      {"key":"Bend.*", "allow":["Fork"], "protect":["Hem"]}
    ],
    "controls": [
      {"object":"Cage", "key":"Open", "value":1,
       "require":["Cage"], "protect":["Fork","Hem"],
       "regions":{"Cage":["Mouth"]}},
      {"object":"Cage", "key":"Blink.L", "value":1,
       "require":["Cage"], "protect":["Fork","Hem"],
       "regions":{"Cage":["Eye.L"]}}
    ]
  }
}
```

- For each matched key name, group the real movements on every mesh in scope. `allow` restricts the set of touched objects. `require` needs at least one moving object per selector. `protect` forbids movement. `regions` permits movement only in the union of selected groups on that object. `protected_groups` forbids changes inside the selected groups. A selector that matches nothing is reported or rejected. Add the expected attachments, such as lashes or moving face gems, explicitly.
- The key inventory measures the local displacement at unit influence relative to each key's actual relative key and applies the key's vertex-group mask. It retains raw counts, peak displacement, key mute status and absolute-key warnings. It does not execute drivers or material effects. Measure absolute-key timing through an evaluated control. Scale the tolerance to working units.
- `controls` tests an isolated key, numeric custom property or object translation using the [probe fields](acceptance.md). For example change the test input to `"object":"Face","property":"Open","value":1` for a driven face. Include a `require` selector. The tool checks evaluated meshes in world space and verifies reset. Regional checks need stable vertex order. For topology-changing modifiers use whole-object tests first. Controls driven by animation may immediately revert. Inspect the evaluated result.
- Inventory magnitudes locate potential problems. For visual expression acceptance, inspect five blink levels at multiple angles, a narrow and a wide vowel, and a combined expression. Compare visible iris, sclera, lash attachment, oral depth, clothing and legs. Inspect texture or material controls separately. Keep temporary test inputs and production overrides separate.
