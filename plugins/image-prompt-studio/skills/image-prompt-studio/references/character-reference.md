# J1 · Midjourney 与 NAI5 角色参考

## 先确定需要保留什么

目标平台能稳定识别时直接写词。不能只因角色冷门断言模型不认识。已有最终底图可直接复用。只要文本时给目标稿和必要的底图草案。要制作底图时，有匹配 LoRA 先让用户选本地生成或内置生图参考重绘。只有选本地才选版本、加载对应角色和衣装差分并按工作区规范运行 Desktop。无匹配或选内置时，缺参考图就请用户贴图，有图则将它作为图像输入，用内置生图做一张，不能声称加载本地 LoRA。未经同意不向外部服务发送私人资料。无生图能力时给草案并说明。

只先做一张，检查眼睛、刘海方向、发饰、衣服结构、姿势和遮挡。贴出实图，不用 LoRA 展示图冒充。只获准做底图时在这里停下。转写目标词删除本地触发词、LoRA 权重、采样器和源模型专有语法，保留可见身份特征。底图获认可后同人物同造型可重复用，换时期重新核对。外部上传和付费生成只按用户授权范围执行。

## NAI5

做单人、脸部清晰、光线均匀、易分辨发饰和轮廓的底图。换衣可用简洁半身，同衣尽量让衣装完整。交付 Base、Character、UC，并明确 Precise Reference 的 Character 类型。沿用衣服才开 Prefer same outfit，换装关闭并清除原衣装描述。别把多人的图当独立身份绑定。授权联动 NAI Launcher 后依 NAI5 专用技能核对资源引用类型，通过 prepare_generation 的 precise_reference_refs 绑定有效图片资源并检查当前参考，不能伪造引用或把本机路径当资源编号。无法导入时请用户在角色参考槽添加该图。未获生成授权不提交。

## Midjourney

底图直接设计成目标画幅、姿势、景别、空间关系和大色块。网页附件选 Use for inspiration。Discord 使用已获授权的可访问图片链接放在英文正文之前，无链接给网页用的纯正文。不要在词里写本地路径、伪造链接或假装已经上传。参考图影响构图、颜色和内容，不能保证锁脸。
写最终画面。先写人物与明确动作，再写前后景关系、机位、光色与材质，保留少数独特特征。用具体动词，避免命令式修图说明、重复质量标签、矛盾的镜头和泄露原始私设。参数最后放，按构图给 --ar；--iw 只在实际绑定参考时按版本核实后使用。网页已选版本可省略版本号，不照搬其他版本的角色参数。
例：A woman with a copper bob catches a paper kite sagging over a rooftop railing, one hand shielding her eyes. Low view through billowing white laundry, rust-red roofs receding into sea mist, dry gouache on rough paper --ar 4:5

依据 [Midjourney 参考图](https://docs.midjourney.com/hc/en-us/articles/32040250122381-Inspiration-Images)、[版本](https://docs.midjourney.com/hc/en-us/articles/32199405667853-Version)、[NovelAI 精准参考](https://docs.novelai.net/en/image/precisereference/)。另参考 [pbotsaris 的写词指南](https://github.com/pbotsaris/midjourney-skill/blob/main/midjourney-prompting/SKILL.md)，参数以官方当前版本为准。
