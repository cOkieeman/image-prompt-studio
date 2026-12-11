# 提示词工作室 · Image Prompt Studio

在 Codex 和 Antigravity（AGY）里用口语写图像提示词，复制到 Soda Prompt Hub 创作台使用。支持 MOSS、Krea 2、Anima 和按需导入的 NovelAI V5。说清模型和想画的内容，就能直接写词、看图反推、改光影、调视角、修复废图或做跨模型转换。

## Codex / AGY / Soda Prompt Hub 三端使用速查

| 在哪里用 | 怎么开始 |
|---|---|
| Codex | 调用 `$image-prompt-studio`，说“用 Anima 画个雨夜便利店，加点冷暖光”。只想看看玩法时说“菜单”。 |
| AGY | 让 Agent 读取仓库里的插件技能入口，再直接说“把视角改成俯视回眸”。可附参考图或原提示词。 |
| Soda Prompt Hub | 在插件或 Agent 预设的对话里说“给 Hub 分栏输出”，然后把各代码块贴到创作台同名字段。 |

也可以说“画面太平，给我三个光色方向”。每个方案用一句话说明画面效果和核心词，回 `1`、`2` 或 `3` 就能出最终提示词。已经确定题材时，可以直接说“同题给 MOSS 和 NAI5 两版”。

ComfyUI 的输出字段为 **主题与风格 / 正文**，按需补 **负面词 / 后缀与署名**。NovelAI 的输出字段为 **Base Prompt / Character 1..N / UC**，角色提示词按需给出。每栏的代码块可直接复制，ComfyUI 的画幅与参数建议、NovelAI 的画幅与步数建议都放在块外。

[插件技能入口](plugins/image-prompt-studio/skills/image-prompt-studio/SKILL.md) · [光色参考卡](plugins/image-prompt-studio/skills/image-prompt-studio/references/visual-light-color.md) · [二次元镜头与画幅卡](plugins/image-prompt-studio/skills/image-prompt-studio/references/anime-camera-framing.md)

## 模型与规则

| 编号 | 模型 | 规则 | 公开包状态 |
|---|---|---|---|
| M1 | MOSS | 官方 Prompt Enhancer（默认） | 已内置 |
| M2 | MOSS | Moeblack 社区专项 | 可选，本地按需导入 |
| K1 | Krea 2 | 官方轻量扩写（默认） | 已内置 |
| K2 | Krea 2 | AI-KSK Prompt Suite | 可选，本地按需导入 |
| A1 | Anima | AI-KSK Prompt Crafter | 可选，本地按需导入 |
| A2 | Anima | Yu1Ko 精简与布局（默认） | 已内置 |
| A3 | Anima | 社区 V4 体系，含六个模块 | 已内置 |
| N1 | NovelAI V5 | NAI5-SKILL | 可选，本地按需导入 |

可按编号、方案名称或模型名调用。光色与镜头卡只在题目需要时查阅，具体模型规则、媒介和风格以本轮要求为准。[完整方案目录](plugins/image-prompt-studio/skills/image-prompt-studio/references/catalog.md)

## 安装

在支持插件管理的 Codex CLI 中运行以下命令。

```shell
codex plugin marketplace add cOkieeman/image-prompt-studio
codex plugin add image-prompt-studio@image-prompt-studio
```

然后在新消息或新聊天中调用 **提示词工作室**。也可以在 Codex 的插件管理界面中从已添加的市场安装。插件使用当前对话模型。生成的提示词可复制到对应生成端，提交生图、训练或修改工作流由单独的请求触发。

## 导入可选规则

M2、K2、A1、N1 的正文由原仓库提供，按需导入到本地，导入目录已由 Git 忽略。在插件目录内运行以下命令（Python 3.11+，仅标准库）。

```shell
python scripts/import_rulepacks.py --list
python scripts/import_rulepacks.py N1
```

把 `N1` 换成所需方案编号即可，也可以一次传入多个编号。导入器原样保留规则正文及随包的许可声明，已有规则优先保留。使用条件以各上游声明为准。[第三方来源与许可](plugins/image-prompt-studio/THIRD_PARTY_NOTICES.md)

## 项目结构与校验

- `.agents/plugins/marketplace.json` 是 Codex 插件市场入口。
- `plugins/image-prompt-studio/` 是插件目录，其中 `skills/image-prompt-studio/` 提供对话入口与参考卡，`rulepacks/` 保留第三方规则。

```shell
python -X utf8 -m unittest discover -s tests -v
python -X utf8 plugins/image-prompt-studio/rulepacks/moss-image-prompt-enhancer/scripts/test_compile_prompt.py
```

### 网页端与通用 Skill 包导出（Gemini Gem / ChatGPT / Grok / 导入 Skill）

运行以下命令可同时在本地 `dist/` 生成：
- `dist/web-bundle/`（3 个 SFW 纯净文件：`00_网页端系统指令.txt`、`01_光色与镜头共享卡.md`、`02_多模型规则精简包.md`，适合 Gemini Gem / ChatGPT Project / Grok）；
- `dist/image-prompt-studio-skill-sfw.zip`（纯净 SFW、单 `SKILL.md` 导入包，0 敏感词，适合 Gemini / Claude / ChatGPT）；
- `dist/image-prompt-studio-skill-full.zip`（完整版导入包，含 `anima-v4` 全部模块，适合 Grok 或宽松平台）：

```shell
python -X utf8 plugins/image-prompt-studio/scripts/export_web_bundle.py
```

源码入口、导入器与自撰参考卡采用 MIT。内置第三方规则保留 Apache-2.0 或 MIT 许可。[第三方来源与许可](plugins/image-prompt-studio/THIRD_PARTY_NOTICES.md)
