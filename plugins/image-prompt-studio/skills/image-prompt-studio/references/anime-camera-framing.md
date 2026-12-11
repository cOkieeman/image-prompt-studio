# 二次元镜头与画幅防坑卡

Anima、NovelAI V5 可参考短标签，MOSS、Krea 2 可把关系写成英文自然语言。镜头词按目标模型的习惯选择，每个维度只保留能共同成立的描述。

## 四维镜头词表

| 维度 | 词 | 画面效果 |
|---|---|---|
| 垂直 | `from above`（约等于 `high angle`） | 高机位斜俯拍，可同时看见主体侧面与承托面 |
| 垂直 | `directly above` | 垂直正俯视，适合摆放在桌面或地面上的形体 |
| 垂直 | `bird's-eye view` | 鸟瞰，侧重整体空间、地面布局和尺度差 |
| 垂直 | `from below`（约等于 `low angle`） | 低机位仰视，拉出垂直高度 |
| 垂直 | `directly below` | 从正下方垂直向上看，底面占比最大 |
| 水平 | `front view` | 机位在主体正前方 |
| 水平 | `side view` / `from side` | 机位在主体侧方，头朝哪边另写 |
| 水平 | `profile` | 眉、鼻、唇、下巴形成侧脸轮廓 |
| 水平 | `from behind` | 机位在主体背后，后脑与背部主导 |
| 距离 | `extreme close-up` | 极近特写，单一细节占据画面 |
| 距离 | `close-up` | 紧裁某个部位，应指明焦点 |
| 距离 | `head only` | 画面集中在头部 |
| 距离 | `upper body` | 上半身，留出肩、臂和表情所需空间 |
| 距离 | `lower body` | 下半身，为动作、鞋袜或服装细节服务 |
| 距离 | `cowboy shot` | 大致从头到大腿中部，兼顾表情与姿态 |
| 距离 | `full body` | 从头到脚都入画，动作要留足边界 |
| 距离 | `wide shot` / `wide view` | 人物与环境同时入画，背景要有具体空间关系 |
| 特殊 | `dynamic angle` | 活跃的机位和取景，可补动作方向与前后关系 |
| 特殊 | `dutch angle` | 地平线倾斜，用于失衡、紧张或动作重心 |
| 特殊 | `foreshortening` | 近端放大、纵深方向压缩，例如向镜头伸手 |
| 特殊 | `fisheye` | 强广角弯曲，离中心越远越明显 |

英文自然语言可以补充标签难以表达的位置关系，例如把 `from above, from behind, looking back` 写成 `Viewed from a high rear angle, the subject glances back over one shoulder.`

## 画幅与构图绑定

按主体占比和动作方向选画幅，再核对实际模型或工作流支持的尺寸。人物头脸大小会随构图分配而变化。画幅错配时，模型为塞下全身或多人可能把脸压得太小，导致五官细节崩坏。

| 推荐尺寸 | 构图 | 检查 |
|---|---|---|
| `832×1216` 竖幅 | 全身、半身 | 给头顶、脚下和竖向动作留空间。全身必须看见脚时写明取景边界 |
| `1024×1024` 方幅 | 半身、面部特写 | 半身留肩臂，面部特写缩窄背景占比并指定清晰处 |
| `1216×832` 横幅 | 侧躺、双人上半身 | 顺着躯干横向留空间，给两个人的头部与手势安排各自位置 |

## 写词与修复防坑

- 侧身也要侧脸时，写 `side view, looking to the side` 或 `from side, looking to the side`。需要清晰鼻梁轮廓可补 `profile`。用户明确要求侧身看镜头时，保留该头身角度关系。
- 纯背面用 `from behind`，清掉需要看见正脸的视线与复杂表情。需要背身回眸时写 `from behind, looking back`，只描述实际转过来可见的部分。
- 局部特写用 `close-up, <body_part> focus`，按目标选 `eye focus`、`hand focus`、`mouth focus` 或 `foot focus`。如果已经切到局部，删掉冲突的全身景别。
- 远景用 `wide shot` 时同时交代具体背景和主体位置，如 `wide shot, convenience store at the far end of a narrow alley, wet pavement in foreground`。
- 复合动作示例 `foreshortening, reaching towards viewer, upper body, hand focus, dutch angle`。近手要有足够留白，手与脸都重要时尽量用错开的画面位置。
- 交付前静默核对侧脸朝向、背身应有的可见面与画幅景别。自动修正或存在重要画幅取舍时，在提示词块外用一句话交代。
