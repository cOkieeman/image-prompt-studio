# 提示词工作室 · Image Prompt Studio

发一句画面、一张图，或者把写到一半的词贴过来。工作室用中文和你讨论，给出能直接粘贴的提示词。

## 开场和设置

单独打开时展示六项主要功能。本机首次使用先选一次默认设置，完成后继续原题。新窗口沿用已保存偏好。说“设置”打开 Codex 原生选择，先选快速或批量，再一起调整模型、画幅、输出与每个画面的版数。提交保存，取消保持原值。说“查看当前设置”只查看。

## 公开资料与个人连接

直接发题目就能写词。普通场景不联网，不查磁盘或本机服务。辨认公开角色、特定时期的造型或画风时，先复用已确认的信息，再按需查询 AnimaDex、Krea2 Character Catalog、MOSS-Image Character Catalog 或更衣人偶。只用必要的公开名称，不上传私人资料。要求离线或查不到时仍能写词。

在本机插件里说“连接配方库”并附上目录、“查看连接”或“断开配方库”。连接只对明确指定的来源生效。旧版没有授权记录的路径会保留，默认停用。断开不删除原始资料，旧索引不再参与查询。仅要求 Hub 分栏不会连接服务。网页和便携版没有本地资料时同样可用。

## 从一句话开始

| 你说 | 工作室怎么接 |
|---|---|
| ⚡ “MOSS，末班渡轮开走了，码头只剩一辆自行车” | 直接给成稿。 |
| 🎲 “夏天快结束了，帮我想三个拍法” | 给三个能看出区别的画面，回 `2` 选一个，也可以说“2 的光，3 的机位”。 |
| 🖼️ “借图一的光、图二的构图，衣服用我的” | 按各张图的用途写成一套词。 |
| 📦 “同一个码头，清晨、正午、雨夜各写一版” | 三套完整词分别编号。“② 镜头再低些”只改第二版，下一句“再暗一点”接着改它。 |

## Codex / AGY / Soda Prompt Hub 三端使用速查

- **Codex** 直接说 `$image-prompt-studio` 加需求。只唤起工作室时显示开场卡。说“查看规则”可查模型方案和可选包。
- **Antigravity（AGY）** 让 Agent 读取 [技能入口](plugins/image-prompt-studio/skills/image-prompt-studio/SKILL.md)，然后照常发图、写词或接着改。
- **Soda Prompt Hub** 说“给 Hub 分栏”。ComfyUI 按 **主题与风格 / 正文** 输出，按需补 **负面词 / 后缀与署名**。NovelAI 用 **Base Prompt / Character 1..N / UC**。每栏都能单独复制，说“只改正文”只会拿到需要替换的完整一栏。

## 快速和批量分别记住

说“查看当前设置”可以查看两套偏好。直接说“以后快速用 Anima，竖版，给 Hub”或“批量默认每题两版”就能分别保存。想临时换比例就说“这次横版”。说“恢复快速默认”可单独重置快速设置。

本机插件通过 Python 3.11+ 标准库读写 `~/.image-prompt-studio/preferences.json`。偏好文件只在明确保存或重置时写入，只含模型方案、输出格式、画幅和版数。网页、独立 Skill 包和无法执行脚本的宿主只沿用当前对话偏好。

[光色参考卡](plugins/image-prompt-studio/skills/image-prompt-studio/references/visual-light-color.md) · [二次元镜头与画幅卡](plugins/image-prompt-studio/skills/image-prompt-studio/references/anime-camera-framing.md)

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
