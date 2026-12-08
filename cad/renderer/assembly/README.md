# 装配体渲染器（产出台与分享页共用）

`index.html` 单文件（three 0.170.0 打包内联，不连外网），类型 `cad_assembly` 的完整视图与嵌入视图都用它。
只靠交付档的五种文件画：model.view（GLB）、drawing（SVG）、table.bom（CSV）、assembly.params、assembly.checks.summary。
不读规范对象里的内部字段，缺哪个文件就不画那一块；工程档文件（tier: engineering）不用。

- 契约：`mengos.ready` 声明 `"0.4"`、`views: ["full","embed"]`、`rerender: "in_place"`；收 `0.1` 至 `0.4` 的 `mengos.render`。
  `audience: "share"`（契约 §4.6）时 `object` 为 null，只靠宿主给的文件画，不发 `mengos.actions`。
  产出台的完整视图发一项“效果图”（png）动作，收到 `mengos.action` 时自己存。
- 侧栏：明细表；检查摘要只显示共查、通过、未过三个数；方案参数默认折叠。
  assembly.params 文件的形状是 `{params, source?}`，参数区只显示 `params`，`source`（来历）不显示。
- 三维：环视 / 漫游；颜色按明细表次序给每种零件，不在明细表里的（场景件）另用一种素色。
- 三视图：SVG 按 viewBox 给屏幕尺寸，线宽改为不随缩放的 1 像素，可滚轮缩放、拖动。

`template.html` 是源页（`__LIB__` 处内联三维部分后即 `index.html`），改动两边同改。

自测：`python3 renderer/assembly/host_sim.py WORKDIR RECEIPT.json OUT.html [full|embed] [light|dark] [share]`，
照契约 §3 的 sandbox 与内容安全策略装载并发 `mengos.render`；`share` 时 `object` 为 null、只发分享声明里 view_roles 选出的交付档文件。
