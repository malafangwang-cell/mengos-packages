# cad v2（W3 的 CAD 工具包）

> 2.10.2（工具走一遍查出的登记小缺；以 2.10.1 为底；未认证、未入册）：只补入参的数据位置声明 `"x-mengos-data": true`（17 TL-30b）和回执可引用声明，工具代码、给模型看的说明、回执、金样一字未改。① cad.compare 的 `old`、`new`，连同 cad.build 回执里的 `features`、`part`（`"x-mengos-ref": true`，17 TL-30d，不写这一处引擎仍不让引）：两次 cad.build 回执里的 `features`、`part` 可以整块引用；原来引用被退回，模型只能把整份特征表重抄。② cad.assemble 的 `formats`：同其余各栏一样可整块引用，rack.compile 给的 `assemble_args` 里带着这一栏。随之 `old`、`new` 里直接手写的数要有出处，抄错的数会被退回。registration 在 lock 内，lock 2f2a86e91ec6883e → 45781352fada9cf7，须重新认证与人签。新加 `tests/test_data_refs_2102.py`。

> 2.10.1（17 TL-30h 担保范围声明；以 2.10.0 为底；未认证、未入册）：只补显式担保范围，来源声明与判级不变。① 量出、查表处都写 `"x-mengos-warrants": ["value"]`（与缺省相同；证据门只认写过担保范围的工具为新契约，见 mengosv2 evidence/meaning.ts）：cad.build 的 measure（material 仍回显、不担保）、measure.density_g_cm3、measure.mass_g、features[].uncertain_faces、files[].bytes、part.density、part.mass；cad.check 的 checks[].actual；cad.export 的 files[].bytes、files[].sha256；cad.compare 的 changed、followed、trimmed、added、removed、part_changed；cad.assemble 的 measure、measure.mass_g、bom[].qty、bom[].unit_mass_g、bom[].total_mass_g、interference、constraint_counts、checks（仍带 derived-from /checks）、parts[].volume_mm3、parts[].size、parts[].mass_g。② cad.check：`checks[].actual` 原继承根上的量出，改为本节点显式写量出与担保（判级不变）；`verdict`、`checks[].verdict` 两层照旧不写任何关键字，继承根上的量出，担保走缺省 value。③ 回执根上不写担保范围（TL-30h 禁写）；cad.build 按行分流的 `features[]` 不写（分流节点上的担保对每种来源都生效，推断的行不该带 value；缺省已是量出 value、推断不担保）。验收在 `tests/test_warrants_2101.py`。lock 1b141546ca4596f1 → 2f2a86e91ec6883e（不含操作表 d0cfa4d0116d2fa7 → b7e262db1a69d601），须重新认证与人签。

> 2.10.0（工具契约 v3 第一期，cad 包对齐；依据 mengos-v3《04-v3工具设计方案》第 4.2 节与第七节 7.3、7.4，《07-第一期施工方案》第 3、4 步）：五件工具的 output_schema 写来源声明 `x-mengos-provenance`，证据门照声明判，不再靠 receipt-map 里按族硬写的规则（cad.build 的量出白名单搬进契约）。给模型看的文字一字未改；执行体只在 cad.build 特征表每行加一个字段 attribution，其余回执不变。
> - 写法：根上写一种来源管整棵子树，子节点覆盖；对齐表没列到的字段留在回显（宁可少证，不可错证）。生成器 `tools/make_registration.py` 的 `PROVENANCE` 表逐件列出。
> - cad.build：measure 量出（包围盒、体积、面积、质心、实体数、面数、边数、有效、孔、水密、三角面数），其中 material 回显、density_g_cm3 与 mass_g 查表；features 按行分流（设计线 2026-12-17 定甲）：每行新加 `attribution`（certain 或 uncertain，uncertain_faces 为 0 时 certain），行上写 `x-mengos-provenance-by` {field: attribution, map: certain→measured, uncertain→inferred}，管 faces、face_digest；uncertain_faces 整列量出（工具对自己工作的如实计数）；行里其余字段回显。旧回执没有 attribution，按旧版契约判，不追溯；files 下 bytes 量出；part 下 density、mass 查表、material 回显；name、plan_sha256、lines、warnings 回显（4.2 规则 5，诊断标回显）。
> - cad.check：根上写量出，verdict 不写、继承（认证 verifyAjv 与发布门 mf21Ajv 用 strict Ajv 编译 verify 指着的 /verdict，不认来源关键字）；covered、plan_sha256 与 checks 下 line、src、kind、expected、tol、reason、note 覆盖为回显，checks 下 verdict、actual 量出。
> - cad.export：files 下 bytes、sha256 量出，其余回显。cad.compare：changed、followed、trimmed、added、removed、part_changed 量出；param_diffs 回显。
> - cad.assemble（以前证据门里没有它的规则，整份按回显）：measure 量出、其中 mass_g 查表；bom 下 qty 量出（按模型摆了几处数，给了 bom 也只核对）、unit_mass_g 与 total_mass_g 查表；interference、constraint_counts 量出；parts 下 volume_mm3、size 量出、mass_g 查表；checks 量出并写 `x-mengos-derived-from: "/checks"`（三个数含入参 checks 的数，入参是数据位置，引擎按证件账判降级）。mesh、constraints、instances、files、bom_table、triangles 对齐表没列，留在回显。
> - 包清单操作表 local_edit 行加 `"attest_by": "cad.build"`（04 第 7.4 节；写法引擎线程 2026-12-17 定，引擎补认这一栏的 PR 合入前装不上）。
> - `family_version` 2.9.4 → 2.10.0。registration 与操作表都在 lock 内，lock 4f1413f9af03f215 → 1b141546ca4596f1（去掉操作表时 d0cfa4d0116d2fa7），须重跑挂证金样、重新认证与人签。新加 `tests/test_provenance_2100.py`（照对齐表逐条核解析结果，五件实跑回执每个叶子都解析得出来源，verify 指着的子 schema 不带来源关键字）。

> 2.9.7（排在 2.9.6 之后，原拟 2.9.6；引擎线程 2026-12-13 登记的二义性：孔“沿 dir 穿过 at 的这条轴碰不到零件”只给零件范围，模型看到原文后只改 z，真正越界的是 x）：只改 `builder.py` 这条报错。轴沿 x、y、z 之一时，写出越界的坐标，例如“孔轴偏出了零件：x=-72 在零件 x 范围 -30…454 之外；沿钻入方向的坐标不影响”；范围数字取到千分位。提示“孔轴要穿过零件的范围”改为“…的材料”。本机 qwen3.8-flash 定点实验（引擎线程记录里出现这条报错的 10 个现场，每个 3 次，报错原文给模型）：修好的零件，旧写法 6 个，新写法两轮分别 24 个、19 个。孔轴落在零件范围内、但那里已被前面去料挖空的一类（2 个现场），写出是哪一行挖空的、挖掉的范围，都是 0/6，未收敛，未采用。给模型看的说明、registration 文字未改，family_version 仍为 2.9.4；工具锁 5e3c3b2b3fac1eb7 → 4f1413f9af03f215（2.9.6 只改渲染器，锁同 2.9.5）。

> 2.9.6（负责人 2026-12-13 报：装配的漫游在屏幕上滑动没反应，左右键也没反应，只有上下键能走）：只改渲染器。装配体有固定样式时环视的 controls 管的就是漫游用的透视相机，每帧 `controls.update()` 把视线拉回环视中心，盖掉了漫游的朝向，所以转向（左右键、视口方向键的左右、拖动、触屏滑动）都看不出变化，前进的方向也和画面不一致。改为漫游时不调 `controls.update()`；拖动、滑动改成画面跟着手指走，与环视拖动同向。工具、lock、登记不变。

> 2.9.5（负责人 2026-12-13 选“两处都改”：线上减速器 cad.assemble 报“axis=y 与 from=top 方向不一致”，模型照提示“from= 已经定了孔的方向，axis= 可以不写”删 axis，沿 y 的轴承孔变成竖着打）：只改 `builder.py` 孔的 axis= 与 from= 方向冲突时的提示，改为两种写法都给：“沿 y 的孔要么写 axis=y、at 写孔轴上的一点 (x,y,z)、不写 from；要么写从哪个面打进去 from=front 或 from=back、不写 axis”（x 为 left/right，z 为 top/bottom）。本机 qwen3.8-flash 定点实验各 10 次：旧提示 7 次建成但孔方向全错，新提示 9 次建成、方向全对。给模型看的说明、registration 文字未改，family_version 仍为 2.9.4；工具锁 339fc6c013a96d5c → 5e3c3b2b3fac1eb7。

> 2.9.4（负责人 2026-12-09 签《送签-cad.assemble说明去方括号-20261209》，连同两处顺带改动）：线上 cad 2.8.0 一题（原拟 2.9.2，先后与 #88 的 2.9.2、#89 的 2.9.3 撞号，顺延为 2.9.4，在其上合并），模型把 plan 说明里表示“可以不写”的方括号照抄进计划，两次 cad.build 都报“‘[’无法识别”。零件计划在 2.8.1 已改；`cad.assemble` 的 layout、formats 说明还用方括号与竖线，摆位表用同一个解析器，照抄会同样报错，附带的提示又是零件计划那一句。改三处：
> - ① layout 说明照 2.8.1 的写法：可省的参数写成“可加 …”，几种取一种写成“A 或 B（二者写一个）”，`fix|put` 改为分开写两种行，`[名字:] pattern` 改为“这一行的行首可以不写‘名字:’”，加一句“下文各行里，‘可加’后面列的参数可以不写。”平面贴合的第二、三对面写明“还可加”（代码本就可省，负责人同意顺带写明）。formats 说明的 `[step, glb, csv, svg]`、`[glb]` 改为“缺省为 step、glb、csv、svg”“formats 只写 glb”。source 说明末尾重复的一句删去。
> - ② 摆位表遇到 `[`、`]`、`|` 时，报错正文照旧，提示换成摆位表自己的一句（`assembly._LAYOUT_HINTS`）；零件计划的提示不变。
> - ③ `family_version` 2.9.0 → 2.9.4（2.9.1 至 2.9.3 未改）。
> - 只改说明与报错提示，解析与装配对以前能摆的表不变。registration 在 lock 内，lock 变（c40bba1c56b96971 → 339fc6c013a96d5c），须重新认证与人签。`tests/test_operations.py` 的“去掉操作表时的 lock”随之换值；新加 `tests/test_assemble_294.py`。

> 2.9.3（负责人 2026-12-12 批“元件预览画三维”：规格库卡片页的固定件只有尺寸与接口表、没有图）：只改渲染器元件模式与加一个包内模块，四件工具、建模器、给模型看的文字、registration 都没改，lock 不变（与 2.9.2 同值），不需重跑工具认证。
> - 渲染器元件模式：固定件也画三维。有截面表示的按卡上的定值在页内拉伸（以前要有可变量才画）；宿主随 `mengos.render` 给了网页模型（`files` 里 `role: "model.view"` 或 `.glb`，带 `bytes`）就把它画在同一个三维视图里，接口照常标在上面。模型根节点的毫米→米缩放与 z→y 转轴在页内去掉，与契约同一坐标系（件自己的坐标系，毫米，z 向上）。“没有可变的尺寸”那句按有没有可变量出，不再因为不画三维才出。界面上的字照旧全由宿主给。
> - 新模块 `component_model.py`（不是工具，不进登记，不在 `tools_lock.covers` 里）：元件声明里“零件计划”表示的件，把卡上的量（与契约可变量的初始值）写成计划开头的 `let`，计划正文原样跟上，用本包的建模器建出 GLB；同一份声明逐字节相同。规格库入库时以子进程调用（`python component_model.py --in 声明.json --out 模型.glb`），预览与 `cad.assemble` 装配用同一份几何。
> - 新测试 `tests/test_component_model_293.py`。

> 2.9.2（线上减速器装配 cad.assemble 报 BAD_INPUT：螺栓、螺母 prism 不认 at，箱座、箱盖“应当是一个数，实际是 =”；本机用写计划的同款模型 qwen3.8-flash 复现，按“做不到的补工具”放宽写法；进模型文字待负责人签）：
> - 解析：一行可写几个 let（逗号、空格或分号隔开）；单独一行的 `名字 = 表达式` 按 let 读；分号当换行，行号不变。孤立的 `=` 报错时提示用 let。
> - prism 收 `at=(x,y,z)`，把整个实体平移；polygon 的 at 收 (u,v) 或 (x,y,z)（三个数时为底面中心），并认 `axis=x|y|z`（等同 plane=yz|xz|xy）。
> - hole：通孔可写 `axis=x|y|z` 或 `dir=x|y|z` 代替 dir=(…)；盲孔写 axis= 时报错要 dir=；axis= 与 from= 同写时须一致；按 from= 打孔时 at 写成点 (x,y,z) 取该面的两个坐标。沿 dir 碰不到零件时报出零件的实际范围。
> - add、cut 后面可写前面已建实体的名字（`cut inner`、`add rod head`）；`cut hole …`、`cut pocket …` 等同直接写加工；`cyl`、`union`、`sub`、`subtract`、`difference` 作别名。
> - 方向性：按名字加减已建实体是语言的新能力；其余是放宽，以前能建的计划结果不变（`tests/test_safety.py` 里“at 三个数配 from 应报错”一条随之改为四个数）。
> - 写法说明（cad.build、cad.check、cad.export、cad.assemble 共用）改五处：let 一行可写几个；add、cut 后可写实体名；prism 加 at；polygon 的 at；孔的 axis= 与点写法。registration 变，lock 变，须重新认证与人签。
> - 新测试 `tests/test_plan_relax_292.py`。

> 2.9.1（负责人 2026-12-09 定“把上限提到 1000”）：`cad.assemble` 件数上限 200 → 1000，摆位表 300 行 → 1000 行、2 万字 → 10 万字；零件计划仍是 300 行。本机实测 478 件 2.6 s、934 件 2.8 s。同版（负责人 2026-12-09 09:16 选“现在就收，地面通道线一起做”，判-10 样式固定在渲染器）：网页模型的实例节点带 `layer`、`scene`（交付档也留这两项，别的 extras 照旧去掉）；渲染器给装配体上固定样式——普通件按图层第一次出现的次序取件类配色与材质，场景件里图层名为“地面”“边界”“标线”的画成库区地面（本页生成的水泥贴图）、路缘、通道标线，其余场景件画成素混凝土；透视环视、环境光与投影、图例（图层名）；漫游有库区地面时从库区里起步，不被地面挡；选中的按钮改为 mengos 黑底。三维库内联段重打（多了 CanvasTexture 等几个名字）。同版去框（负责人 2026-12-09 11:24、11:26 提，11:43 签读屏名“前进”“后退”“左转”“右转”）：零件与装配体的视口横向铺满、不框圆角；顶部按钮去掉外框；底部操作说明去掉，视口右下角加四个箭头，按住就走，与键盘方向键同一套；手机上不显示“收起侧栏”。
>
> 2.9.0（mengosv2 设-03 §十二 第 2 阶段；S1、S2 负责人 2026-12-08 签，formats 与 source 两句按 20:52 改定待重签）：`cad.assemble` 进登记。
> - 新工具 `cad.assemble`：cad_assembly_plan → cad_assembly。零件计划与摆位表 → 装配模型（STEP）、网页模型（GLB）、明细表（CSV）、装配三视图（SVG、DXF，可分层、分组、标尺寸链）。说明文字逐字取自签过的稿，生成器是 `tools/make_registration.py`。
> - 贡献型：`base` 槽；`parts` 按 id 合并、`layout` 按行名合并。`parts`、`layout`、`views`、`dims`、`bom`、`params`、`source`、`checks` 是数据位置，可整块引用上一步工具的回执。
> - 新类型 `cad_assembly`（交付物，title 装配体，realizes multi_part_assembly，带分享声明）与 `cad_assembly_plan`（值）。
> - 渲染器合一（架构组 2026-12-08 21:04 定）：`renderer/index.html` 零件与装配体共用，升到渲染器契约 0.4，认 `audience: "share"`；`cad_part`、`cad_assembly` 都声明 `share`（看：网页模型、三视图 SVG，装配体另加明细表、方案参数、检查摘要；分享只看不下载，STEP、DXF 等产品文件不进分享，21:55 重签）。装配体按产出记录切到装配模式：侧栏是明细表、检查、参数（默认折叠）、三视图、文件，只靠交付档文件画，产出台与分享页同一份画面。三视图可在视口里放大看。完整视图加一项导出动作“效果图”（PNG）。自测用 `renderer/host_sim.py`。
> - 出文件分交付档与工程档（`tier`）；工程档（工作用 GLB、件实例表）不进分享。来历 `source` 记进方案参数文件单独一栏。
> - `cad.build` 的 base 说明改为两件共有句加单列句；non_goals 第一条改为“不做运动仿真”。包名改为“三维零件与装配建模”，加 summary。
> - 漫游与效果（负责人要求，零件与装配体共用）：方向键或 W A S D 漫游，拖动看四周，碰到零件会停下，起点按零件外框沿深度找最宽的空当；环境光照（房间环境在页内生成，不连外网）、柔和阴影、ACES 色调、地面阴影。侧栏可收起，三维视图占满。
> - 元件模式（规格库卡片页预览，架构组 12-08 定）：宿主发 `mengos.render`，`artifact.type` 为 `cad_component`，带 `component`（元件声明 cadx-component/0.2）与 `words`（界面用字，宿主给，负责人批；缺键那处不显示）。截面文字（“名字: [cut] prism (u,v)… h=式子 [off=式子]”）在页内拉伸，滑条只停在合法值上、即时生效、不发请求；可变量按它驱动的方向画强调色尺寸线并写量名；接口在原点处朝 dir 画箭头写名，成排的从 first 起每 pitch 一个、孔心离另一端不少于 first；悬停写来历。松手回 `mengos.component_values`。零件计划表示的件不出三维，只列参数与接口（宿主给了 SVG 视图就一并显示）。外框与体积对照 cad.build 的测试在 `tests/test_component_mode.py`。
> - 未尽：零件分享页不含测量摘要（规范对象不随分享发，cad.build 没有交付档的测量文件；架构组 21:12 定这一版不做）。
> - 与签稿不同的一处人看文字：cad.assemble 的 non_goals 去掉“尺寸标注”（现在能标尺寸链；non_goals 不进模型）。
> - lock 加 `assembly.py`、`assembly_draw.py`；registration 变，须重新认证与人签。

> 2.8.1（架构线 71 号审过；模型可见字负责人 2026-12-08 01:45Z 逐字确认“同意”）：线上“生成 cad，材料 HT250”一题 cad.build 回 BAD_INPUT“第 18 行第 42 个字符‘[’无法识别”。离线重放查实：plan 说明用方括号表示可省的参数（如 `chamfer c= [edges=] [(x,y,z) …]`），模型把方括号照抄进计划，多出在倒角行。改三处：
> - ① plan 说明（cad.build、cad.check、cad.export 共用）不再用方括号：可省的参数改写成“可加 …”，加一句“下文各操作里，“可加”后面列的参数可以不写。”；`[名字:] 操作` 改为“行：操作 参数…；行首可以加“名字:”给这一步起名。”；倒角、圆角按点选边改写，写明点要落在边上、圆孔口取孔口圆上的一点、不取圆心；`let` 后加“一行只写一个 let”（解析器本就拒收一行多个 let）；material 举例加 HT200、HT250、QT450；formats 说明里的 `[step, glb, svg]` 改为“缺省为 step、glb、svg；formats 与 plan 并列写，不写进 plan”。
> - ② 报错提示 `_HINTS` 加 `[`、`]`、`|` 三条（只在报错时出现）。
> - ③ 密度表加灰铸铁 HT150 7.20、HT200 7.20、HT250 7.25、HT300 7.30，球铁 QT400、QT450、QT500 7.10（g/cm³，常用工程值）。
> - 只放宽：解析与建模对以前能建的计划不变。registration 在 lock 内，lock 变，须重新认证与人签。`tests/test_operations.py` 的“去掉操作表时的 lock”随之换值。
> 2.8.1 同版带上的渲染器修（原包仓 PR #74，只改 `renderer/` 与 `tests/test_renderer.py`，不在 lock 内）：局部修改选中后页面不再跳。原先在三维里点中一处，渲染器会切到“计划”页签并对那一行调 `scrollIntoView`；窄屏上下排时整页（连带宿主页面）被拉到下面的计划列表，宿主随后画的“改这里”也跟着错位。现在点中就停在原处：不切页签、不滚整页；这一处叫什么、是哪种操作、第几行、参数（计划行去掉名字与注释，原样照写）写在三维视图左下（`#pick`，宿主里也显示，原先宿主模式下隐去）。正开着“计划”时同步高亮那一行，只在检视面板自己能滚时滚面板露出它。消息与给模型看的文字都没改。

> 2.8.0（mengosv2 EG-7 操作由包声明，规格 17 T-6，架构线格式件 17 §二，架构线 2026-12-03 20:42 定三包各带操作表、随 EG-7 同次上线）：在 cad 2.7.3 上只给包清单加 `operations` 段（操作表）。一行：`local_edit`（对象 `cad_part`，`cad.build`，`tooled`，`named-parts`，`requires` `cad-pro`）。`requires_hint` 是 mengosv2 原 pro-gate 的提示句原样搬来，一字不改。`lock.py` 照安装器 `recomputeToolsLock` 把 `operations` 追加进 lock（登记资产之后，⟨"(operations)"\0 规范 JSON\0⟩），lock `5a0749adb33ea73f` → `3999b46a1630596f`；去掉这一段算回 5a0749adb33ea73f。执行体与给模型看的文字都没改，登记资产只换 lock 值；lock 变，须重新认证与人签。在册条目由装包流程按本清单生成，不手填。验收在 `tests/test_operations.py`。

> 2.7.1（mengosv2《逐字稿-零件建模四条约束与cad.check核验接入-2026-11-21》§三，立法者批定；17 TL-21a 随 mengosv2 #1046 进 main）：cad.check 一件加核验接入声明 `verify`（件的顶层，与 `review_coverage`、`signature` 并列；位置经调度 2026-11-21 按 mengosv2 `engine/tools/certify.ts` 核定）：`for` ["cad_part"]，`input` 的 plan 为 `{"$best": "/plan"}`、expect 为 `"solids 1\nvalid"`，`predicate` 为 /verdict equals "pass"。给模型看的文字一字未改；工具代码未改，回执不变。registration 改了（`family_version` 写 2.7.1），lock 变（9c59409468000534 → 5a0749adb33ea73f），须重新认证。`tests/test_verify.py` 照 TL-21a 认证程序的几项先核一遍并实跑声明的入参；`tests/test_package.py` 的 TL6 字段白名单加 `verify`。

> 2.7.0（依据 PDF 转三维实验查实的缺口，立法者 2026-11-21“工具的问题，安排修复”；进模型文字与“整件倒角跳过个别边”“三角函数按度”“版本号 2.7.0”三点经立法者 2026-11-21 确认）：零件计划补六处缺口并改善整件倒角。**只放宽**：2.7.0-alpha.1 的 51 条金样逐字节不变、全过；以前报错的写法现在能建，以前能建的计划输出不变（cad.check 认孔一处例外，见 ⑥，是修错）。
> - ① 表达式加函数：`sin cos tan`（参数按度）、`asin acos atan atan2`（结果按度）、`sqrt abs min max`。整度数处的舍入噪声归零（`cos(90)` 得 0、`sin(30)` 得 0.5）。名字被 `let` 定义成变量时按变量读，与 2.6 同。cad.compare 的逐参数差把函数调用整体算一个值。
> - ② 新实体 `polygon n= d=|s= h= [plane=] [off=] [at=(u,v)] [angle=] [r=]`：正 n 边形拉伸，d 外接圆直径、s 对边距。
> - ③ `hole … at=(x,y,z) dir=(dx,dy,dz)`：任意方向的孔。入口为沿 dir 从零件外面来、在这条轴上碰到的第一个材料表面；斜的入口与出口按表面法线把刀具多伸出 半径×tan(夹角)（上限 tan 80°），孔口与出口不留月牙。环形阵列加 `axis=x|y|z`；按 dir= 打的孔缺省绕 z。
> - ④ `prism`/`revolve` 只给部分顶点倒圆：2.6 把尖角当 1e-6 圆角交给 FilletPolyline，一律报错；现在尖角保持尖角，圆角顶点用与两邻边相切的圆弧（`builder._partly_rounded_wire`）。全部顶点倒圆仍走原写法。
> - ⑤ 圆角、倒角按点选边：`fillet r=3 edges=vertical (0,0,5) (120,60,5)`，每个点取 edges= 选出的边里离它最近的一条；离最近的边超过 1 mm、或两条边一样近（棱的交点）报错。给了点的行 scope 为 local。
> - ⑥ cad.check 认孔：同一圆柱面上轴向不相接、中间隔着材料的两段算两个孔（2.6 把左右两侧同轴同径的盲孔并成一个通孔，holes 少计）；中间是空腔的（孔穿过型腔、抽壳件两壁）照旧算一个。
> - ⑦ 整件倒角（chamfer 按 all、vertical、面名选边且没给点）一次倒不了时，二分找出容不下的边（含“各自倒得了、一起倒不了”的一对里靠后的那条），跳过它们并告警，告警列出没倒的边的中点。至多跳过选中边的四分之一，试倒至多 48 次（按次数封顶，结果确定）；超过或跳过后仍倒不了，照旧报错。圆角不跳过。
> - 进模型文字：只改 cad.build、cad.check、cad.export 共用的 plan 说明六处（函数、部分顶点倒圆、polygon、dir= 孔、按点选边与整件倒角跳过、环形阵列 axis=），`family_version` 2.6.0 → 2.7.0；其余文字一字不改。registration 在 lock 内，lock `3625f3c31608de88` → `9c59409468000534`（四件同值），须重新认证。
> - 测试：`tests/test_plan_gaps.py` 65 条（在 2.7.0-alpha.1 上 51 红；14 条绿的是对照：照旧报错、照旧不变的写法）；金样加 13 条（64 条；新加的 10 条在 2.7.0-alpha.1 上红，3 条为对照）。`test_assembly.py` 的 lock 守卫不再钉死 2.6 的值。

> 2.7.0 同版带上的渲染器加选（来自包仓 PR #33，原拟 2.6.3，未单独出版；调度 2026-11-21 定并入 2.7.0）。只改 `renderer/` 与 `tests/test_renderer.py`，不在 lock 内，不影响认证：mengosv2 立法者 11-18 定多处选区的修饰键为 Ctrl / ⌘（计划面板 Shift 照旧），CAD 一次至多 3 处，三维里也能加选。
> - **三维加选**：按住 Ctrl（Mac 上 ⌘）点模型上的面 = 把产生它的特征加进选中，再点一次去掉，至多 3 处；不按修饰键照旧单选。
> - **计划面板**：Ctrl / ⌘ 与 Shift 同为加选。
> - **消息**：修饰键（或 Shift）加选时 `mengos.select` 带 `additive: true`，`handles` 仍是当前选中的全部；宿主据此连着加、不弹确认浮条（mengosv2 局部追问 S2）。不带修饰键的消息与 2.6.2 逐字段相同。
> - 页面提示改为“按住 Ctrl（Mac 上 ⌘）点模型或点行可以加选，计划里按住 Shift 也行，至多 3 处”。
> - `tests/test_renderer.py` 加 4 条（在 2.6.2 上红）。

> 2.7.0-alpha.1（装配工具第 1 阶段原型；mengosv2《立项-CAD装配工具-2026-11-16》§九 第 1 阶段，立法者 2026-11-19 裁）：加 `assembly.py`（`cad.assemble` 原型）、两道题的人手写装配计划 `samples/assembly/`、`tests/test_assembly.py`（46 条）与读数脚本 `tools/assembly_readings.py`，用法与读数见 §11。**只做包内离线验证：不进登记、不接引擎**。`assembly.py` 不在 `tools_lock.covers` 内，lock 仍为 `3625f3c31608de88`，四件旧工具的版本与输出都不变，不需重跑认证；registration.json、cad_tool.py、builder.py、geometry.py 一字未改。content_hash 随新文件变化。

> 2.6.2（渲染器修卡死；只改 `renderer/`，工具代码、登记与 lock 都不变，lock 仍为 `3625f3c31608de88`，不需重跑工具认证）：
> - **按需绘制**：去掉常驻 `requestAnimationFrame` 循环。只在视角变化（OrbitControls `change`，含阻尼收尾）、缩放、尺寸变化、主题与配色变化、数据到达、剖切与边线切换时画一帧，同一帧里的多次请求合并成一次；“处理中”呼吸动画进行时才连续绘制。去掉 `preserveDrawingBuffer`（本页不读回像素）。静置时主线程不再被占满。
> - **WebGL 上下文丢失**：监听 `webglcontextlost`（`preventDefault`）与 `webglcontextrestored`（材质重编译、重画）。浏览器同时开的三维视图过多（Chrome 约 16 个）而收回本页上下文时，三维区显示“点这里重新显示”，点了换一块新画布重建，场景与视角保留；不再变白不恢复。
> - **不取外网资源**：去掉 Google 字体，改用本机字体栈；three.js 0.170.0（只打包本页用到的名字 + GLTFLoader + OrbitControls）与 JSZip 3.10.1 随页内联，不再从 jsdelivr/cdnjs 取。外链样式表连不上会挡住发 `mengos.ready` 的脚本，外链脚本连不上三维区空白；现在页面里没有外链。内联段由 `renderer/build_vendor.mjs` 生成：按 npm 发布包 sha256 核对（three `4a608a355dcaba72e0e5383cdc814303f5b6060b43c238cdf6932dceb699238d`，jszip `5117f4a2a645aeb307bf3b829c575ad58135cc97e75291e594532ab5b5b21b23`），esbuild 0.24.0 压缩，`--check` 可复核逐字节一致。代价：`renderer/index.html` 由 51 KB 变为约 736 KB（gzip 约 191 KB）；原先每次打开要从公共 CDN 取约 2.8 MB（three.js 未压缩版、扩展、JSZip、字体分片）。
> - 加 `tests/test_renderer.py`（5 条，在 2.6.1 上红）。

> 2.6.1（修 2.6.0 不能安装）：cad.compare 登记样例里的两个质量写成了整数值浮点（`1254.0`、`1395.0`）。lock.py（Python）规范化写成 `1254.0`，引擎安装器（JS `JSON.stringify`）写成 `1254`，安装器重算 lock 得 `3625f3c31608de88`，与包里写的 `4af64ad614891a58` 不符，按 TL-25a 拒装。改为整数 `1254`、`1395`；加包内测试 `test_registration_has_no_integral_floats`（在 2.6.0 上红）。工具行为、输出、金样都不变；registration 在 lock 内，lock 随之变，见 PR。2.6.0 未在任何环境装上过。

> 2.6.0（mengosv2《执行令-局部追问-cad包补强-2026-11-12》K1–K14；设计《局部追问 r9.2》§五 C1–C9；终审 M7；交互定稿 #728）：给“只改零件里的一处”补包内的东西。**只放宽**：只加输出字段、告警与一件新工具；2.5.2 已有的输出字段逐字节不变，35 条金样一字未动、全过（`tests/test_local_edit.py` 拿 2.5.2 的实跑输出逐样件比对：STEP、STL、3MF、SVG、DXF 的 sha256 不变，GLB 去掉新加的 `extras.faces` 后逐字节相同）。
> - **K1 行行有名**：cad.build 对无名的特征行（实体、加工、圆角、倒角、抽壳、阵列、镜像）出告警 `{line, code: "unnamed_feature", feature: "chamfer#1", message}`，排在原有告警之后；plan 的说明由“想以后还能改的特征都写上名字”改为要求。只告警，不拒收（拒收留到大版本）。
> - **K2、K11 全行表**：输出加 `lines`，计划里每一行一项 `{line, name?, op?, kind: feature|declaration|modifier|copy|comment, feature_id?, selectable, why_not?, scope?}`；`let`、`material`、`units`（具名也一样）为 declaration、不可选；每个特征行恰好对应一个特征 id。特征表每项加 `selectable` 与 `why_not`（`unnamed`；0 面特征仍可选，`faces = 0`）。另加 `part: {material, density, mass}`。
> - **K3 阵列与镜像分组**：pattern、mirror 行加 `group: {kind, source, instances}`（instances 含源特征）；GLB 里复制出来的面带实例号（源特征本身是实例 0，面归源特征那一行）。
> - **K4 面摘要**：特征表每项加 `face_digest`：名下各面的 `[曲面键, 面积]`，按键排序，面积 3 位小数；曲面键沿用 `builder.surface_key`，文字形式见 `builder.face_key_text`。
> - **K5、K11、K14 新工具 `cad.compare`**：两份特征表（`old`、`new`）→ `{changed, followed, trimmed, added, removed, part_changed, param_diffs}`。计划行（只看代码部分，注释与空白不算）变了算 changed，行没变、曲面键集合变了算 followed，只有面积变了算 trimmed；`part_changed` 报材料、密度，质量只在密度变了或有无质量变了时列出（几何变化带来的质量变化不算）；`param_diffs` 逐个参数给前后值，原样取自计划行（如 `{name: boss, param: d, before: "60", after: "70"}`，位置参数记 arg1、arg2…）。不建模、不读几何；旧表缺 `face_digest` 或 `part` 时回 BAD_INPUT，提示先用当前版本重建一次。登记动词 check、入参类型 `cad_feature_table`、产物类型 `cad_diff`（新声明的两个值类型），不声明 review_coverage；`cad_diff` 没有别的工具产出、普通任务也不要它，所以不进普通 run 的选择管线。
> - **K6、K12 依赖与作用范围**：特征表每项加 `refs`（`edges=名`、`pattern 名`、`mirror 名`）与反向 `referenced_by`，只是下限；加 `scope`：shell 与按 all、vertical、面名选边（含缺省 all）的圆角、倒角为 global，其余 local。
> - **K7、K13 面一级**：特征表每项加 `uncertain_faces`（键里含面积的面，即非平面、非圆柱面）；GLB 每个特征节点的 `extras.faces` 列出名下各面 `{tris: [起, 数], face_key, uncertain?, instance?}`，渲染器据此带出点中的面。
> - **K8 局部补丁形状**：registration.json 顶层加 `local_patch {tool_id: cad.build, field: plan, schema, description}`，schema 为 `{lines: string[]}`，每行必须是“名字: 操作 …”；随登记进 lock，换包版本即换形状。
> - **K9 按行合并的金样**：`tests/fixtures/local/merge_goldens.json`，底稿 + 补丁行经 `contribution_ref.merge` 合并后与手写完整计划逐字节相同，建模输出也逐字节相同；覆盖原位替换、末尾追加、全角冒号、中文名、带点的名字。合并本身未改。
> - **K10 渲染器**（锁外）：两步选中、计划面板 Shift 加选至多 3 行、不可选行灰显与 `mengos.select_denied`、处理中颜色呼吸（`mengos.busy`）、改动标注（`mengos.marks`，渲染器契约 v0.2；只标正显示的这一步，到时闪一下）、三维少文字，见 §7。
> - 金样追加 16 条（K1、K2、K3、K6、K7、K12 的建模金样与 cad.compare 的 7 条：调研 §3.1 法兰五例、旧表缺摘要、改材料），共 51 条。cad_dsl.py、checker.py、pyproject.toml、uv.lock 未改；不引新依赖。lock 与 content_hash 见 PR。

> 2.5.2（mengosv2 立法者 2026-11-09 批准；依据 `实验-工具描述规范-2026-11-09` TD-23）：只改 cad.check 的 `expect` 参数说明——原说明只举了 6 类期望的写法，模型会自造 `centroid` 之类执行器不认的写法；现在 12 类（bbox、fits、volume、area、mass、com、solids、valid、watertight、holes、hole、feature）各给一个可照抄的样例，样例逐条用 `checker.run_checks` 离线解析过（见 PR 描述）。执行逻辑与其它工具的说明未改。说明文字在 registration.json（由 `tools/make_registration.py` 生成），registration 在 `tools_lock.covers` 内，所以 lock 从 `2a4efb009363fc73` 变为 `7ac22328b400cf72`（cad.build、cad.check、cad.export 三件同一个值，随族走），须重新认证；content_hash 随之变化。

> 2.5.1（mengosv2 执行令-2026-11-05-PLAN声明书与F环清单交互 支 T）：包清单加显示名 `title`「三维零件建模」与 `tool_titles`（`cad.build`「建三维零件模型」、`cad.check`「核对零件尺寸与特征」、`cad.export`「导出零件加工与图纸文件」）。两字段只供界面显示（声明书、商店），不进工具选择，也不进给模型看的任何文字；不在 `tools_lock.covers` 内，lock 不变（工具版本与认证继承），只有 content_hash 变。工具代码与 registration.json 未改（其中 `family_version` 仍写 2.5.0）。

> 2.5.0（产出规则 支 B，第二单；17 TL-30a v0.2.62，设计 `产出不受模型输出长度限制` r8 §五）：cad.build 接入贡献型声明，让零件计划可以分多次写、由引擎按行合并，不再要求模型一次输出整份计划。**只放宽、不收紧**，所以升小版本；只改登记（input_schema 与说明），**工具代码未改**：
> - cad.build 顶层加 base 槽（`x-mengos-base`）；`plan` 标 `x-mengos-merge`，mode 为 named-lines，行名正则 `^\s*([A-Za-z_\u4e00-\u9fff][A-Za-z0-9_\u4e00-\u9fff.]*)\s*[:：]`（恰一个捕获组，与计划解析器认的行名一致，全角冒号也认）。cad.check、cad.export 的 schema 不动。
> - 必填放宽：`if {required:[base]} then {required:[base]} else {required:[plan]}`。不带 base 时与 2.4.4 的校验口径逐键相同（`tests/test_contribution.py` 比对 2.4.4 schema 的 sha256），带 base 时 plan 只写改动的行。
> - **分次写的约定**（写进 plan 的说明，也是引擎合并语义的结果）：带名字的行与上一版同名 ⟹ 整行替换、留在原位；新名字 ⟹ 追加在末尾；不带名字的行（material、units、let、fillet、chamfer、pattern、mirror、shell，以及注释行、空行）一律追加在末尾，不替换已有的行；追加的 let 只对其后的行生效。想以后还能改的特征都写上名字。
> - **空行名与注释的读数**（实跑，`tests/test_contribution.py`）：`# 注释` 行、行尾注释、空行、全角冒号的行名，cad.build 都接受；**只有名字、没有操作的行（如 `h1:`）被拒**（BAD_INPUT「缺少操作名」，报行号）；同名两行被拒（「名字已经用过」，所以合并才按名字替换）；重复的 material、let 无害。因此 cad 的约定是不留空行名：cad 没有"空槽中间版本"，合并与运行不受影响，只是引擎没有空槽可以定向。
> - 包内预检加三项：标注合法（行名正则恰一个捕获组）、base 槽唯一、引擎合并金样（`tests/fixtures/contribution/`，引擎自己的夹具逐字节拷贝，其中含 named-lines 相关条目；来源 commit 与 sha256 见其 `SOURCE.json`）；另核行名正则与计划解析器在全部样例与金样的每一行上读法一致。合并代数的 Python 参照实现 `tests/contribution_ref.py` 与 document 包同名文件逐字节相同。变异读数见 `tests/MUTANTS.md`。
> - 版本：lock `2a4efb009363fc73`，须重新认证。既有 35 条金样与确定性测试逐项照旧通过。

> 2.4.4（W-11，17 TL-16c v0.2.32）：cad.export 的输入类型改为“或”：`in_types: []`、`in_any: [cad_plan, cad_model, cad_part]`——它要的是建模计划或三维模型二选一（input_schema 无 required）。按旧形状这三个类型会被 PLAN 的路径搜索读成“全都要”，导出就走不通。cad.check 的 `[cad_plan, cad_spec]` 两个都必填，不变。工具代码未改；registration 改了，lock 变（d4d06bdf0e22b172），须重新认证。本容器无 cadquery，执行类测试未跑；登记与包自检 12 项过。

> 2.4.0（检查点 P 后）：计划里的工程记号按规范读——数前的直径记号 Φ φ Ø ø ⌀、数后的 ° 与 mm 都去掉再解析（只在代码部分，注释照旧）；无法识别的 ±、Φ、° 等给出提示；给模型看的语法说明加一句“数只写数”。起因是检查点 P 的真模读数：五件里四件卡在 Φ、° 上。解析器改了，工具版本（lock hash）随之变化，须重新认证。金样加两条（35 条）。
>
> 2.3.1（检查点 O 后，只改包、不改工具版本）：① 加金样运行入口 `tools/run_golden.py`（WP-W6 §2；经进程入口与信封调工具，certify 的 ③ 不再 SKIPPED）；② 渲染器按渲染器契约 v0.1 改写为正式渲染器（数据经 postMessage 由宿主传入，不取网络数据；三维库从 CDN 按需加载，失败不影响其他面板）。lock hash 仍为 57b5fde1468f0266，认证按工具版本，不受影响（TL-25）。
>

> 状态：**安装包 2.4.3**。相对 2.4.2：给模型看的文字不再出现工具名（工具开发者指南修订草案：说明里点名别的工具，选择模型会被带去调那件）——cad.export 的 object 说明改为“要导出的三维模型（cad_model）；也可以直接给建模计划 plan，二选一”，导出入参的四条报错同改；plan 的上限句（行数、行长、特征数、尺寸）由 cad.build 扩到 cad.check、cad.export 的 plan 说明（三件读同一种计划）；`tools/make_registration.py` 补齐 2.4.1、2.4.2 的手改，重新生成即得本版登记。registration 与 cad_tool.py 改了，lock 变（f44a8c04988e9da0），须重新认证。本容器连不上 PyPI，全量测试未跑（施工方按测试命令跑）；登记、选择金样、覆盖检查已过。
>
> 2.4.2 相对 2.4.1：cad.export 的输入类型加 cad_model（派生下载按交付类型 cad_model 查导出工具，W-6 T3 读数 404）。registration 改了，lock 变，须重新认证。2.4.1 相对 2.4.0：给模型看的 plan 说明补上行数、行长、特征数与尺寸上限（17 TL-16b 正面约束）；constraints 加 max_line_chars；渲染器认 `chrome:"host"`（渲染器契约 v0.1）。registration 改了，lock 变，须重新认证。2.4.0 的说明：**已自测**（84 项通过）。2.3.0 的说明：相对 2.2.1：① 完整计划语法写进给模型看的登记资产（检查点 L 裁决 §2.2，立法者 2026-10-08 11:46）；② 新增 revolve、sweep、helix 三种实体，prism 支持顶点圆角 (u,v,r)、smooth 光滑轮廓与 twist 扭转，pattern 新增 grid，新增 mirror；③ cad.export 可接 cad.build 的产出记录（object），输入类型加 cad_part；④ 表达式里的 `a-b` 按减法读（名字里不再允许连字符）。工具版本（lock hash）随之变化，须重新人签。覆盖面实测见 `实验/exp-cad-coverage/REPORT.md`。2.2.1 的状态说明：2.2.0 已在检查点 G 前装入；2.2.1 修包侧三处。
> 依据：kernel-spec 17 章（TL-6 登记资产、TL-8 执行器、TL-10 引擎与执行体分工、TL-12 认证自检、TL-16 至 TL-22 能力声明与审核工具）；WP-W0 拟定条款 TL-9a（工具产出文件，见 §6）；WP-W6 拟定条款 TL-25 至 TL-27（安装单位、两级审批、形态与类型的绑定）。
> 产出物渲染原型：claude.ai 上的"CAD 产出物台"页面，数据全部由本包实际生成。

## 1 选型

| 方案 | 结论 | 理由 |
|---|---|---|
| build123d 0.13（OCCT 8.0，pip 安装） | **采用** | 与 FreeCAD 用同一个 OpenCASCADE 内核，B-rep 精确；pip 安装、无界面运行，不需要部署整套 FreeCAD（旧 T4 冒烟就卡在本机没有 FreeCAD）；API 清楚，导出 STEP、SVG、DXF 齐全 |
| FreeCAD（现行） | 替换 | 部署重；无头运行麻烦；导出的确定性难控 |
| CadQuery | 备选 | 能力与 build123d 相当，同一内核；build123d 的拓扑选择与导出接口更顺手 |
| 让模型直接写 build123d / CadQuery 代码 | 否决 | 公开基准上，前沿模型直接写 CAD 代码的成功率仍然很低；而且执行任意代码要沙箱，违背 T1"同输入同输出、无副作用"。与 calc v2 的教训相同：让模型写它写得稳的形式，执行保持确定 |

**做法**：模型写一份行式的**零件计划**（§3）。工具只认白名单语法、不执行代码，按计划逐行建精确实体，再测量、核对、导出。

## 2 五件工具

一个执行体，五件工具。全部申报 T1，effect = none，执行器为 process。信任类由立法者签字决定，申报不生效（TL-13）。

| 工具 | 动词 | 输入 → 产物类型 | 用途 |
|---|---|---|---|
| `cad.build` | generate | cad_plan → cad_part | 计划 → 精确实体。返回测量值、特征表、警告，以及文件（缺省 STEP + GLB + SVG） |
| `cad.check` | check | cad_plan + cad_spec → verdict | 按期望清单逐条判 pass / fail / unknown，给总判定。审核工具，`review_coverage.by_predicate = cad_model_meets_spec` |
| `cad.export` | convert | cad_plan → cad_file | 导出指定格式 |
| `cad.compare` | check | cad_feature_table → cad_diff | 比较改前、改后两份特征表（2.6.0）。不建模；供局部修改的服务端在 run 外调用 |
| `cad.assemble` | generate | cad_assembly_plan → cad_assembly | 把几种零件按摆位表装成整机：明细表、干涉检查、装配模型与三视图（2.9.0），见 §11 |

原先设想的 `cad.measure` 并进了 `cad.build`：build 总是返回测量值；`formats: []` 时就是只测量、不出文件。

**类型**（声明在 `mengos-package.json`，经安装器入册；引擎不含这些名字）：

| 类型 | 上位 | 种类 | 说明 |
|---|---|---|---|
| `cad_model` | — | 交付物 | 三维几何实体模型。`realizes: [assembly_model]`，即实现码本的这个形态（TL-27 拟定）。渲染器：完整视图是产出台，嵌入视图是三视图 SVG |
| `cad_part` | cad_model | 交付物 | 单个零件，继承上位的 realizes 与渲染器。cad.build 只产出它（TL-16：登记在真正支持的类型上） |
| `cad_assembly` | cad_model | 交付物 | 装配体（2.9.0）。`realizes: [multi_part_assembly]`；继承 cad_model 的渲染器，按产出记录切到装配模式；带 `share` 声明 |
| `cad_assembly_plan` | — | 值 | 装配计划：若干零件计划与一张摆位表 |
| `cad_plan`、`cad_spec`、`cad_file` | — | 值 | 计划、期望清单、导出的文件 |

`verdict` 是平台类型，本包只引用。

**无状态。** 每次调用都从计划重建。建模是确定的，一般零件 0.1–0.5 s，所以不需要在调用之间保存模型。

**描述只写目标，不写实现**（立法者 2026-10-03，检查点 F 裁决 §4）：登记资产里给模型看的文字，即 input_schema 的说明、能力声明的例子与不做的事，只说"能做出什么、解决什么问题"，不写用了哪个几何库、代码怎么组织。
- 2.2.0 把 cad.build 的说明从"建精确实体（OCCT B-rep）"改为"做出可以加工或 3D 打印的三维零件"；
- 去掉了能力声明里的几何内核版本。

实现细节只写在本 README 里。历史上 CAD 工具按"FreeCAD 与代码结构"来描述时，选择和调用都容易失败；改成按"产出 CAD 零件、几何体"来描述后，就容易成功。

## 3 零件计划

一行一个操作。`#` 后是注释。单位 mm，**x 向右、y 向后、z 向上**。

```
# L 形支架
material 6061-T6
let t = 10
base: box 120 60 t
wall: add box 120 t 50 at=(0,50,0)
m1: hole d=8.5 at=(20,25) from=top through cbore=(14,5)
pattern m1 linear n=4 dx=80/3
s1: slot w=8 l=24 at=(60,32) from=back through
rib: add prism (10,10) (50,10) (50,50) h=6 plane=yz off=0
pattern rib linear n=2 dx=114
fillet r=3 edges=vertical
```

**语法。**
- `[名字:] 操作 参数…`。参数可以是位置参数，也可以是 `键=值`。
- 值可以是：
  - 数或表达式：`+ - * / %`、括号、`pi`、`let` 定义的变量，以及函数 `sin cos tan`（参数按度）、`asin acos atan atan2`（结果按度）、`sqrt abs min max`（2.7.0）；
  - 括号元组，如 `(20,25)`；
  - 单词，如 `top`、`through`。
- 全角括号、逗号、冒号、等号和 `×` 会自动规范化（`×` 按 `*` 读）。
- 数前的直径记号 `Φ φ Ø ø ⌀`、数后的 `°` 与 `mm` 解析前去掉（2.4.0）：`d=Φ25`、`angle=38°`、`h=12mm` 分别等于 `d=25`、`angle=38`、`h=12`。
- 上限：300 行，每行 400 字符，最多 400 个特征，单个尺寸 0.01–10000 mm。

**名字就是特征的句柄。** 倒角、阵列、核对都靠名字引用特征，界面点选也靠它定位到计划行。没有命名的特征自动编号为 `fillet#1` 这样的形式。**特征行都要写名字**（2.6.0）：没有名字的特征行收到 `unnamed_feature` 告警，以后也不能单独改它（`#` 是注释符，`fillet#1` 在计划里不是句柄）。

### 3.1 操作

| 操作 | 写法 | 说明 |
|---|---|---|
| `units` | `units mm` | 目前只支持 mm |
| `material` | `material 6061-T6` | 用于算质量。密度表见 `builder.MATERIALS`（6061、7075、Q235、45、304、316、TC4、ABS、PLA、PETG 等）；不在表里的给警告，不算质量 |
| `let` | `let w = 80` | 定义变量，此后的行都可以用 |
| `box` | `box L W H [at=(x,y,z)]` 或 `box l= w= h=` | `at` 是最小角点 |
| `cylinder` | `cylinder d= h= [axis=z] [at=(x,y,z)]` | `at` 是底面圆心 |
| `cone` | `cone d1= [d2=0] h= [axis=] [at=]` | 圆台或圆锥 |
| `sphere` | `sphere d= [at=]` | `at` 是球心 |
| `prism` | `prism (u,v) (u,v) … h= [plane=xy\|xz\|yz] [off=]` | 多边形拉伸。xy 面上的点是 (x,y)，沿 +z 拉伸；xz 面上的点是 (x,z)，沿 +y 拉伸；yz 面上的点是 (y,z)，沿 +x 拉伸。`off` 是起始平面的坐标。点的绕向不限 |
| `polygon` | `polygon n= d=\|s= h= [plane=] [off=] [at=(u,v)] [angle=] [r=]` | 正 n 边形拉伸（2.7.0）。d 外接圆直径，s 对边距，给一个；at 为中心；平面与拉伸方向同 prism；angle 为第一个顶点从 u 轴转过的角度，缺省第一个顶点在 +u；r 给各顶点倒圆 |
| `gear` | `gear m= z= width= [alpha=20] [bore=] [at=]` | 标准直齿渐开线齿轮：齿顶高 m，齿根高 1.25m。不建根切与齿根圆角（z < 17 时与实际加工件有差别） |
| `add` / `cut` | `add box …`、`cut cylinder …` | 把一个基本体并上去，或减掉 |
| `hole` | `hole d= [at=center\|(u,v)] [from=top] through\|depth= [cbore=(D,深)] [csk=(D,角度)]` | 从某个外表面向里打孔。`(u,v)` 的取法：top/bottom 是 (x,y)，front/back 是 (x,z)，left/right 是 (y,z)。任意方向（2.7.0）：`hole d= at=(x,y,z) dir=(dx,dy,dz) through\|depth=`，at 为孔轴上一点，不写 from |
| `pocket` | `pocket rect w= l= [r=] [angle=]` 或 `pocket circle d=`，加 `at= from= through\|depth=` | 型腔 |
| `slot` | `slot w= l= [angle=] at= from= through\|depth=` | 长圆槽，l 为总长 |
| `fillet` / `chamfer` | `fillet r= edges=…`、`chamfer c= edges=…` | 选边方式见 3.2 |
| `shell` | `shell t= [open=top\|…\|none]` | 抽壳，向内偏置 |
| `pattern` | `pattern 名字 linear n= dx= [dy=] [dz=]` 或 `pattern 名字 circular n= center=(u,v) [angle=360] [axis=x\|y\|z]` | 阵列一个已命名的加料或去料特征。环形阵列绕过 center 的轴：去料特征为其加工方向，加料特征与按 dir= 打的孔为 z；写 axis= 时绕该坐标轴（2.7.0）。`pattern 名字 grid n= m= dx= dy=` 为 n×m 网格（2.3.0） |
| `mirror` | `mirror 名字 plane=yz\|xz\|xy [off=]` | 镜像一个已命名的加料或去料特征（2.3.0） |
| `prism` 扩展 | 点写 `(u,v,r)` 给该顶点倒圆（2.7.0 起可以只给部分顶点）；加 `smooth` 为过各点的光滑闭合曲线；`twist=度` 为拉伸中绕平面原点的扭转 | 2.3.0 |
| `revolve` | `revolve (r,z) (r,z) … [angle=360] [axis=z] [at=]` | r ≥ 0 的轮廓绕轴回转；点可写 (r,z,圆角半径)（2.3.0） |
| `sweep` | `sweep d= (x,y,z) (x,y,z) … [r=] [id=]` | 圆截面沿折线路径扫掠，r 为拐角弯曲半径，给 id 为管（2.3.0） |
| `helix` | `helix d= pitch= h= wire= [axis=] [at=] [hand=right\|left]` | 螺旋弹簧，d 为中径（2.3.0） |

### 3.2 选边与加工入口

**选边** `edges=` 可以是：
- `all`；
- `vertical`：平行于 z 的边；
- `top`、`bottom`、`front`、`back`、`left`、`right`：零件该侧最外平面上的边；
- 特征名：归属该特征的边。一条边归它两侧面中**较晚产生**的那个特征。所以凸台的顶边和根部边归凸台，后来打的孔的孔口边归那个孔。

圆柱等曲面的接缝边不参与倒角。

**按点选边**（2.7.0）：`fillet r=3 edges=vertical (0,0,5) (120,60,5)`。每个点 `(x,y,z)` 取 `edges=`（缺省 all）选出的边里离它最近的一条；点要落在边上，取棱的中点最稳妥。离最近的边超过 1 mm，或有两条边一样近（如三条棱交汇的角点），报错。

**整件倒角跳过个别边**（2.7.0）：chamfer 按 all、vertical 或面名选边（没给点）而一次倒不了时，跳过容不下这个尺寸的边并告警；至多跳过四分之一，否则照旧报错。圆角不跳过。

**加工入口。** `from=top` 等面名先按包围盒确定方向，再沿这个方向在 `at` 处找第一个碰到的材料表面，孔口就落在那里。所以在 L 形件上 `from=top` 打孔，孔口在底板的真实上表面，而不是悬在立板顶的高度。
- `depth=` 从入口量起；
- `through` 一直贯穿到零件另一侧；
- 若 `at` 处沿方向没有材料，`depth=` 报错（例如正对一个已有的孔）。

### 3.3 出错

所有错误都是结构化的 `BAD_INPUT`，带行号，多数带提示：

```json
{"code":"BAD_INPUT","line":1,"message":"第 1 行（box）：“w”不是数，也不是已定义的变量","hint":"变量先用 let 定义，例如：let w = 80"}
{"code":"BAD_INPUT","line":2,"message":"第 2 行（fillet）：圆角 6 做不出来：尺寸大于相邻面能容纳的范围（选中 12 条边）","hint":"这组边能做的最大圆角约 r=4.97"}
```

以下情形同样报错，不会默默产出一个错的零件：
- 去料切空了零件；
- 几何无效；
- 抽壳过厚或没有生效。

去料没切到材料、零件变成多个不相连的实体时，给出警告。

## 4 期望清单（cad.check）

与计划用同一种行语法，一行一条：

```
bbox 120 60 50                       # 外形尺寸 x y z，缺省 tol=0.01
fits 220 220 250                     # 能放进这个包络（允许换方向）
volume 123524 rtol=0.001             # 体积 mm³（缺省 rtol=0.001；也可写 tol= 绝对值）
mass 1.254 kg rtol=0.01              # 质量（g 或 kg）；计划没写材料 ⟹ unknown
mass max=300                         # 上下限：max= / min=
com (60,40.03,15.71) tol=0.1         # 质心
solids 1
valid                                # B-rep 有效
watertight                           # 网格水密
holes 4 d=8.5                        # 直径 8.5 的孔有 4 个
hole d=8.5 cbore=(14,5) at=(20,25) through    # 存在这样一个孔；可写 axis= depth= csk=(D,角) blind
feature boss                         # 这个特征还在零件上
```

**判定规则。**
- 只依据测量值，不依据计划文字。
- 单条结果是 pass、fail 或 unknown。总判定：
  - 有 fail 就是 fail；
  - 否则有 unknown 就是 unknown；
  - 都不是则为 pass。
- `covered = (verdict ≠ unknown)`，对应 TL-22 的"覆盖范围外"。

**孔的识别。**
- 孔指一整圈的凹圆柱面。同轴相接的圆柱面和圆锥面合成一个孔，较大的圆柱记为沉头，圆锥记为锥口。
- 同一圆柱面上轴向分开的两段：中间隔着材料算两个孔（如左右两侧的同轴盲孔），中间是空腔算一个（2.7.0）。
- 圆角和长圆槽的端头只有四分之一圈或半圈，不算孔。
- 孔的位置 `at` 按孔轴方向投影：z 轴孔为 (x,y)，y 轴孔为 (x,z)，x 轴孔为 (y,z)。
- 孔口倒角在几何上就是 90° 锥口，所以会报为 csk。

## 5 文件与格式

| 格式 | role | 说明 |
|---|---|---|
| STEP | model.exact | AP214，精确 B-rep，交给加工或其他 CAD |
| GLB | model.view | glTF 2.0 二进制，供网页查看，详见下文 |
| STL | mesh.print | 二进制 STL，焊接后的水密网格 |
| 3MF | mesh.print | 打印包，单位 millimeter |
| SVG | drawing | 三视图 |
| DXF | drawing | 三视图，图层分为 visible、hidden、center、text |

**GLB 的结构。**
- 每个特征是一个节点：节点名为特征名，`extras = {feature, op, line, faces}`。界面点中一个面，就能知道它是哪一行产生的。
- `faces`（2.6.0）：名下各面在本节点三角形里的区间与身份，`{tris: [起, 数], face_key, uncertain?, instance?}`。射线命中的三角形序号落在哪个区间，点中的就是哪个面；`uncertain` 标出键里含面积的面（归属不确定），`instance` 是阵列、镜像复制体的序号（1 起）。
- 另有一个 `edges` 节点，是 B-rep 的边线（LINES）。
- 单位为米，y 向上（glTF 约定）。根节点把模型的 z 向上转过去，根节点的 `extras` 记录 `units: mm, up: z`。

**三视图。**
- 第一角画法（GB/T 14692）：主视图在左上，俯视图在主视图正下方（长对正），左视图在主视图正右方（高平齐）。
- 线型：
  - 粗实线为可见轮廓；
  - 细虚线为不可见轮廓；
  - 细点划线为孔的中心线（孔轴朝向视线时画十字，垂直视线时画轴线）。
- 圆角的相切边按制图习惯不画。
- 标题栏写名称、材料、比例 1:1、单位、画法、外形和计划 sha256。
- **暂无尺寸与公差标注。**

**确定性（TL-12 ②）。** 同一计划在不同进程、不同哈希种子下运行，输出 JSON 与六种文件逐字节相同。做法：
- STEP 的时间戳固定，去掉注释行；
- GLB、STL、3MF 由本包自写，3MF 的 zip 时间戳固定；
- DXF 打开 ezdxf 的固定元数据开关；
- 进程入口固定 `PYTHONHASHSEED=0`，用一次自我重启实现。原因是 ezdxf 内部的对象顺序随字符串哈希变化。

## 6 文件产出约定（工具侧）

引擎侧对应 WP-W0 的探针 P14 与拟定条款 TL-9a。

- 信封里多一个字段 `workdir`：引擎为每次调用新建的空目录，绝对路径。
- 执行体只往 `workdir` 里写，不读写别处。
- 输出的 `files` 列出每个文件：
  ```json
  {"path":"bracket.step","format":"step","role":"model.exact","media_type":"model/step","bytes":116104,"sha256":"9cc6…"}
  ```
- 引擎核对以下各项，通过后收进 ObjectStore，回执与节点以对象引用：
  - 路径不越界；
  - 是普通文件，没有未声明的文件；
  - 字节数与 sha256 一致；
  - 大小在预算内。
- 文件名由 `name` 派生，只允许 `[A-Za-z0-9_-]`，所以不可能写出 workdir。
- 请求了文件却没给 workdir：`BAD_INPUT`。
- 输出含 sha256，所以引擎的确定性双跑比较输出，也就比较了文件。

## 7 产出物台的渲染（cad_model）

产出物台按**产物类型**选渲染，不按工具（WP-A1 §5、WP-W6 §6）。`cad_model` 的渲染器原型已发布为"CAD 产出物台"页面，用的是本包真实产出的五个样件。`cad_part` 与 `cad_assembly`（2.9.0）都继承它：装配体按产出记录切到装配模式（侧栏为明细表、检查、参数、三视图、文件，只靠交付档文件画）。分享页（契约 0.4 `audience: "share"`）不发规范对象，零件只有三维与三视图，装配体与产出台同一份画面；两者都不发选中与导出动作。

**嵌入视图**用于这个零件出现在别的产出里，比如长文里的插图。嵌入时直接展示 role = drawing 的 SVG 三视图，不需要另写代码。

| 区域 | 内容 | 数据来源 |
|---|---|---|
| 顶栏 | 零件名；核对判定（通过数 / 未通过项） | `cad.check` 的 verdict |
| 视口 | 三维模型。可选等轴测、主视、俯视、左视（视角与三视图一致）；按 X、Y、Z 剖切，剖面显示为实心；可开关边线；点选特征 | role = model.view 的 GLB |
| 计划 | 带行号的计划。产生特征的行可以点选，与视口里的选择双向联动；已被后续操作完全覆盖的特征标为"已被覆盖" | 计划原文 + `features` |
| 测量 | 外形、体积、表面积、质量、质心、拓扑、有效与水密。孔表可以点选，点中后在模型上显示孔轴 | `measure` |
| 核对 | 逐条显示：✓、✕ 或空心点，实测值，失败原因 | `cad.check` 的 checks |
| 三视图 | 图纸 | role = drawing 的 SVG |
| 文件 | 每种格式一行，写明用途、大小、sha256 前缀，可逐个下载（打包下载在产出台右上角，由平台做）；还有出处（工具版本、计划 sha256、内核版本） | `files` |

原型源码在 `renderer/index.html`，样件数据用 `python tools/make_viewer_data.py renderer` 生成，然后起一个静态服务器打开。页面用 three.js 0.170 与 JSZip 3.10，随页内联（2.6.2 起，见 `renderer/build_vendor.mjs`），不取外网资源。

**局部修改（2.6.0，K10；渲染器的私有扩展，r9.2 L11，不进公开的渲染器契约；细节以 #728 定稿为准）：**

| 方向 | 消息 | 内容 |
|---|---|---|
| 渲染器 → 宿主 | `mengos.select` | `handles: [feature:名…]`（三维单选；计划面板 Shift 加选至多 3 行）、`anchor: {x, y}`（点中处的屏幕坐标，宿主在这里画“改这里”按钮与浮层）、`picked?: {feature, face_key}`、`instance?`、`uncertain?: true`；`handle_id` 照旧给第一个句柄。点空白或再点同一个为取消（`handles: []`） |
| 渲染器 → 宿主 | `mengos.select_denied` | `{handle_id, why_not, anchor}`：点了不可选的行（`unnamed`、`declaration`），灰字由宿主出 |
| 宿主 → 渲染器 | `mengos.open` | `{handles?}`：用户点了“改这里”，开始聚光（其余元件淡到 0.16）。没收到之前只标出选中，按钮阶段点别处即换选 |
| 宿主 → 渲染器 | `mengos.close` | 关浮层：退出聚光并清空选中 |
| 宿主 → 渲染器 | `mengos.busy` | `{handles}`：选中元件颜色呼吸（原色与朱之间缓慢往复，周期 1.6 s），计划行同一节拍；减少动效时静止为淡朱；`handles: []` 停 |
| 宿主 → 渲染器 | `mengos.marks` | 渲染器契约 v0.2 可选消息。`{steps: [{step, changed, followed, param_diffs}], upto}`：`step` 是第几次修改；只标 `upto` 那一步，一种颜色（朱）：改过的元件染朱，随动淡染并描同色点线，同一步到时闪一下、重发不再闪，减少动效时不闪（Richard 2026-12-03：只显示当前一步，闪烁而已）；消息可能先于渲染器主脚本就绪、先于零件载完到：早到的那段脚本先存下最后一条，主脚本就绪补交，零件载完再画（走查 `tools/check_renderer_marks.cjs`）；悬停一句如“boss · 第 1 次：boss d 60→70” |

计划面板里不可选的行灰显并标“未命名”或“声明”；三维上不挂“改”“随动”字标，说明只在悬停时出现；宿主接管外框（`chrome: "host"`）时角上的选中说明也不显示，由宿主的浮层回显。

**接入表面层时要做的事：**
1. 下载直接取 ObjectStore 的原文件。原型页受预览环境限制，只能托管网页类文件、只能保存 zip，所以把二进制存成 base64 文本，下载时打成 zip。正式环境没有这些限制。
2. 界面读 `role` 与 `media_type` 决定怎么展示；引擎不解释 role（TL-4）。
3. 定稿按钮、版本号、"你定的"标注沿用表面层 demo 里的交付卡，不属于渲染器。

## 8 测试

```
uv sync --frozen && .venv/bin/python -m pytest -q -p no:cacheprovider   # 358 条（原 230 条 + 装配 46 条 + 2.7.0 补缺 65 条 + 金样 13 条 + 渲染器加选 4 条），约 6 分钟
```

不要用不带 `--frozen` 的 `uv sync` / `uv run`：环境变量里配了别的索引（例如国内镜像）时，uv 会重新解析并改写 `uv.lock`，工具版本（lock hash）与 content_hash 随之失配。安装区里只用环境解释器跑，不运行 uv。

| 文件 | 内容 |
|---|---|
| `test_golden.py` | 20 条金样（TL-12 ③）。体积参考值来自手算或独立计算，与工具无关，例如：<br>· 底座：80·50·20 − π·10²·20 − 两个倒角环（Pappus）；<br>· 法兰：凸台根部的凹圆角加、顶边的凸圆角减（Pappus）；<br>· 齿轮：4000 点/段的渐开线多边形面积。<br>多数一致到 1e-7；齿轮在 1e-5 以内（样条拟合）；带圆角的支架只给近似手算，放宽到 5e-5。还包括错误用例的行号与提示 |
| `test_formats.py` | 第三方读回：<br>· trimesh 读 STL、3MF、GLB，体积与 B-rep 相差小于 0.2%（弦高误差）；<br>· STEP 读回体积一致；<br>· GLB 节点就是特征；<br>· DXF 图层齐全 |
| `test_determinism.py` | 五个样件，六种格式，两个进程、不同哈希种子，逐字节相同 |
| `test_safety.py` | · 源码中没有 eval、exec、compile；<br>· 16 种恶意或畸形计划只得到结构化失败；<br>· 150 条随机组合的计划从不出现 INTERNAL；<br>· workdir 与 name 不能越界 |
| `test_registration.py` | · 登记资产的件数与入口一致；<br>· lock hash 是最新的，覆盖执行体、依赖与登记资产；<br>· input_example 与金样的输入、输出都通过 schema；<br>· 动词在受控表内；<br>· 审核工具声明了覆盖范围 |
| `test_contribution.py` | 74 项，贡献型接入预检：标注合法、base 槽唯一、引擎合并金样（引擎自己的夹具逐字节拷贝，全量跑，含 named-lines 条目）；整体写法 schema 与 2.4.4 等价；行名正则与计划解析器逐行一致；合并后的计划与一次写成的交出同一份产物；注释行、空行、空行名的读数。夹具与参照实现见 `tests/fixtures/contribution/`、`tests/contribution_ref.py`；变异读数见 `tests/MUTANTS.md` |
| `test_local_edit.py` | 2.6.0 局部修改用的输出（执行令 K1–K9、K11–K14 的先红测试，在 2.5.2 上 41 红 8 绿，绿的 8 条是只加金样、不改代码的 K9 合并金样与“全具名零告警”）。其中“旧样例除新增字段外逐字节不变”拿 `tests/fixtures/v252/` 里 2.5.2 的实跑输出比对 |
| `test_package.py` | 登记资产严格是 TL-6 的字段，cost 全为数值；选择金样每件应选与不应选各 3 条，且应选的能通过程序过滤。安装包清单：<br>· 交付物类型有 realizes 与渲染器（可继承）；<br>· 工具引用的类型都已声明或是平台类型；<br>· cad.build 只产出 cad_part；<br>· 运行环境不出网；<br>· content_hash 是最新的 |

维护顺序：
1. 改登记内容运行 `tools/make_registration.py`；改金样运行 `tools/make_goldens.py`；
2. 运行 `python lock.py`，重写工具 version；
3. 运行 `python tools/make_package.py`，重写包的 content_hash。

只改渲染器时，第 2 步得到的工具 version 不变，认证不失效（WP-W6 §2）。

## 9 安装（服务层 S1）

前提：
- W0 完成；
- 检查点 E 已裁定 TL-9a（文件产出）与 TL-25 至 TL-27（安装机制）；
- 安装器已实现（WP-W6 §3）。

1. **平台审批**（TL-26 拟定）。审批人核对：
   - 执行器为 process；
   - 不出网；
   - 效应为 none；
   - 没有凭据；
   - 新根类型 `cad_model`、`cad_plan`、`cad_spec`、`cad_file`；
   - `realizes` 用的形态词 `assembly_model` 已在码本里。
2. **安装**。安装器：
   - 校验 content_hash；
   - 按 `uv.lock` 建隔离环境：Python 3.12–3.13，build123d 0.13.0、cadquery-ocp-novtk 8.0.1、ezdxf 1.4.4；
   - 在一个事务里依次入册类型、工具、渲染器；
   - 发 PackageInstalled。
3. **认证**。在引擎侧运行认证程序，取得 schema、双跑、金样、选择金样的结果；签字留给立法者，T1 必须人签。签好的记录放进包的 `certification`，以后升级时只要工具版本没变就继承。
4. **替换旧 CAD 族**（WP-W6 §7）：
   - 旧 FreeCAD 执行体摘册，旧 tool_id 不复用；
   - 引擎删除旧族，作为引擎侧变更单独合并；
   - TL-4 允许清单减一项；
   - 旧的 24 件确定性检查对照本包的核对项与金样，逐条写明覆盖关系。
5. **端到端**（服务层末尾，依赖 PLAN 与表面层）："帮我画一个铝合金底座"：
   - PLAN 投影到 `assembly_model`；
   - 反查得 `cad_model`；
   - 选中 cad.build（产出 cad_part，属于 cad_model 的子类型）；
   - cad.check 核对；
   - 文件进 ObjectStore；
   - 产出台渲染。
6. **模型侧的使用说明**就是登记资产里的 `input_domain` 与 examples（TL-16，描述由结构渲染）。不另写提示词，不在代码里替模型补救。

**关于装配体。** 2.9.0 起码本把零件与装配体分开（形态 multi_part_assembly），PLAN 要装配体时要求 `cad_assembly`，选中的是 cad.assemble；cad.build 只产出 `cad_part`，不会被选去做装配体。

## 10 已知限制

- **不做：**
  - 装配、运动；
  - 有限元；
  - 自由曲面造型（放样、样条曲面）；扫掠只支持圆截面沿折线（带拐角弯曲半径）；
  - 读入外部模型；
  - 尺寸与公差标注；
  - 壁厚与可加工性检查。
- **相切实体的布尔运算**可能非常慢（例如弹簧端圈与螺旋相切），以超时结束。
- **螺旋与扫掠件的网格化**较慢：弹簧约 20 万个三角形，约 9 秒。
- **超时。** 进程内的超时（SIGALRM）打断不了 OCCT 里正在执行的 C++ 运算，硬超时靠引擎杀进程（TL-10）。
- **水密与三角形数**来自网格，是确定的，但依赖网格参数：弦高取外形对角线的 0.05%，限制在 0.005–0.1 mm 之间。
- **入口探测**沿 `at` 的那一条射线进行。型腔的中心正对已有孔时，`depth=` 会报"没有材料"，要换 `at` 或改用 through。
- **`fillet edges=vertical`** 会选中所有竖直棱。相邻两条棱距离小于 2r 时做不出来，错误提示会给出这组边能做的最大半径。

## 11 装配工具 cad.assemble（2.9.0 起登记）

依据 mengosv2 `docs/alignment/arch/立项-CAD装配工具-2026-11-16.md` §四、§九。本节是技术说明，不是给模型看的说明文字；工具说明与报错提示的定稿属于第 2 阶段，逐条报批。

**入口。** `assembly.py`，协议与 `cad_tool.py` 相同（stdin 一行 JSON、stdout 一行 JSON，进程入口固定 `PYTHONHASHSEED=0`）。2.9.0 起 `cad_tool.py` 把 `cad.assemble` 转给它，登记在 registration.json。

**入参：装配计划。**

```json
{"name": "reducer",
 "parts":  [{"id": "箱座", "plan": "零件计划（与 cad.build 同一种文字）"}, …],
 "layout": "摆位表",
 "formats": ["step", "glb", "csv", "svg", "dxf"]}
```

- 零件计划与 `cad.build` 用同一个解析器、同一个建模程序：同一份计划在两件工具里建出的零件逐面相同。同一零件摆多处只写一份。
- 零件名与行名：字母、数字、下划线、汉字，不含点（点用来写“行名.特征名”）。
- 缺省出 STEP、GLB、明细表 CSV、三视图 SVG；DXF 要点名。

**摆位表。** 一行摆一个零件，从上到下依次摆，后面的行只能引用前面的行。不做联立求解。

```
b:   fix 箱座                                     # 基准件，至少一行；可带 at=(x,y,z) rot=(rx,ry,rz)
c:   put 箱盖 face=bottom to=b.top face2=left to2=b.left flush2 face3=front to3=b.front flush3
k1:  put 轴承6206 coaxial=b.孔1 face=bottom to=b.box.front flush
g1:  put 齿轮1 coaxial=s1 face=bottom to=s1.肩.top angle=0
g2:  put 齿轮2 coaxial=s2 face=top to=s2.肩.bottom mesh=g1
h:   put 手柄 at=(-23,0,45)                        # 给定位姿兜底
pattern bt1 linear n=2 dy=100                     # 或 circular n= axis=行名[.特征名] [angle=]
```

| 约束 | 写法 | 说明 |
|---|---|---|
| 固定 | `fix 零件 [at= rot=]` | 零件坐标就是装配坐标（或按给定位姿） |
| 给定位姿 | `put 零件 at=(x,y,z) [rot=(rx,ry,rz)]` | 转角为度，先绕 x、再绕 y、再绕 z（固定轴）；与其他约束同写报冲突 |
| 同轴 | `coaxial=行名[.特征名]`，本件轴 `axis=特征名`（缺省为本件第一个带轴的特征） | 轴来自圆柱、圆锥、回转体、齿轮的参数，或特征名下的圆柱面（孔） |
| 面贴合 | `face=本件面 to=面 [gap=]`，`flush` 改为齐平 | 贴合：法向相对；齐平：法向相同。`gap` 沿目标面法向量 |
| 转角 | `angle=度` | 同轴之后绕轴的转动；不写取 0，零件不是绕该轴的回转体时给 `spin_default` 提醒 |
| 只用面贴合 | 至多三对：`face= to=`、`face2= to2=`、`face3= to3=`，`gap2=`、`flush2`… | 三对法向两两垂直时定死；不够定死报欠约束 |
| 阵列 | `pattern 行名 linear n= dx= dy= dz=` / `circular n= axis= [angle=360]` | n 含源件；复制件行名为 `源#2`、`源#3`… |
| 直齿轮啮合 | `mesh=行名[.齿轮特征]`，本件齿轮多于一个时 `gear=特征名` | 核模数、压力角、轴平行、中心距 = m(z1+z2)/2（差 0.01 mm 以内），再按齿数把本件转到齿对齿槽；与 `angle=` 同写报冲突 |

**面与轴怎么指。** `[行名.][特征名.]方位词` 或 `[行名.]特征名`。方位词 top、bottom、front、back、left、right 指（该特征名下）朝该方向的最外平面，坐标是零件自己的坐标。面归属沿用 `face_owner`：与先建的面共面时，面归先建的特征（例如端座左面与底座左面共面，要写零件的 `left`）。`to=`、`coaxial=` 开头的名字先按行名找，找不到再按零件名找（该零件只摆了一处时）。

**出错。** 摆位表的问题一次报全：`BAD_INPUT` 的 `problems` 里每行一项 `{line, row, status: 欠约束|冲突|引用错误|写法错误, message, free?}`；引用了出错行的行只说“先改那一行”，不连锁报。零件计划的错误同样一次报全，每项带零件名与零件计划里的行号。

**产出记录。** `measure`（整体包围盒、体积、总质量、质心、零件种数、实例数）、`bom`（序号、名称、数量、材料、单件质量、合计质量）、`interference`（检查过的对数、干涉对、公共体积与位置）、`mesh`（每对啮合齿轮的中心距与公共体积）、`constraints`（约束表：每行状态、剩余自由度、啮合转角）、`parts`（每种零件的摘要与特征名清单）、`instances`（每个实例的行名、零件、序号、世界包围盒）、`warnings`、`files`。

**文件。**

| 格式 | role | 说明 |
|---|---|---|
| STEP | model.exact | AP214 装配结构：每种零件一份几何，每处摆放一个实例（NEXT_ASSEMBLY_USAGE_OCCURRENCE），实例名为行名、产品名为零件名；非 ASCII 名字按 ISO 10303-21 写成 `\X2\…\X0\` |
| GLB | model.view | 根 → 零件实例（矩阵；extras 带零件名、明细表序号、实例号、行名）→ 特征（与零件 GLB 同结构）。同一零件的实例共用网格；有干涉时另有一个 `interference` 节点画出公共体积 |
| CSV | table.bom | 明细表，UTF-8 带 BOM，CRLF，末行合计 |
| SVG、DXF | drawing | 装配三视图，沿用零件三视图程序（第一角画法），标题栏材料写“见明细表”；不带序号气泡与尺寸 |

**干涉。** 两两先用包围盒筛，再求公共体积。公共体积不超过 max(0.001 mm³, 1e-7 × 较小零件体积) 的算接触；声明了啮合的齿轮对单列，阈值 max(1 mm³, 1e-4 × 较小零件体积)。阈值的依据见 PR 读数。

**测试与读数。** `tests/test_assembly.py`（46 条，约 2 分钟）；`tools/assembly_readings.py [次数]` 输出 JSON 读数（耗时中位数、文件大小、三角形数、回执字数、全对检查耗时、接触对公共体积、啮合相位灵敏度）。
