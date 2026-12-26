# 提示词工作室 · Image Prompt Studio

![秋天的木桥上，林翩翩提着裙摆往前走，身后一队白鹅紧紧跟着她](docs/images/bridge.jpg)

我挺喜欢这张里最后那只鹅的。前面的都走得好好的，就它张着翅膀，像是快跟不上了。

平时想画点什么，脑子里往往就这么一个小细节。至于人该放多大、镜头摆在哪儿、换个模型这段词得怎么写，我想留到聊的时候再决定。

所以做了这个工作室。你用中文说想法，它帮你写成能直接贴进生图工具的提示词。图出来了，也可以拿回来接着聊。

[装到 Codex](#安装) · [在网页上用](#网页版) · [模型和写法](#模型与规则)

## 我想躲在冷柜里

| 站在过道里看她 | 躲在酸奶后面看她 |
| :---: | :---: |
| ![从过道俯看林翩翩蹲在冷柜前挑酸奶](docs/images/aisle.jpg) | ![从冷柜隔板下向外看，林翩翩正伸手拿镜头前的草莓酸奶](docs/images/shelf.jpg) |

这两张都是之前用 Krea 2 跑的。后来测看图反推，我把左图发给一个新对话，没给原词，只问了一句。

> 我本来想让人感觉自己就躲在冷柜里面，哪里出了问题？

它先注意到了价签。左图能看清整排朝向顾客的价签，还能从上面看到好几层酸奶盖。拍照的人显然也蹲在过道里。

再把右图发过去，它觉得机位对了，但中间的空隙太宽，像是特意给摄影机腾了个位置。它建议把右边那摞酸奶往镜头前挪一点，挡住一部分肩膀和头发。

这次它给了我一个挺好用的判断办法。

> 把人物遮住，光看画面四周，依然能感觉自己藏在冷柜里。

你也可以直接说「只借右图的光和笔触，人物、衣服、场景都不要」。找不到原词也能聊，光凭画面猜不出确切的 LoRA、权重和种子。

## 同一题，换三种写法

《一剑听雪》这组固定了角色、种子和画风配方，换了三份提示词。点图可以放大看。

| K1 · 官方轻量扩写 | K2 · 社区写法 | 两套写法混用 |
| :---: | :---: | :---: |
| ![林翩翩在雪中平举长剑，剑尖伸出画面左侧](docs/images/snow-k1.jpg) | ![林翩翩垂下剑尖，长发和衣摆向右飘起](docs/images/snow-k2.jpg) | ![林翩翩压低身形，剑尖贴近雪地，头顶大幅留白](docs/images/snow-mix.jpg) |

我会留下中间这张。剑尖沉下去，头发却还在往后飞，像是她刚停住，风还没停。

想接着改，可以就说一句「留第二张的姿势，剑尖再低一点，别碰到雪」。要是这组有六张，其他五张照旧。

上面的六张图都是林翩翩的 Krea 2 实测图，用了自己的角色和画风素材。仓库里只放了展示图。你可以用自己的角色，也可以从一句「夏天快结束了，帮我想三个拍法」开始。

## 安装

在支持插件管理的 Codex CLI 里运行这两行。

```shell
codex plugin marketplace add cOkieeman/image-prompt-studio
codex plugin add image-prompt-studio@image-prompt-studio
```

打开新对话，选「提示词工作室」，或者直接输入下面这句。

> $image-prompt-studio 夏天快结束了，想画最后一天营业的露天泳池。给我三个拍法，先不跑图。

第一次会让你选默认模型、画幅和版数，选完接着写刚才那题。以后想换默认值，说「设置」就能再打开。快速写词和批量写词各存一套。

写词用的是当前对话模型。电脑上没装 ComfyUI 也可以用，复制到你平时画图的网站就行。

## 网页版

如果平时用 ChatGPT、Gemini 或 Grok，下载仓库源码，在根目录用 Python 3.11 或更高版本运行一次。

```shell
python -X utf8 plugins/image-prompt-studio/scripts/export_web_bundle.py
```

打开生成的 `dist/web-bundle/`，把 `00_网页端系统指令.txt` 的内容贴进项目指令，把 `01` 和 `02` 开头的两个 Markdown 文件作为参考资料上传。之后直接发题目或贴图。

支持导入 Skill 的平台也可以试试 `dist/` 下的 `image-prompt-studio-skill-sfw.zip` 和 `image-prompt-studio-skill-full.zip`。网页包使用 SFW 规则，Full 包包含 Anima V4 的全部模块。

## 下次还记得吗？

默认只记得这段对话。在桌面版说「开启创作记忆」，工作室才会在本机保存之后的创意摘要和反馈。

「这次把背景压暗一点」只改这张。「以后尽量给我留一块干净的空白」会记成偏好。比如你连续夸了两张返图里的橘红色，它下次会考虑用。夸构思、夸提示词和夸成图会分开记，同一张图里同一个细节夸两遍也只算一次。

想知道它记了什么，直接说「查看创作记忆」。可以让它「忘掉第 2 条」。关闭会保留记录、暂停读写，清空会删除本地记录并关闭。档案是明文摘要，换平台时说「带走档案」，检查后再贴到新对话里。导出过的副本要自己保管。

## 有自己的素材库

说「扫描本地」可以先看候选路径，选中才连接。也可以直接说「连接配方库」并附上目录。「查看连接」能查到现在用着哪些库，「断开配方库」会停用对应索引，原文件还在。

普通写词不会主动翻本机资料。需要核对公开角色的造型时，会按需查公开法典。想离线写，直接说「这次别联网」。

用 Soda Prompt Hub 时，说「给 Hub 分栏」就能分开复制画风和正文，NovelAI 会拆成 Base Prompt、角色栏和 UC。只要分栏无需连接 Hub。用 Antigravity 可以让 Agent 先读[技能入口](plugins/image-prompt-studio/skills/image-prompt-studio/SKILL.md)。

## 模型与规则

[光色参考卡](plugins/image-prompt-studio/skills/image-prompt-studio/references/visual-light-color.md) · [镜头与画幅](plugins/image-prompt-studio/skills/image-prompt-studio/references/anime-camera-framing.md)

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

## 导入可选规则

M2、K2、A1、N1 的正文由原仓库提供，按需导入到本地，导入目录已由 Git 忽略。在 `plugins/image-prompt-studio/` 目录内运行以下命令（Python 3.11+，仅标准库）。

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

源码入口、导入器与自撰参考卡采用 MIT。内置第三方规则保留 Apache-2.0 或 MIT 许可。[第三方来源与许可](plugins/image-prompt-studio/THIRD_PARTY_NOTICES.md)
