# Anime Character Studio

在 Codex 中用 Blender 制作、局部修整或检查可编辑的二次元角色。可以按部件检查脸型、发束、服装、UV、描边、表情和动态碰撞，也可以准备匿名 A/B 盲审。

[选择任务](SKILL.md) · [本地命令](references/local-tools.md) · [资料索引](Bookshelf.md)

## 安装

在已获仓库访问权限的电脑上，用 PowerShell 将仓库克隆到 Codex 的技能目录。已有同名技能时先保留本机配置，并在其他路径对比版本。

```powershell
$homeDir = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME '.codex' }
$studio = Join-Path $homeDir 'skills\anime-character-studio'
git clone https://github.com/Avaniaaa/anime-character-studio.git $studio
python -B -X utf8 "$studio\scripts\studio.py" doctor
```

启动器需要 Python 3.10 或更新版本。`doctor` 只检查路径。场景操作需要 Blender，可用 `BLENDER_EXE` 指定可执行文件。面部测量的可选依赖和解释器配置见[面部工具说明](references/face.md)。每台机器单独设置 `local.json` 或 `ANIME_FACE_PYTHON`。

## 使用示例

在 Codex 中选择角色文件，按需要限定操作范围。

> 用 $anime-character-studio 只读检查这个角色眨眼时嘴角是否跟着移动。列出受影响的网格、复现步骤和未验证项，保留原文件。

仓库包含技能、脚本和参考资料。两个随附的第三方代码目录各自保留原许可，见 [ModelGenerator](scripts/vendor/modelgenerator/LICENSE) 和 [reconstruction](scripts/vendor/reconstruction/LICENSE)。
