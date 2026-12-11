# 物理光色与大气控制卡

在补光、调色、压塑料感或做时段变体时挑一到两组与画面有关的词。每行的英文短语与逗号分隔词组描述同一效果，可按所选模型的写法互换。列出的短词组也可拆成自然语言，其中的词未必都是模型识别的固定标签。

## 物理光源与色偏

先定主光方向和大小，再描述天空、墙地或其他光源如何给暗部补光。相对明暗与冷暖关系通常比单独给一个颜色更能建立空间。

| 光源与规律 | 适用场景 | 英文自然语言 | Tag 词组 |
|---|---|---|---|
| 晴天三光源。暖直射光照亮受光面，开阔蓝天冷补暗部，暖地面向上反光 | 晴天街巷、沙地、浅色石墙 | warm direct sun, cool sky fill in the shadows, and warm light bouncing up from the ground | `warm sunlight, cool blue shadows, warm ground bounce` |
| 阴天漫射。云层扩大光源，压低明暗反差，缩淡投影边界 | 阴天外景、雨后近景 | soft overcast daylight with broad, faint shadows | `overcast, diffuse light, soft shadows` |
| 窗光。光从单侧窗面进入，天空光可偏冷。窗面越大、主体越近，边缘通常越柔 | 靠窗人像、室内静物 | soft cool daylight entering from a single window on the left | `window light, cool side lighting, soft shadows` |
| 烛光／火光。暖橘且近亮远暗，可与冷暮色同时入画 | 烛台近景、黄昏营火 | amber firelight falling off quickly into the cool dusk | `firelight, amber highlights, cool dusk, rapid light falloff` |
| 室内灯。亮度、软硬、色偏分别描述。白炽偏暖，部分日光灯偏黄绿，窄光谱钠灯会压缩肤色及物体色差 | 台灯、便利店、夜站台 | dim yellow-green fluorescent tubes cast narrow, hard shadows | `dim interior lighting, fluorescent lighting, yellow-green cast, hard shadows` |
| 冷光。让冷色来自可读的光源，并交代它在暗面如何衰减 | 冷白灯箱、蓝色招牌 | cool cyan light from a sign washes one side of the face | `cyan sign light, cool side lighting` |
| 荧光。受激材料可局部鲜亮，邻面只有收到足够反照时才被染亮 | 黑光下的颜料、荧光饰物 | small fluorescent markings glow under blacklight | `blacklight, fluorescent markings, localized glow` |
| 隐藏光源。通过反照、轮廓或地面亮带交代来向，让剪影主体保持较暗 | 门后灯、墙槽灯、雾里车灯 | hidden light brushes the wall and outlines a dark silhouette | `concealed lighting, reflected glow, rim light, silhouette` |

## 布光与投影纵深

区分光落在物体哪一面、阴影落在哪里。接触处和窄缝可有更紧的遮蔽阴影。太阳的投影方向在地面上近似平行，画面里会随透视收敛，适合用来标出地面的延伸方向。

| 布光与规律 | 适用场景 | 英文自然语言 | Tag 词组 |
|---|---|---|---|
| 45° 四分之三光。主光偏离正前方约 45°，保留半侧明暗 | 肖像、立体道具 | a key light forty-five degrees off camera shapes one cheek | `three-quarter lighting, side key light, facial shadows` |
| 正面光。主光接近相机方向，可见面受光较均匀 | 正面肖像、展示纹样 | even frontal light reveals the garment pattern | `front lighting, even illumination` |
| 边光。后侧窄亮边把主体和背景分开 | 深色衣物、湿发 | a narrow rim of light traces the hair and shoulders | `rim light, edge lighting` |
| 逆光。主光在主体后方，正面可能压暗成剪影 | 日落、窗前剪影 | strong backlight leaves the face mostly in shadow | `backlit, silhouette, shadowed face` |
| 底光。主光从下方打向下颌与鼻底，常见面部明暗位置反转 | 篝火旁、地面灯 | light from below catches the chin and the underside of the nose | `underlighting, light from below` |
| 反射光。暗部从墙地等表面接收较弱、带反射面色偏的补光 | 彩墙旁、沙土坡地 | pale stone bounces warm light into the shaded side | `bounced light, warm fill light` |
| 聚光。窄光束集中照亮主体或一个落点 | 小舞台、橱窗陈列 | a tight spotlight isolates the subject against the dark room | `spotlight, pool of light, dark surroundings` |
| 半影构图。遮挡使画面上半受光，下半入影，交界可随光源变柔 | 檐下立面、切过窗的落影 | the upper half catches daylight while the lower half falls into shade | `lit upper half, shaded lower half, soft shadow edge` |
| 遮蔽阴影与平行投影。压紧接触处，沿地面留下同向的长影 | 脚底、桌腿、成排路柱 | short contact shadows anchor the feet, and long parallel shadows recede along the pavement | `ambient occlusion, contact shadows, long parallel cast shadows` |

## 色域遮罩与控色

先选主色和色域，再决定要排除哪些杂色。用一整块画面里允许出现的颜色控制饱和度。保留模型规则自己的负面格式，只有模型支持且确有需要时才把排除项写到负面栏。

| 控色方法与规律 | 适用场景 | 英文自然语言 | Tag 词组 |
|---|---|---|---|
| 色域遮罩（Gamut Masking）。限制允许的色相和饱和度，明确排除闯入画面的高饱和杂色 | 降低塑料感、收拢复杂街景 | a muted palette limited to teal, warm gray, and ochre, with no vivid magenta or lime | `restricted gamut, muted teal, warm gray, ochre`，按需排除 `vivid magenta, lime green` |
| 单色或灰调配单一强调色。让饱和色集中在一个叙事物件上 | 雨夜街口的一把红伞 | a cool gray scene with a single saturated red umbrella | `cool gray palette, single red accent, red umbrella` |
| 三色搭配。定主色、辅助色和少量强调色，并交代它们各出现在哪 | 服装和布景呼应 | deep teal walls and ivory clothing, with a small vermilion ribbon | `limited three-color palette, teal walls, ivory clothing, vermilion accent` |
| 彩光加色。不同方向的光落在同一处时叠加，重叠区通常变亮，色相取决于两束光的光谱及强度 | 琥珀门灯与蓝色招牌相邻 | amber light from the doorway and blue light from the street meet in a brighter, less saturated band | `amber key light, blue fill light, additive colored lighting` |

## 视知觉与边线层级

边缘对比决定视线先落在哪里。按构图控制硬边、软边和融入背景的消失边。月夜用明暗关系和低饱和冷灰表现月光，局部颜色可随材质和环境反射变化。

| 规律 | 适用场景 | 英文自然语言 | Tag 词组 |
|---|---|---|---|
| 焦点用硬边与局部高反差，次要轮廓逐渐柔化，接近同明度处可消失 | 眼睛、关键手势、焦点道具 | crisp, high-contrast edges at the eyes, with soft and lost-and-found edges around the shoulders | `sharp focal edges, high local contrast, soft background edges, lost-and-found edges` |
| 月光可写为低饱和冷灰，小范围保留能读出的材质色 | 月夜庭院、屋顶剪影 | desaturated cool-gray moonlight catches the roof tiles | `moonlight, cool gray light, low saturation` |

## 表面材质与光学特效

明确光是穿过、进入材质后散出、反射还是在介质中重新聚束。每种效果都写在具体物体或位置上。

| 现象与规律 | 适用场景 | 英文自然语言 | Tag 词组 |
|---|---|---|---|
| 透射光。背光透过足够薄的材料，亮区保留材料自身色偏 | 树叶、薄纱、薄伞面 | backlight filters through the gauze and lights the folds from within | `transmitted light, translucent fabric, backlit gauze` |
| 次表面散射（SSS）。光在材质表层内散射，薄皮边缘可能偏暖，雪层可散出冷色 | 耳廓、指尖、新雪 | soft red light scatters through the backlit rim of the ear | `subsurface scattering, translucent ears, warm red rim` |
| 脸部三色区。局部血色与表面色有区域差异，可按具体脸部用上庭金黄、中庭红、下庭冷灰来概括 | 写实或厚涂人像 | subtle golden tones on the forehead, warmer red across the cheeks, and cool gray in the lower face | `golden forehead tones, warm red cheeks, cool gray jaw` |
| 焦散。曲面折射或反射把光聚成有形的亮纹 | 泳池底、杯边阳光 | rippling caustic bands gather on the pool floor | `water caustics, rippling light patterns` |
| 镜面反射。光滑表面出现与视线和入射角相关的高光，粗糙度会打散它 | 雨地、釉面、金属 | sharp specular reflections trace the glossy ceramic curve | `specular reflection, glossy ceramic, crisp highlights` |
| 色晕。Halation 贴着高亮边缘出现，可带色；bloom 从高亮向邻区漫开 | 逆光窗沿、夜间灯牌 | subtle warm halation hugs the bright window edge, with soft bloom around the strongest lights | `warm halation, subtle bloom, glowing highlights` |

## 大气、水雪与光变组画

先画清前中后景受光的关系；再用空气、介质和天气解释随距离变化的颜色与清晰度。

| 规律 | 适用场景 | 英文自然语言 | Tag 词组 |
|---|---|---|---|
| 常规大气透视。距离增加时，空气散射让远处对比与细节衰减，颜色向空气色靠拢 | 远山、街道尽头 | distant ridges fade toward the color of the haze, with lower contrast and softer detail | `atmospheric perspective, distant haze, soft background` |
| 反大气透视。局部薄雾或逆光集中于前景时，远坡可能比近景更清晰 | 晨雾隔着明亮山脊 | translucent fog veils the foreground while the distant ridge stays clear | `foreground fog, clear distant ridge, reverse atmospheric perspective` |
| 云影。过渡宽柔，间隔和大小呼应云团；天光照进背阴区时，地面云影可偏深冷 | 丘陵、田野、开阔城市 | broad, cool cloud shadows cross the fields, with one sunlit gap picking out the farmhouse | `soft cloud shadows, cool shadows, patchy sunlight, lit farmhouse` |
| 照亮前景法。近景受光，中景压暗，利用明暗层把主体与背景拉开 | 林缘、巷口、舞台入口 | sunlight catches the foreground leaves while the middle ground remains in shade | `lit foreground, shaded middle ground, layered depth` |
| 水面角度。光滑水面遵循反射角等于入射角，斜视时反光更强，近垂看更易见折射后的水下物 | 湖岸、浅滩、河石 | the low angle catches bright reflections, while stones show through where the view turns steeply down | `grazing-angle reflection, clear shallows, refracted stones` |
| 水下光谱吸收。水深或光路增大时红光通常先衰减，清水留下较多蓝绿光 | 下潜、水下窗景 | the deeper water loses warm reds and shifts to muted blue-green | `underwater light absorption, blue-green depth, muted reds` |
| 新雪蓝影。无遮挡的雪影接收蓝天光；厚雪缝的长光路也可散出蓝绿光 | 晴天雪坡、新雪堆 | fresh snow holds cool blue sky-filled shadows, with blue-green glow in deeper crevices | `fresh snow, cool blue shadows, blue-green snow scatter` |
| 同构图多时段。锁定机位、画幅、景别、主体与摆位，逐张替换光源方向、色偏和空气状态 | 光变组画、同景对照 | same fixed wide shot of a river bend and stone bridge in soft overcast morning light | `fixed wide shot, river bend, stone bridge, overcast morning, diffuse light` |

组画可共用骨架 `same fixed [camera angle and framing] of [subject and placement]`，每张只替换光变词组。比如 `warm low sun and long cool shadows` ↔ `low sunlight, long cool shadows`，或 `cool dusk with a warm glow in the windows` ↔ `cool dusk, warm window glow`。
