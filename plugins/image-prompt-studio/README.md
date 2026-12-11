# 提示词工作室

直接说想画什么、想改哪一处，或附图请 Agent 反推。插件支持 MOSS、Krea 2、Anima 和 NovelAI V5。M1、K1、A2、A3 随包提供，M2、K2、A1、N1 可按需导入。[方案目录](skills/image-prompt-studio/references/catalog.md)

## Codex / AGY / Soda Prompt Hub 三端使用速查

- **Codex** · 调用 `$image-prompt-studio` 后说“用 Anima 画个雨夜便利店，加点冷暖光”。只查玩法时说“菜单”。
- **AGY** · 让 Agent 读取技能入口，直接说“把视角改成俯视回眸”，或把原提示词附上请它修改。[技能入口](skills/image-prompt-studio/SKILL.md)
- **Soda Prompt Hub** · 在插件或 Agent 预设的对话里说“给 Hub 用，分栏输出”，把各代码块贴到对应字段。ComfyUI 用 **主题与风格 / 正文**，按需补 **负面词 / 后缀与署名**。NovelAI 用 **Base Prompt / Character 1..N / UC**，角色栏按需给出。ComfyUI 的画幅与参数建议、NovelAI 的画幅与步数建议都放在代码块外。

光影太平或构图没想定时，可以让 Agent 给三个方向，回 `1`、`2` 或 `3` 生成最终提示词。光色与镜头参考卡按当前画面取用。[光色参考](skills/image-prompt-studio/references/visual-light-color.md) · [镜头与画幅参考](skills/image-prompt-studio/references/anime-camera-framing.md)

## 可选规则导入

在此插件目录运行 `python scripts/import_rulepacks.py --list` 查看状态。用 `python scripts/import_rulepacks.py N1` 导入 NovelAI V5 规则，或把 `N1` 换成其他可选方案编号。需要 Python 3.11+，使用标准库。导入器保留已有文件与上游许可声明。[第三方来源与许可](THIRD_PARTY_NOTICES.md)

本插件使用当前聊天模型。项目主页提供 Codex 安装和验证命令。[cOkieeman/image-prompt-studio](https://github.com/cOkieeman/image-prompt-studio)
