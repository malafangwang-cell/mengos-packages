# subcontract-bom-drawq（超级读图器专用规范包）

超级读图器这一线的纯规范包：带包内规范（`norms`，17 TL-31）、核对项（`checks`，TL-31 ⑪）与产品模型（`model`，TL-31 ⑫ 稿）。不带类型和工具。`for` 为 `["table"]`，`stage` 为 `beta`。包名依立法草案待裁 L 的裁定，只在 `tools/gen_pack.py` 的常量 `PACKAGE` 里定义一次。

与 `subcontract-bom`（读图器 2.1 的基线）是两个独立的包，不要在同一个域里同时启用（待裁 I 的裁定：按域二选一）。

## 来源（同源生成，不另存一份）

- `norms`、`checks`、`for`，以及 `title`、`summary`：生成时原样取自同级目录 `subcontract-bom/mengos-package.json`。本版（0.1.0，草案 S5-3 这一步）与 subcontract-bom 0.6.0 逐字相同；读图条文按 S8-1 改写时，在本包生成器里改，subcontract-bom 一字不动。
- `model.params` 的名字、`model.relations` 里 `F1#1…F1#18`：由 `subcontract-bom/design/tables.json` 生成（名册 facts_read、facts_derived；算式 facts_formulas，按次序编号，clause 记 F1）。条文 F1 也是那个包的生成器从同一份 facts_formulas 生成的，所以两者一一对应（测试 `test_relations_same_source_as_f1`）。
- tables.json 里没有的部分在 `design/model.json`：长度类参数（单位 mm、kind number；其余参数 kind integer、单位空），T1.1 一条关系（立柱根数 = 立柱片总数 * 2），settings 的 tol。读法编号（`量名.a`）、关系编号（`条号#序号`）、`settings.integers`（kind 为 integer 的参数）由生成器编。
- 本包专有条文在 `design/reading_tables.json`（读图器落地 D-2，见下节），生成时接在共用条文之后；共用条文只 D13 改一处（12-03 用户裁定，与 subcontract-bom 0.7.0 同一句，见下节），其余一字不动。
- 读法（`model.branches`）0.5.0 起由 `design/读法模板.json` 生成，`model.json` 不再手写，见下节“通用读法”。

## 生成与核对（包仓根目录）

```
python3 -I subcontract-bom-drawq/tools/gen_pack.py          # 重生成清单（content_hash 保留旧值）
# content_hash 照安装器口径（mengosv2 engine/tools/package-hash.ts 的 recomputeContentHash）重算写回
python3 -I -m pytest -q subcontract-bom-drawq/tests
```

- **content_hash**：口径同安装器（WP-W6 §2），包里不带算 hash 的脚本（同 cad-part、subcontract-bom-generic）；清单计入，改任何一处都换 content_hash，须发新版本。
- **model**：不进模型上下文、不作 F 环种子；进 lock（mengosv2 `recomputeToolsLock`），改动即换 lock、须重签。安装器只核形状（`packageModelProblem`）；读法能否被查询工具解析，在出包认证时核（S5-2 裁定 ①）。

## 读数表（读图器落地 D-2，0.2.0）

- 共用条文之后加 8 条（RD1–RD8，条文号施工暂排）。RD2–RD8 逐字取 K-4 定稿的超级线句（12-03 用户回“照建议”）：K4-01 只收整块引用、K4-02 出表用式子、K4-04 有待办、K4-05 有待办时不许估、K4-06 过期、K4-07 量清单的量只走取数回执、K4-08 清单外的量才单独取；不带占位。K4-03（人补）只放 2.1 线。RD1 模板句 12-03 用户逐字定稿，与 subcontract-bom 0.7.0 的 Q1 同句，也不带占位。改文字只改 `design/reading_tables.json` 再重生成。
- RD1 读数表模板由生成器按 `templates` 拼句（写法同 Q1）：列 key 与取数回执 `drawq.readings` 的读数块 `readings.rows` 逐字相同、次序相同（K-3 取数回执约定 第 4 稿 4.1）；`value` 必填。列的中文标题与 K4-17 相同。
- 超级线没有人补表：本版不带导出件（送审稿 B19），`human.rows` 恒空；人补表模板 12-03 用户裁定删去。
- 共用条文 D13 改一处：读出量括号里“值取自取值、计数的回执”改为“值格用出表式子引用读数表的格”，消除与 RD7 的冲突（12-03 用户裁定，与 subcontract-bom 0.7.0 同一句）。改法写在 `reading_tables.json` 的 `shared_edits`，生成器逐字替换，找不到就报错。
- “只收引用”今天只是规范句：引擎只认工具自己 input_schema 的 `x-mengos-ref-only`，域包追加声明的通道（E-2）暂缓；表格工具入参也承不住这一声明（rows 的 schema 各表共用）。本包不带也不改任何工具声明。

## 代调入参（E11，0.3.0）

- 清单 `tool_inputs` 只一段：调 `drawq.readings` 时，入参 `reads` 由引擎照本清单 `model.branches` 填（`fields`：工具的 key、name、query 取读法的 id、param、query）。任务里选了本包才填；所选域包声明不全的，drawq.readings 不进任务工具表（E11）。
- 进 lock，排在 ref_only 之后。装包时 drawq 已在册才核 `at`（须是 drawq.readings 入参上标了 `x-mengos-package-input` 的那一位），`from` 指的 `model` 段要 2.2 线认 `model` 的装包器。改文字只改 `design/reading_tables.json` 再重生成。

## 控制台（S-C1，0.4.0）

- 清单 `console` 一段：`{"id": "drawq-console", "tools": ["drawq.readings"]}`。任务里用到 drawq.readings 时，任务页右栏出超级线读图器那张卡（只看，一期不做指认）。
- 装包时核登记：`drawq-console` 须在控制台登记里（身份服务 MENGOS_ID_OIDC_CLIENTS，kind 为 tool），否则整包拒装；指到管理类控制台也拒装。

## 通用读法（0.5.0，工作流 E）

- 依据：《读图器读法自动生成 · 工程设计》§0 修订 v2 与 §3.6（读法模板进包已定）；《并行工作流》v2 第 E 条：只换 `model.branches` 的内容，E11 代调入参、RD1 读数表模板等机制不动。
- `design/读法模板.json` 两部分：**模板闭集**（`templates`，每个模板一段 drawq 查询，带 `{槽}`，记它要的 drawq 版本 `since` 与角色说明）和**量词典**（`quantities`，每个量按次序列出用哪几个模板、槽里填什么：量名或别名、视图类、方向、数量算式量词）。生成器 `build_branches` 照量词典次序逐条填槽，缺槽、多给、值里带引号或换行都报错；只收 `since` 不高于 `drawq` 的模板（现为 1.4.0；改成 1.3.1 就只出不用新原语的读法）。
- 写法约束（测试锁住）：范围只用 `units class=`，类名取解析库 SPEC §2a 的闭集；不用 `title=`、`unit=`、`region`、`entity`（视图名、单元名、坐标、句柄都是某一张图的）；不写数、不写 `$参数`（`model.branches` 每项只许 param、id、query，安装器拒收多余键，给不了 params；要用前面一步的值就写 `@步名`，如 `filter … range=(@m, @m)`）；不按块名、原型选块。
- 角色模板（drawq 1.4.0）：主视图水平尺寸取最大（总长）；主视图竖直尺寸众数（层间距）；等于众数的竖直尺寸按单元计数取最多（层段数）。具名模板（标准图：量写在具名尺寸上）：按量名或别名取值、计数、相除。另有数量算式（货位数）、显示文字（CE）。
- 不确定的不读（负责人 12-06）：在任一张语料图上读错的读法不进包。德智佳3 上主视图水平尺寸众数取到小尺寸（列距、列数按角色读）、交叉层标记竖向错开被拆成两行（交叉拉杆列数、层数，背交叉列数），这几条拿掉，留给认件或归纳。
- 没带读法的量：托盘的六个量（负责人 12-06：托盘不用读）；设水平交叉拉杆的列数与层数、设背交叉的列数（见上条）；背交叉面数（G7 要用到组深、架深、巷道宽的值，包读法给不了参数）、立柱根数（只能按块数，块名不进包）。下立柱高、上立柱高、巷道宽、两个架深只有具名读法，非标准图上读不出时由标准库后台的归纳给候选（工作流 A），经读法发布再进量词典。
- 包要配 drawq 1.4.0（新原语）用；域里装的还是 1.3.x 时，带新原语的读法整批 BAD_INPUT（drawq.readings 入参错误整次拒收），此时把 `drawq` 改成 1.3.1 重生成。

## 只收引用、数量来源、入库不进任务（0.6.0）

- 依据：架构评审《读图器的“SQL 模式”评审：drawq + stdlib.match 是否够用》（负责人 12-06 认可）给 E 线的三条：G5、G6、第三节第 1 条。只改条文内容，引擎、工具、核对项都不动。
- RD3 改写（G5）：总清单与各分部表的数量格只写 `{"$expr"}` 或 `{"$ref"}`，不得手填；由排布推算的件只引排布事实表，图上逐件的件引认件回执；读不出留空进问题表，不得估。
- RD9（新）：标准库入库（stdlib.ingest）不在任务里做，任务的工具清单不选它；构件卡随认件工具带（0.6.1 起；此前写的是所选库版本导出的卡文件），任务不附卡文件，认件只用 stdlib.match。任务的工具清单由模型按条文从在装工具里选（引擎 E1：M.tools ⊆ A.tools），包里没有别的办法拿掉某件工具，所以落在条文上；要硬拦，得在 stdlib 工具包的登记上做（工作流 A）。
- RD10（新，G6）：主件的数量来源，由生成器从 `../subcontract-bom/design/tables.json` 的主件名单（quantity_formulas）与 `design/读法模板.json` 的 `件类数量来源.图上逐件` 写出。立库货架的会签图不逐件画主件，图上逐件现为空，条文写明认件件数不作主件数量；以后有逐件画的件类，加进这个列表重生成即可。
- 三句原文负责人 12-07 逐字确认。
- console 段的 tools 加 stdlib.match（负责人 12-07：认件过程在任务页右侧、与产出台并列的工具表面层里和人交互，认不出的非标件人工命名后存卡）。任务的工具清单里有 drawq.readings 或 stdlib.match，任务页右侧就出 drawq-console 那张卡（引擎按本任务所用工具与 console.tools 的交集投影）；认件页签与命名存卡的界面在控制台与 stdlib 工具里（工作流 A、B），包只声明对应关系。

## 总清单判据与出表示例（0.6.1）

- 核对清单头两条改成：`rows sheet=总清单 min=22`、总清单 13 列按 R1.1 次序（`order …`）。e2e 三份图都没出总清单，原因之一是判据从没要求这张表。
- 去掉 `rows sheet=readings min=0`：这条在换版闸上容易“丢了已过的项”，让更好的版本被拒。
- RD11（新）：一行合法的 table.build 写法示例（总清单 下立柱 = 排布事实/立柱片总数/值 × 2；排布事实 总长 = 读数表/总长.a/value），表名不加“表”字，$id 合 KEY_RE。示例已用 table 包 model.normalize 跑过，无告警。
- RD9 改为：构件卡随认件工具带，任务不附卡文件（stdlib 工具包已内带卡，match 只收图纸）。
- 读法未改。条文不需负责人逐字确认，由实验（e2e）验证。

## 规格写法、去掉 min=0 判据（0.6.2）

- e2e-0.6.1：总清单三份都出了；会签图 21/44。会签图第 7 轮新版本丢了 `rows sheet=问题表 min=0` 被拒，和 readings 那条同类，所以标准件表、问题表的 min=0 两条都去掉（核对项 91 → 89）。
- RD11 加规格写法：照条文给的格式逐字套，末尾 L、H、CE 不丢，截面照规格库原样不加“t”（会签图 8 项错在这里）。
- 读法未改。

## 口径待定的数量行补核对项、规格写法（0.6.3）

- e2e-0.6.2：会签图 23/44。横梁、水平交叉、背交叉这 10 个数量行在共用包里是“口径待客户定”（P14/P15/P19），不生成核对项；没有核对项，换版闸看不见这些格，模型几十轮来回改算式。
- 本包照共用包生成器的写法补上这 10 条 `cell 总清单/…/数量 = …`（核对项 89 → 99）。依据：会签图测试版的排布事实代入，与分解清单答案逐项相符（测试 test_pending_quantity_checks_reproduce_hq_answers）。共用包 subcontract-bom 不动。
- RD11 规格写法加两句：图上厚度后的“t”在规格里不写；直径写“φ”，不写“∅”。

## 数量算式照写、横梁次序、长度取整（0.6.4）

- e2e-0.6.3：会签图 32/44。剩下的错：横梁四行模型自编算式且第 2、3 行深位对调；拉杆长度取整到个位丢了 .5；背交叉面数读不出时填了 1，背交叉四行数量成了应值的 1/8。
- 新条文 RD12（生成器从 tables.json 写）：22 个主件的数量算式逐条照写（与数量核对项同一份）；横梁 1–4 依次是 A-C X=65、A-C X=10、B-C X=65、B-C X=10；规格长度按条文到 0.5；读不出的读出量留空进问题表，不填 1。

## 本版没有的

- 立柱根数只声明参数、不带读法：S2 验证过的两条读法都要写客户图上的块名，块名不进包（S5-3，12-03 用户批 P12）。读法由读图器在本图指认生成（S7-5）。
- 非标件不预置（S5-3）。`when` 本版不启用。
