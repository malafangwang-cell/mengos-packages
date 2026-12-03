# subcontract-bom-drawq（超级读图器专用规范包）

超级读图器这一线的纯规范包：带包内规范（`norms`，17 TL-31）、核对项（`checks`，TL-31 ⑪）与产品模型（`model`，TL-31 ⑫ 稿）。不带类型和工具。`for` 为 `["table"]`，`stage` 为 `beta`。包名依立法草案待裁 L 的裁定，只在 `tools/gen_pack.py` 的常量 `PACKAGE` 里定义一次。

与 `subcontract-bom`（读图器 2.1 的基线）是两个独立的包，不要在同一个域里同时启用（待裁 I 的裁定：按域二选一）。

## 来源（同源生成，不另存一份）

- `norms`、`checks`、`for`，以及 `title`、`summary`：生成时原样取自同级目录 `subcontract-bom/mengos-package.json`。本版（0.1.0，草案 S5-3 这一步）与 subcontract-bom 0.6.0 逐字相同；读图条文按 S8-1 改写时，在本包生成器里改，subcontract-bom 一字不动。
- `model.params` 的名字、`model.relations` 里 `F1#1…F1#18`：由 `subcontract-bom/design/tables.json` 生成（名册 facts_read、facts_derived；算式 facts_formulas，按次序编号，clause 记 F1）。条文 F1 也是那个包的生成器从同一份 facts_formulas 生成的，所以两者一一对应（测试 `test_relations_same_source_as_f1`）。
- tables.json 里没有的部分在 `design/model.json`：长度类参数（单位 mm、kind number；其余参数 kind integer、单位空），T1.1 一条关系（立柱根数 = 立柱片总数 * 2），读法，settings 的 tol。读法编号（`量名.a`）、关系编号（`条号#序号`）、`settings.integers`（kind 为 integer 的参数）由生成器编。
- 本包专有条文在 `design/reading_tables.json`（读图器落地 D-2，见下节），生成时接在共用条文之后，共用条文一字不动。
- 读法只收 S2 在 hq 与第二张图上验证过、不含数、不含客户块名的查询；层段数两条是 S2 横梁层数读法去掉末步“加 1”（常量入参已取消，横梁层数由 F1#3 推出）。

## 生成与核对（包仓根目录）

```
python3 -I subcontract-bom-drawq/tools/gen_pack.py          # 重生成清单（content_hash 保留旧值）
# content_hash 照安装器口径（mengosv2 engine/tools/package-hash.ts 的 recomputeContentHash）重算写回
python3 -I -m pytest -q subcontract-bom-drawq/tests
```

- **content_hash**：口径同安装器（WP-W6 §2），包里不带算 hash 的脚本（同 cad-part、subcontract-bom-generic）；清单计入，改任何一处都换 content_hash，须发新版本。
- **model**：不进模型上下文、不作 F 环种子；进 lock（mengosv2 `recomputeToolsLock`），改动即换 lock、须重签。安装器只核形状（`packageModelProblem`）；读法能否被查询工具解析，在出包认证时核（S5-2 裁定 ①）。

## 读数表、人补表（读图器落地 D-2，0.2.0）

- 共用条文之后加 5 条（RD1–RD5，条文号施工暂排）。RD3–RD5 已按 K-4 定稿（12-03），不带占位；**RD1、RD2 两张模板句不在 K-4 批里，仍带“【逐字待定（K-4）】”**。改文字只改 `design/reading_tables.json` 再重生成。
- RD1 读数表、RD2 人补表两张模板由生成器按 `templates` 拼句：列 key 与取数回执 `drawq.readings` 的读数块 `readings.rows`、人补块 `human.rows` 逐字相同、次序相同（K-3 取数回执约定 第 4 稿 4.1、5.2）；读数表 `value` 必填，人补表不设必填。列的中文标题照送审稿 A16 括注，也待 K-4。
- RD3（只收整块引用）、RD4（量清单的量只走取数回执）、RD5（清单外的量才单独取）逐字取 K4-01、K4-07、K4-08 的超级线句（超级线没有人补表，RD3、RD4 不提人补表）。
- “只收引用”今天只是规范句：引擎只认工具自己 input_schema 的 `x-mengos-ref-only`，域包追加声明的通道（E-2）暂缓；表格工具入参也承不住这一声明（rows 的 schema 各表共用）。本包不带也不改任何工具声明。
- 本版超级线不带导出件（送审稿 B19），`human.rows` 恒空；RD2 写了“为空时不建这张表”，因为空表会进未填项。

## 本版没有的

- 立柱根数只声明参数、不带读法：S2 验证过的两条读法都要写客户图上的块名，块名不进包（S5-3，12-03 用户批 P12）。读法由读图器在本图指认生成（S7-5）。
- 列数“轴线数”、横梁层数“横梁线数”、立柱高“两段相接”三条读法 S2 没有验证过的查询，没写（S5-3，12-03 用户批 P12）。
- 非标件不预置（S5-3）。`when` 本版不启用。
