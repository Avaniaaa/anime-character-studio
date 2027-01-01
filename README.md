# Anime Character Studio

在 Codex 里用 Blender 制作、修改和检查可编辑的二次元角色。可以从一张脸、一束头发或一次眨眼开始，也可以检查整套服装、表情和动作。

[能做哪些任务](SKILL.md) · [命令与示例](references/local-tools.md) · [资料索引](Bookshelf.md)

## 复制到 Codex 安装

把下面这段发给能访问本机文件的 Codex。仓库根目录就是技能，安装时要保留脚本、参考资料和界面配置。

```text
$skill-installer 请从 https://github.com/Avaniaaa/anime-character-studio 安装到我的个人技能目录。
安装参数为 --repo Avaniaaa/anime-character-studio --path . --name anime-character-studio
如有同名技能，先比较差异，保留本机配置，不要直接覆盖。
安装后运行 scripts/studio.py doctor，检查 Python 和 Blender。找到 Blender 后，在新的临时目录按 references/review.md 构建示例并运行五项严格检查。报告结果和缺少的依赖。
```

安装后在新对话中输入 `$anime-character-studio`。如果列表没有更新，重启 Codex。详见 [Codex 技能安装说明](https://developers.openai.com/codex/skills/)。

<details>
<summary>手动安装或离线复制</summary>

[下载完整 ZIP](https://github.com/Avaniaaa/anime-character-studio/archive/refs/heads/main.zip)，解压后把含有 `SKILL.md` 的目录改名为 `anime-character-studio`，放进用户主目录的 `.agents/skills/`。确认 `~/.agents/skills/anime-character-studio/SKILL.md` 存在。已用安装器安装时跳过此步骤，避免出现同名技能。

</details>

## 第一次使用

**没有模型也能试。** 仓库的[示例脚本](scripts/study_example.py)会生成面部网格、分叉发束和带骨骼的裙摆。按[示例流程](references/review.md#exercise-the-complete-route)重新打开生成的文件，检查报告 `study-check/review.json` 应显示 `"passed": true` 和 `"issues": []`。

**有自己的角色时**，在 Codex 中指定 `.blend` 文件，再说明要检查的范围。

```text
用 $anime-character-studio 只读检查这个角色眨眼时嘴角是否跟着动。
列出受影响的网格、复现步骤和未验证项。保留原文件，报告另存。
```

## 运行环境

| 要做的事 | 需要准备 |
| --- | --- |
| 运行启动器和 `doctor` | Python 3.10 或更新版本。`doctor` 只检查路径。 |
| 制作、修改或检查 `.blend` | 安装 Blender。将可执行文件加入 `PATH`，或将 `BLENDER_EXE` 设为它的绝对路径。示例在 Windows 和 Blender 5.3.1 上通过，无需连接正在运行的编辑器。 |
| 从原画测量五官或拟合截面 | 另配 Python 环境。截面拟合用 NumPy，原画测量还用 Pillow 和 OpenCV。 |

要复现测试用的[面部工具环境](references/face.md)，可以把下面这段发给 Codex。

```text
为 $anime-character-studio 在技能目录外建立独立的 Python 3.11 虚拟环境。
安装 numpy==2.4.6 Pillow==13.0.0 opencv-python-headless==5.1.0.95。
将该环境的 Python 绝对路径写入技能根目录 local.json 的 face_python 字段，保留其他设置。
按 references/face.md 的三行示例运行 face sections，核对中间行的 p 是否为 2。
```

也可以用 `ANIME_FACE_PYTHON` 指定解释器，它优先于 `local.json`。每台电脑使用自己的路径。示例和五项检查不需要面部工具环境、`character-3d` 或 Astra。`doctor` 的 `optional` 项为空时，可跳过这些外部集成。

## 仓库内容与使用范围

你可以下载本仓库并安装到自己的 Codex 中使用。仓库包含技能说明、参考资料、脚本和示例配方。请自备要处理的模型或原画，按本机环境配置软件路径。运行外部建模或修改脚本前，请先检查代码。

随附的第三方代码保留各自的许可和署名，见 [ModelGenerator](scripts/vendor/modelgenerator/LICENSE) 和 [Blender Anime Reconstruction](scripts/vendor/reconstruction/LICENSE)。
