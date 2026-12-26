# 提示词工作室

发一句话就能写词。只说“菜单”看玩法，“查看规则”看可用的模型方案。[方案目录](skills/image-prompt-studio/references/catalog.md)

## 创作档案与返图反馈 · 0.9.0

直接贴图说“只借这张的光”“提取画风，换个场景”或“为什么这张像在柜外拍的”。即使图片来自网页端，也能分析画面、比较原词并给出局部替换建议。只有图时无法还原确切参数。

默认只延续当前对话。说“带走档案”可得到 Markdown 或 JSON 摘要，换平台后贴回即可。在桌面版说“开启创作记忆”后才在插件用户目录保存新创意和反馈，支持“查看创作记忆”“忘掉第几条”“关闭创作记忆”和“清空创作记忆”。关闭后停读停写，清空会删除本地记录并关闭，已导出的副本由用户管理。

“这次不要”只改当次。“以后都这样”保存明确偏好。同一细节在不同作品上得到一致评价才作为弱提示。通过结构化摘要减少重复，不训练模型。档案为本地明文，请自行决定是否导出分享。不会把个人记录打进发布包。

## Codex / AGY / Soda Prompt Hub 三端使用速查

- **Codex** 调用 `$image-prompt-studio`，接上“夏天快结束了，给我三个拍法”。回“2，换成黄昏”就能拿到完整提示词。
- **AGY** 让 Agent 读取 [工作室入口](skills/image-prompt-studio/SKILL.md)，发原词或参考图。批量时可以每行发一题，后续用“改第 2 版”或“全部换成竖版”继续。
- **Soda Prompt Hub** 说“给 Hub 分栏”，把独立代码块复制到 ComfyUI 的主题与风格、正文、负面词和后缀与署名，或 NovelAI 的 Base Prompt、角色栏和 UC。给出“只改正文”时直接交付该栏。

## 系列与个人配方

“夏日祭散场，做一组六张”会把每张安排成不同的可见事件。接着说“第三张再近一点”，再说“头发再乱一些”，两次都只改第三张。明确说“三版”或每行一个主题仍走原来的变体和批量。

## 开场和设置

单独打开时展示六项主要功能。本机首次使用先选一次默认设置，完成后继续原题。新窗口沿用已保存偏好。说“设置”打开 Codex 原生选择，先选快速或批量，再一起调整模型、画幅、输出与每个画面的版数。提交保存，取消保持原值。说“查看当前设置”只查看。

## 公开资料与个人连接

直接发题目就能写词。普通场景不联网，不查磁盘或本机服务。辨认公开角色、特定时期的造型或画风时，先复用已确认的信息，再按需查询 AnimaDex、Krea2 Character Catalog、MOSS-Image Character Catalog 或更衣人偶。只用必要的公开名称，不上传私人资料。要求离线或查不到时仍能写词。

在本机插件里说“连接配方库”并附上目录、“查看连接”或“断开配方库”。连接只对明确指定的来源生效。旧版没有授权记录的路径会保留，默认停用。断开不删除原始资料，旧索引不再参与查询。仅要求 Hub 分栏不会连接服务。网页和便携版没有本地资料时同样可用。

插件目录内可运行 `python -B -X utf8 scripts/inspire.py --status` 查看授权。用 `--connect --wildcard "素材库目录"` 和 `--disconnect wildcard` 管理连接。详见[个人资料与系列创作](skills/image-prompt-studio/references/creation.md)。已连接的权重和配方目录各自按需建立个人索引，含本地文件名、配方参数和提示词。IPS_HOME 可隔离偏好、连接与缓存。

仓库根目录用 `python -B -X utf8 -m unittest discover -s tests` 验收。入口测试使用隔离的临时目录、合成数据库和临时导出物，不提交生成任务。可通过 IPS_TEST_PLUGIN 指向要验收的安装根目录。

## 本机偏好

说“查看当前设置”查看快速和批量两套预设。“以后默认”保存到 `~/.image-prompt-studio/preferences.json`，“这次”只影响当前请求。网页和独立 Skill 包使用当前对话偏好。

也可以在插件根目录用 Python 3.11+ 操作。前三行只读，最后两行分别保存快速和批量设置。

```shell
python -X utf8 scripts/studio.py menu
python -X utf8 scripts/studio.py settings
python -X utf8 scripts/studio.py get quick --frame 16:9
python -X utf8 scripts/studio.py set quick --model Anima --format hub --frame portrait
python -X utf8 scripts/studio.py set batch --versions 2
```

用 `reset quick` 或 `reset batch` 单独恢复某个模式。模型可传名称或规则编号，输出格式支持 `auto`、`plain` 和 `hub`，画幅可传 `auto`、`portrait`、`landscape`、`square` 或具体比例。

## 可选规则导入

在此插件目录运行 `python scripts/import_rulepacks.py --list` 查看状态。用 `python scripts/import_rulepacks.py N1` 导入 NovelAI V5 规则，或把 `N1` 换成其他可选方案编号。需要 Python 3.11+，使用标准库。导入器保留已有文件与上游许可声明。[第三方来源与许可](THIRD_PARTY_NOTICES.md)

本插件使用当前聊天模型。项目主页提供 Codex 安装和验证命令。[cOkieeman/image-prompt-studio](https://github.com/cOkieeman/image-prompt-studio)
