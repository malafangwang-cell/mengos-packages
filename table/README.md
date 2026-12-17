# table 2.7.5 — 表格交付物包

> 2.9.1（17 TL-30h 担保范围声明；以 2.9.0 为底；**发版待负责人签**；未认证、未入册）：只补显式担保范围，来源声明不变。① 量出处都写 `"x-mengos-warrants": ["value"]`（与缺省相同；证据门只认写过担保范围的工具为新契约，见 mengosv2 evidence/meaning.ts）：table.build 的 `sheets[].rows`、`sheets[].columns`、`sheets[].totals[].value`、`stats`；三件的 `files[].bytes`、`files[].sha256`。② table.check：`failed`、`checks[].where`、`checks[].na` 原继承根上的量出，改为在本节点显式写量出与担保（判级不变）；`verdict`、`checks[].verdict` 两层照旧不写任何关键字（认证、MF-21 只认那一处原样），它们继承根上的量出，担保走缺省 value。③ 担保范围不写在回执根上（TL-30h 禁写），与来源声明写在同一节点（引擎在声明所在节点上读）。④ 判级与 2.9.0 相同，没有升降。验收在 `tests/test_291_warrants.py`。lock cdde1e0f2cce9025 → 5984dfc95b2f3d75（不含操作表 c7fa63d3028a9010 → 8bdbe4c733bcd317），须重新认证与人签。

> 2.9.0（工具契约 v3 第二期，依据 `04-v3工具设计方案` 4.2、7.2 与 `07-第一期施工方案` 第 3、4 步；以 2.8.4 为底；**发版待负责人签**；未认证、未入册）：三件工具的回执 output_schema 写上来源声明，引擎证据门（mengosv2 主干，provenance.ts）按声明判级，不再走 receipt-map 里 table 族的旧规则。① 回执顶层写 `x-mengos-provenance: echo`，没另标的字段都是回显（标题、名字、table_sha256、表名、合计的列名与算法、核对项的 src、hint、line、kind、summary 等）。② 量出：table.build 的 `sheets[].rows`、`sheets[].columns`、`sheets[].totals[].value`、`stats` 全部；table.check 的 `verdict`、`checks[].verdict`、`checks[].na`、`checks[].where`、`failed`；三件的 `files[].bytes`、`files[].sha256`（对齐表只给 export 写了这一处，build、check 的 files 是同一份 schema、同样是工具写出后量的，一并标）。③ 合计值按“派生随入参”判：`sheets[].totals[].value` 另写 `x-mengos-derived-from: "/table"`，入参 table 下标了 `x-mengos-data` 的行都引自有证回执才算量出，有一格手写就降为推断。④ 推断：两件的 `assumptions`。缺项：table.build 的 `unfilled`、`blanks`（照对齐表；`blanks` 是按条文留空的格，挂到这里的说法判未满足）。本包没有查表、人补。⑤ table.check 的写法：根上写 `measured`，`verdict`、`failed`、`checks[].verdict`、`na`、`where` 继承；`covered`、`summary`、`table_sha256`、`files`（bytes、sha256 除外）、`checks[]` 的 line、src、kind、hint、restates、cells、inputs 逐个覆盖成 `echo`。`verdict` 这一层不写任何来源关键字：引擎认证（certify.ts）与发布门（MF-21）用 strict Ajv 编译 verify.predicate 指针处的子 schema，那两处还没登记来源关键字，写上会报 unknown keyword。⑥ 操作表 local_edit 行加 `"attest_by": "table.check"`（04 第 7.4 节；写法照引擎侧 12-17 定的：单个本包工具 id，只写在 local_edit 行）。**主干引擎 eb39ee5b 的 operations.ts 还不认这一栏、会拒装，要等引擎那边的 PR 合了才能装、才能发版。**⑦ 没改的：执行体、给模型看的说明文字、核验接入声明。验收在 `tests/test_290_provenance.py`（照引擎读法在 schema 上解析，用真实回执逐叶子核对来源与对齐表一致）。lock 3bd95e09df9e94d0 → cdde1e0f2cce9025（不含操作表的 lock 98e9e6df0c01e2c6 → c7fa63d3028a9010），须重新认证与人签。

> 2.8.4（PK 赛三组共同碰到的工具问题，负责人 12-10 19:36 同意修；以 2.8.3 为底；**没过时的新句待架构组审、负责人逐字签**；未装机、未跑端到端）：① 文字列的格公式只写一个“表名/行名/列名”时，原样带出被引那一格：被引的是文字 ⟹ 照抄（原先报“不是数”，分部表的缺数原因只能逐格照抄）；被引的是空的文字格 ⟹ 这一格跟着空、不进未填；被引的是数、数值列里引用文字、式里不止一个引用 ⟹ 与 2.8.3 相同。没写 type 的列原先只要有格公式就按数；现在它的格公式若全都只写一个引用、引的都是文字列的格，这一列按文字（端到端里分部表的列都不写 type；用乙组底子 run 的建表入参重放，7 张分部表 36 个缺数原因格由全空变为与总清单同名行一致）。导出的 Excel 里写 `=IF(那一格="","",那一格)`，改了源格跟着变。② `result` 没过时回执带 `cells.reads`（没过的格与它那一行的理由格的位置，写法同 cell、text 核对），引擎据此只去掉碍事的那几处写入；原先不带，引擎报“找不到是哪一处写入牵涉到它”、整版不收。③ `result` 没过时给模型的话改为“{行} 的 {列} 还没有结果：没有值，{理由列}里也没有一句“{列}空：<理由>”，理由要写成……的样子”（原句不提“<列名>空：”这个开头，run-mxhro5bq-1 里模型原样重交 8 轮以上）。卡上的说明没有改。验收在 `tests/test_284_text_ref.py`、`tests/test_284_result_cells.py`。lock d148a29b36839ee2 → 3bd95e09df9e94d0（不含操作表的 lock f323e6e0268c1fd2 → 98e9e6df0c01e2c6）。

> 2.8.3（工-13，架构组 12-10 15:44“没有收的回话要改，这是工具缺能力”；以 2.8.2 为底；**未填项新句待架构组审、负责人逐字签**；只装本机）：未填项里三处“没有收”接上没满足的那一条要求，没有数据行的表排到最前。① 行里的字段对不上任何一列（run 150：列只写了标题“量名、读法……”，行是回执原样的 how/name/state/value/where）：原“表 读数表 第 n 行没有收”逐行一句，改为“表 读数表 第 1–54 行的 how、name、state、value、where 没有收：这张表没有这几列；这张表的列是 量名、读法、来历、出处、读数，行里按列的 key 或标题写”，连着几行对不上的字段一样就并成一句；列写了 key 的写成“key（标题）”。② 有 sheets 又在最上一层写了 columns、rows（run 151）：句末接“：有 sheets 时，这些写在 sheets 里的那一张表中”。③ 一格里放了一整块（底子 146：排布事实的格引了整块读数回执）：“{格} 没有收：一格只放一个值，这里放的是一整块（n 项）；整块（例如回执的 rows）放在一张表的 rows 上”。④ “表 X 没有数据行”排在未填项最前（run 149：读数表只写了列，这一句原排在 100 处之后被截掉，回执里没有）。回执 warnings 不变。验收在 `tests/test_283_dropped_why.py`。lock 61f985d5a20e1df7 → d148a29b36839ee2（不含操作表的 lock 97f0d90357911972 → f323e6e0268c1fd2）。

> 2.8.2（工-13，架构组 12-10 15:10；以 2.8.1 为底；**卡上那句改写待签**；只装本机）：`result` 只核一列时，“<名>空：<理由>”里的名不限。域包 R9.4 的“格名”在实际写法里可以是列名、行的项名，或者照上游那一格写成上游的名（如“横梁净长CE空：……”写在“托盘区一水平交叉拉杆长度”那一行）；核几列时名仍要是列名或这一行的名。没有“名空：”开头的句子（如只写“没有读数标准：……”）照旧不算。卡上 `CHECK_EXPECT_280` 改为“这一行理由列里有一句“名空：理由”；只核一列时名不限，核几列时名写列名或这一行的名……”。验收在 `tests/test_282_result_head.py`（用 run 146 的真实写法）。lock 2764bdf5285f1ee7 → 61f985d5a20e1df7（不含操作表的 lock d8905f33d28338ce → 97f0d90357911972）。

> 2.8.1（工-13，端到端用的合起来的一版，架构组 12-10 14:15；**只装本机，不发版、不进登记库**）：以 2.8.0 为底并入 2.7.8，即 2.7.8 + 2.7.9 + 2.8.0 三版合一。checker.py 两边改的是不同的函数（2.7.8 改 cell/text 判定与 failed 不看 na 的那一处，2.8.0 加 result 与读数表 todo 行），自动合入，没有改字。lock 2764bdf5285f1ee7（不含操作表的 lock d8905f33d28338ce）。各版说明见下面几条。

> 2.8.0（工-13，负责人 12-10 10:39、10:40：每一格要么有值，要么有缺数理由；以 2.7.9 分支为底，**不含 2.7.8**；**卡上新句与没过时的话待架构组审、负责人逐字签**）：核对项加一种 `result 列A 列B … reason=理由列 [because=样子,样子] [sheet=表|*] [except=表,表]`。每一格要么有值，要么这一行理由列里有一句“<列名>空：<理由>”（几列可合写“图纸号、规格空：……”；句与句用“；”“;”“。”或换行隔开）。写了 `because=` 时理由要合其中一种样子，“…”代表任意字，例如 `because=图纸上没有…,规格库…没有…,…有矛盾，不能给数`（样子个数不限；理由句与样子都按 NFKC 比，全角逗号与半角同）；工具不内置哪种理由算数，只核有没有、合不合样子，不核说得对不对。没过时每格一句（`checker.RESULT_MISSING`）：“{行} 的 {列} 还没有结果：没有值，{理由列}里也没有写{样子}的理由”，几格用“；”连，超过 5 格写“等 n 处”。表没有数据行时标 na。卡上期望清单说明加 `make_registration.CHECK_EXPECT_280`，能力 kinds 加 result。验收在 `tests/test_280_result.py`。另：读数表里 state 为 todo、value 为空的行，where 有字（drawq 1.9.0 写的没读出原因）也算如实标的没读出，不报占位（`checker._honest_unread`）。lock ec3bb4f65916a37f → 71f6b20e40bb63ee（不含操作表的 lock 3b5ba02d2d36d504 → 86a84b535721dcbc），须重新认证与人签。

> 2.7.9（工-13 补四第 4 处，架构组 12-10 取甲；以 2.7.7 分支为底，**不含 2.7.8**，便于分开看效果；**未填项与 blanks 里的新句待负责人逐字签**）：格公式算不出、一路追到的空格是按条文留空的（`$count` 里 `{"$blank": 条文号}`）时，这一格不再进未填项——原来说“{格} 的格公式引用的 {源} 没有值”，模型会去填条文要它留空的格（审-23 横梁净长CE 一路）。① `model.expr_fail_notes` 对这种格不出句子（`_dropped_items` 里 line 为 None，warnings 的原因句“算不出：它要用的 X 还是空的（一路追到：Y）”照旧进诊断）。② 回执 `blanks` 在按规范留空的各条之后加 `model.BLANK_DERIVED`：“{cell} 用到的 {ref} 按 {clause} 留空，这一格跟着留空”，{ref} 是一路追到的那一格（根格），{clause} 是它的条文号；链上的每个格公式各一条。条文号只在 `$blank` 写法合格（非空、合 `BLANK_RE`）时才记进 `count_blank`，取到的必是完整条文号；取不到就不算这种情形，照旧出 `UNFILLED_CELL_EMPTY` 整句，不出半句。③ 根格不是按条文留空的，`UNFILLED_CELL_EMPTY` 原句不变。验收在 `tests/test_279_blank_derived.py`。lock 0c4fae01ab3408e9 → ec3bb4f65916a37f（不含操作表的 lock bf623ba721851059 → 3b5ba02d2d36d504），须重新认证与人签。
> 2.7.8（工-13 引-20，判-16“核对项核写法，不核结果”，负责人 12-10 08:56 口径；架构组 12-10 审定甲乙丙并把乙拆成四支；以 2.7.7 分支为底；**不加进模型的新句**）：`cell` / `text` 核对项在缺数时不判不过。① 甲：被核的格是格公式，且与核对项算式同式（`_canon`，引用按格的位置比），直接 pass，不求值，结果空不空都不管——值格写了指向读数表那一项的引用而读数为空，也是 pass。算不出的格公式的语法树记在 `Sheet.failed_nodes`，供这一判。② 乙：算式里引用的格为空、被核的格是（别的）格公式而上游空算不出、自检类被核的格为空 ⟹ 条目标 `na: true`、verdict 给 pass（沿用 2.6.2 的 na 约定：不算已过，不进 failed，汇总计入已签的“{j} 条这次不适用”）；`text` 模板引用的格为空同此。③ 被核的格什么都没写（既无格公式也无值）且不是自检类 ⟹ 语句没写，照旧判不过，话不变。④ 丙：写的是数或别的格公式、两边都有数 ⟹ 照旧比值。⑤ 找不到表、行、列，不是数，除数为零，算式写法认不出：照旧判不过。`_unmet` 与 failed_items 对 cell、text 也看 na。验收在 `tests/test_w20_check_writing.py`；`tests/test_r21.py` 自检类被核的格为空的 3 种由不过改为不适用（15 → 9 条不过）。

> 2.7.7（工-13 引-15，架构组 12-10 定甲；以 2.7.6 分支为底；**卡上新句待架构组审、负责人逐字签**）：表的 id 中文也收。读图循环 run 76 里七张分部表的 id 照表名写成“01立柱”“04吊梁、天轨”，入参校验不过整件被拒。① 表 id（`sheets[].id`、`sheet_order`、`derive.from`）的规则从“字母、数字、下划线，最多 32 个”改为“最多 64 个字，不能有空白和 / . , * = 引号”（这几个字符是引用写法的分隔），签名 pattern 与 `model.SHEET_ID_RE` 同一规则；行 id、列 key 不变。② 跨表汇总 `表id.列` 认数字开头、带顿号的 id（`formula.WIDE_QID`，只在原写法认不了时才走；`1.5` 这类数不受影响）；`@表id/行id.列` 认带顿号的 id。格公式“表/行/列”、核对项 `sheet=` 本来就按表名或 id 认，不用改。**旧行为要单独记下：2.7.6 及以前，`total(表id.列)`、`sumif`、`countif` 里的表 id 若是数字开头或带顿号（只有 2.7.7 才收得进来，但模型写的表名/列引用同样会走到这条路），公式不报错，只在未填项里说“某列的公式没有算出值”；以前一些算不出的格可能由此而来。** ③ build 里 id 仍必填（可省要改引擎合并规则，这次不做，登记）：引擎带 base 改表时按表 id 对位合并，id 要省得先改引擎的合并，另报。④ 卡上表 id 那一句改写（`make_registration.SHEET_ID_DESC`），被拒时的报错句改为 `model.SHEET_ID_RULE`。验收在 `tests/test_w15_sheet_id.py`。lock eae85cf17b8db8a7 → 0c4fae01ab3408e9，须重新认证与人签。

> 2.7.6（工-13 引-8；以 2.7.5 分支为底；**卡上新句待架构组审、负责人逐字签**）：核对语言加两种不写死表名的写法，域包里不用出现具体表名。① `sheets 列 sheet=名单表`：名单表这一列里写的每个表名（按表名或 id，NFKC 去首尾空白后逐字相同；空格与重复的跳过），工作簿里都要有这张表；没过时 `failed` 沿用 F3 的说法写“缺表 A、B”，`where` 是缺的表名。名单表没有数据行时这条不适用（`na`）；名单表或那一列不在照常算没过。② `sheet=*` 可加 `except=表[,表]`：整本类核对项（nonempty、range、unique）不核这几张表；`except=` 不和 `sheet=*` 一起写时报写法错。③ table.check 卡上期望清单说明多一句（`make_registration.CHECK_EXPECT_W13`），能力声明 kinds 加 `sheets`。金样不变。验收在 `tests/test_w13_listed_sheets.py`。lock a6522439f84106ab → eae85cf17b8db8a7（不含操作表的 lock 0c3cd9ff4acaf459 → c78e445e6f425b2e），须重新认证与人签。

> 2.7.5（判-13 第十一节、十一之二；负责人 2026-12-09 20:31 签四条、选“两条都改成只告知”；**卡上新句待负责人逐字签**）：表格工具不对表的内容提要求，表里该有什么由域包或这一单的核对项写。① 撤掉 2.7.4 的内置“有数据行”。没有行的表不再算没过，建表回执的 `no_rows` 警告照旧告知。② “先说上游原因”改由核对项触发：`rows` 写了 min≥1、这张表一行都没有、没过的那条，用已签的那句“{表} 没有行，只有列名”（加从它取数的表），排在最前，下游注“（由某表没有行引起）”；有行但不够下限的照旧“还差 n 行”。③ 内置“整列为空”“占位字”只提醒：条目照旧每表各一条、次序不变，verdict 一律 pass，有的时候带 where（诊断里一句 reason）；src 改为“有没有整列为空的列”“有没有‘待补’‘TODO’之类占位”。`optional` 照旧，点名的列不提醒。公式除以零照旧算没过，整行为空照旧只提醒。④ table.check 卡上内置那一句改写（`make_registration.CHECK_BUILTIN`）。金样只改 `c_builtin_placeholder` 一例（fail → pass）。验收在 `tests/test_w09.py`。

> 2.7.4（工-09 第一部分，判-13；以 2.7.2 @ebb9c2c 为底，2.7.3 草稿未并入；五句新字负责人 2026-12-09 批）：① 内置核对加“有数据行”：有列名没有行的表报“{表} 没有行，只有列名”，并点出从它取数的表；核对里 rows 写了 min=0 或没写 min 的表不报。② 没过的核对按上游在前排：空的源表先说，下游因它而没过的项后面注“（由某表没有行引起）”；checks 本身顺序不变，只排 failed。③ 读数表（列恰为 name/how/state/where/value）里 state=todo 的行如实标为没读出，不算占位。check 说明加两处（`CHECK_ADD_W09`）。lock d3975831064bdc41 → 11d12d3d1fe9b793，须重新认证与人签。验收在 `tests/test_w09.py`。

> 2.7.2（mengosv2 一期 06 施工卡 TB-3、TB-4；架构线 2026-12-03 23:01–23:05 审过方案；**TB-4 三处字负责人 2026-12-03 23:08 定稿；TB-3 重跑按写法判两组都是 9/10，架构线 23:23 判过；`CARD_272_REF` 与 `model.py` 的 `HINT_*` 照 @d999683 原句编成 26 号，负责人 23:26 逐字定稿**）：
> - **TB-3 单格引用写法**（E10 小实验、K-0 对照里出量表多数算不出：点号 `duqi.列数.value`、只写量名、`$ref` 引同表的格）：不改语法、不多认写法。卡上（build、check、export 三份各一处）把“用 表名/行名/列名 指别的格，”扩成 `CARD_272_REF`：斜杠三段、同表也写表名、点号只用在跨表汇总的函数里、同表算出的格写格公式不写 `$ref`。
>   算不出时回执 warnings 给准原因：点号三段换成斜杠能对上一格 ⟹ `HINT_DOT_PATH`；名字不是本表的列、却是某张表里唯一一行 ⟹ `HINT_ROW_NAME`。其余照旧。
> - **TB-4 样式加 `editable`（可否更改）**（负责人 22:59“不可更改只是一个样式气质”，23:04 要正向属性）：布尔，不写即可以改；只在列的默认样式、行与格的 `$style` 三层收（叠法照旧，格上写 true 可解开列上的 false），表头、合计行、条件规则里写了拒。视图照样带出；Excel 不保护、说明区不写。
>   渲染器（以 2.7.1 为底）不可更改的格画成浅灰底、极淡细斜纹、字略浅、鼠标 not-allowed（负责人 23:01 定样子，不画锁），不能选、不能直接改，点了发 `mengos.select_denied` why_not `locked` 带通用提示句（定稿）；宿主给的 `locks` 撤掉。表格工具不另拒（架构线 23:01 定：拦在渲染器与引擎两处现成入口）。
> - **人填**（架构线 12-03 23:15 定走 `mengos.marks`，不进样式、不进契约 0.3）：渲染器认宿主转来的 `mengos.marks`（外壳与长文相同 `{steps:[{step, …}], upto}`，表格每步 `{changed, followed, human:[{at:"表id/行id/栏键", kind:"human", …}]}`，单张表写法表 id 为 `_sa`），只画 upto 那一步的 human：格左边一道细蓝线，右上角小字“人填”（C2 定稿字）。changed、followed 一期不画。
> - **直接改两处改错**（架构线 17 第十节，表格卡线程报）：① 公式列（列上写了 `formula`）的格直接改不问 B6，直接拒，发 `mengos.select_denied` why_not `locked`，带定稿句 J2“这一格是算出来的，目前不能直接改。”；格公式的格（输入列里写了 `{$expr}`，视图 `exprs`）才问 B6，点“改”带 `confirm_formula`（2.7.1 把两种弄反了）。② 发给引擎的 `mengos.select`、`mengos.edit` 与选区句柄里，列名用工具入参里有的名字：作者写了 key 用 key（被丢掉的不合规 key 用别名），没写用标题；视图列加 `ref`（只在和 key 不同时写出），渲染器发请求时用它，视图给没写 key 的列编的 c1、c2 不进请求，引擎不加对照表。表模型重读后分不出 `c<序号>` 是不是作者写的，一律当工具编的换成标题。人填的 `at` 栏键是 key 或标题，有一个对上就算。注意：标题里带斜杠时，句柄 `cell:表/行/列` 会多切一段（引擎按斜杠拆句柄时要留意）。
> - registration 改了，lock 变，须重新认证与人签。验收 `tests/test_272.py`（含一例与读图器无关的报价表“合同单价”列）；浏览器走查 `tools/check_renderer_editable.cjs`（夹具 `tools/make_editable_fixture.py`），21 项全过（含人填三项、列名三项、B6/J2 四项）。

> 2.7.1（mengosv2 设计 1.2 一期 TB-2；渲染器契约 0.3，架构线 17 号第七节第 7 条）：只改渲染器，工具、执行体、给模型看的文字、lock 都不变（renderer/ 不在 lock 内，TL-25）。渲染器声明契约 `0.3`，宿主回哪一版按哪一版画（0.1、0.2 的宿主照旧只读）。0.3 下：① 宿主在 `mengos.render` 里给 `locks`（每项是引擎 `direct_edit` 行 `by-id-rows` 的定位 `{sheet_id?, rows?, cells?}` 加一句 `message`），引用来的格底色淡一档、左缘一道细线，悬停与点击都只给那一句（点了发 `mengos.select_denied`，`why_not: "locked"`，`message` 原样），不能选、不能改；② 宿主给 `direct_edit: true` 时可直接改：双击一格（或选中一格后按 Enter）原地改，Enter 交、Esc 放弃，交出去发 `mengos.edit {sheet_id, cells:[{row, col, value}], confirm_formula?}`，能不能改以引擎为准；宿主回 `mengos.edit_result {ok, message?}`，没成在格旁显示宿主转来的那一句，成了宿主用新的一步重发 `mengos.render`。算出来的格先问一句（逐字批 B6 定稿句），点“改”才带 `confirm_formula` 交。编号、组头、小计、合并行、派生表的格照旧不能改（同选区的拒因）。新给人看的字：B6 两个按钮“改”“不改”（占位，送负责人逐字定）。

> 2.7.0（mengosv2 EG-7 操作由包声明，规格 17 T-6，架构线格式件 17 §二，架构线 2026-12-03 20:42 定三包各带操作表、随 EG-7 同次上线）：在 table 2.6.9 上只给包清单加 `operations` 段（操作表）。三行：`local_edit`（`table.build`，`tooled`，`by-id-rows`，`requires` `table-pro`）、`direct_edit`（`table.build`，`by-id-rows`）、`refetch`（`table.build`）。`direct_edit`、`refetch` 两行供 EG-8（人直接改、重取，不调模型）；只有 `local_edit` 行挂 Pro 门槛（负责人 2026-12-03 20:32 定）。`requires_hint` 是 mengosv2 原 pro-gate 的提示句原样搬来，一字不改。`lock.py` 照安装器 `recomputeToolsLock` 把 `operations` 追加进 lock（登记资产之后，⟨"(operations)"\0 规范 JSON\0⟩），lock `0cf8a99ef9bac49b` → `7350a5b6257cfecf`；去掉这一段算回 0cf8a99ef9bac49b。执行体与给模型看的文字都没改，登记资产只换 lock 值；lock 变，须重新认证与人签。在册条目由装包流程按本清单生成，不手填。验收在 `tests/test_operations.py`。

> 2.6.9（K-0 第五轮复跑新乙首写 10/10，用户 2026-12-03 定稿；交接卡 mengosv2 claude/pm-handoff `pm-handoff/pm/cards/表格卡末句定稿-交表格工具线.md`）：表格卡上的引用说明句换成定稿句。
> 原 2.3.3 那句“格里的值取自某张回执时，写 {"$ref": "回执id#路径"} 代替它：……”整句换成：整张表的行取自回执里一整块行（如取数回执的 readings.rows）时，rows 整个写成一条
> `{"$ref": "回执id#/readings/rows"}`，由引擎整块搬入（LD-E1，08 PD-1e、17 TL-30f）；只有零散的单格才逐格写引用；要一起交的几张表都写在 sheets 里一次交出。
> 逐字见 `tools/make_registration.py` 的 `CARD_269_FINAL`（标点也算）。build、check、export 三份各一处；`$count` 说明与字段描述里的单值 `$ref` 不动；签名、执行体不变。
> lock 变，须重新认证与人签。验收在 `tests/test_269_ref_sentence.py`（逐字、各一处、还原后钉 2.6.8 说明哈希）。

> 2.6.8（mengosv2 实验-图纸端到端E7 2026-12-02 §11.1；09 LP-16a、17 TL-21a 补句，立法者 2026-12-02「同意」）：整本类核对项（`sheet=*`）按表判适用。
> 核对范围是有这几列的表；其中没有数据行的表，这条对它不适用，不计入该条结论（`checker._whole_book` 先剔除空表再逐表核）；范围里的表全都没有数据行时整条标 `na`。
> 以前一张按要求只留表头的空表会让 `range 数量 min=1 sheet=*` 整条成为 unknown，引擎版本闸据此判“丢了已通过的核对项”；现在不会。真不过的照样不过。
> 单表的核对项、跨表两类、`cell` / `text`、`unique` 与 `nonempty` 的整本类结论都不变（空表本来不贡献行）。给模型看的工具卡一字不动；lock 变，须重新认证与人签。验收在 `tests/test_268_whole_book_na.py`。

> 2.6.7（mengosv2 实验-残差口径对照 2026-12-01 §17.5、§17.7；立法者 2026-12-02「同意。」）：两处，都是“只能用可用函数”这条子要求的公示。
> ① 未填项里“用了不在可用函数里的”两句，句末接完整的可用函数清单：`表 {表} 列 {列}（{标题}）的公式用了不在可用函数里的 {f…}；可用函数：round、abs、…、countif`，
> `{格} 的格公式用了不在可用函数里的 {f…}；可用函数：…`。清单由求值器的函数表生成（`formula.FN_NAMES`／`FN_LIST`，次序同 FUNCS、AGG、XFUNCS），顿号连；
> 不加现值、应值、改法、原因。其他句子（引用缺值、除数为零、U5／U6 兜底）、failed（F1–F6）、summary（S1）不动；诊断文件逐字不变。
> ② 表格卡（build、check、export 三份的 table 说明）上原来分散两处、缺 sqrt、sumif、countif 的函数说明合成一处完整清单（`tools/make_registration.py` 的 `CARD_FN`，
> 同样从函数表生成），写明 round、roundup、rounddown、ceiling、floor 写一个或两个参数（照 FUNCS 的元数）；别处列举函数的地方改成指向这一处（`CARD_267`）。
> 能力声明 formula_functions 也改由函数表生成（值不变）。验收在 `tests/test_267_fn_list.py`。lock 变，须重新认证与人签。

> 2.6.6（mengosv2 实验-残差口径对照 2026-12-01 §16.4–16.5；立法者 2026-12-02 批句式）：只改未填项（unfilled）里“公式没有算出值”一类。
> “公式算得出”拆成子要求，逐条报未满足的那一处：列公式用了不在可用函数里的函数 `表 {表} 列 {列}（{标题}）的公式用了不在可用函数里的 {f1}、{f2}`；
> 格公式同理 `{格} 的格公式用了不在可用函数里的 {f…}`；`{格} 的格公式引用的 {Z} 没有值`；`{格} 的格公式除数为零`；其他算不出的仍是 U5／U6。
> 不给“（可用：…）”、现值、改法、原因；原文照旧写进诊断文件。判定取求值器的结构化结果：`formula.FormulaError.fns`（parse 从词法结果取式里不在可用函数里的函数名）、
> `t.expr_fail` 的种类与所引格的定位；不解析原因文本。列公式不引用别的格、整列除零只告警，所以列公式只有第一类进未填项。
> 卡上 S4 在“没有算出值的格或列公式”后补括注“（用了不在可用函数里的哪些函数、引用的哪一格没有值、除数为零）”。failed（F1–F6）、summary（S1）、
> S2、S3、S5、K1–K5、output 的形状不变。验收在 `tests/test_266_unfilled.py`。lock 变，须重新认证与人签。

> 2.6.5（mengosv2 17 TL-4c 回执即模型所见、TL-21a 条目契约与 report.na，立法者 2026-12-01；工程设计-table265与na闸 2026-12-01 §1.1）：
> output 只放结果与各要求的状态；诊断与解释写进产出文件（files），供人查，不进模型。
> **table.build、table.export**：output 去掉 `warnings`，`stats` 去掉告警条数；告警全文（2.6.4 的 `warnings` 逐条原样）写进 `<名>.diagnostics.json`
> （files 里 role `table.diagnostics`、format `json`；没有告警时不写）。
> **table.check**：`checks` 条目只留 `line、src、kind、verdict、na、hint、cells、restates、inputs、where`（`cells` 的形状不变）；
> `reason、expected、actual、problems、message、self、tol、note` 只进 workdir 的 `check-report.json`（role `table.check.report`，内容即 2.6.4 形状的整份结果）；
> output 加 `files`（没有 workdir 时为空数组）。`summary` 只计数（S1，常量 `checker.SUMMARY_*`）。核验接入声明 `verify.report` 加 `"na": "/na"`。
> 卡上说明 S2（failed）、S3（checks）、S4（unfilled）、S5（每类要求的未满足部分怎么报，check 的 output_schema 顶层说明）集中在
> `tools/make_registration.py` 的 `CARD_S2_FAILED`…`CARD_S5_UNMET`。S1–S5 是 Fable 审定稿，逐字待用户确认。
> failed、unfilled、verdict、covered、cells、restates、inputs 与 2.6.4 逐条相同（`tests/fixtures/out_264.json`，由 `tools/make_out_264.py` 在 2.6.4 上录）。
> **签名前定稿（工程设计 §三，立法者 2026-12-01「确认开工」）**：卡上与 2.6.5 行为不符的旧句改字 K1–K5（常量 `CARD_K1_CHECK`…`CARD_K5_EXPR`；
> K1 check 顶层说明、K2 expect 说明、K3 build 顶层说明、K4 能力声明 excel_recalc、K5 三张卡共用的 table 说明）；
> S2、S3、S5 接进 table.check 入参顶层说明（K1 之后），S4 接进 table.build 入参顶层说明（模型只看得到入参说明），output_schema 里的同句保留；
> S1 各段只在有数时写、用“；”连：`n 条核对项未满足，共 m 处`、`k 条核对项核不了`、`j 条这次不适用`，n、k 都为 0 时第一段写 `适用的核对项都已满足`。
> lock 变，须重新认证与人签。验收在 `tests/test_265_contract.py`；测试取诊断文件、核对报告、还原卡上改字用 `tests/diag.py`。

> 2.6.4（mengosv2 工程设计-残差契约口径 2026-12-01 §T；用户 2026-12-01 批的一句话规则，新句式逐字确认）：
> 残差 = 每条要求的未满足部分，按该要求本身的粒度如实给出：哪条要求、哪几处、还差多少；不给原因，不给改法，不复述对方现在写了什么。
> **failed**（`table.check`，17 TL-21a report.pointer）：句式 F1–F6，常量在 `checker.py` 的 `FAIL_*`——
> `核对项“<原文>”未满足`（cell、text 类与没有位置可说的整类）；`……未满足：<where 前 5 项>[ 等 <n> 处]`；`……未满足：缺表 <表名>`（本工具自己判定，不解析 reason）；
> `……未满足：还差 <k> 行` / `多了 <k> 行`；作者的“# 提示”照附 `。提示：<提示>`。整类在前、按格同一行并成一句（“；”）不变。
> 不再出现“没过：<reason>”“（现有…要求…）”“现为…应等于…把这一格改成它”与自检类“不要直接改它，重新读…”——这些照旧留在 `checks` 条目的 `reason`、`message` 里（审核记录，条目逐字不变）。
> **unfilled**（`table.build`，17 TL-30e）：句式 U1–U7，常量在 `model.py` 的 `UNFILLED_*`——`<格> 未填`、`表 <id> 没有数据行`（不变）；`<格> 没有收`；`表 <名> 第 <n> 行没有收`；
> `表 <id> 列 <key>（<title>）的公式没有算出值`；`<格> 没有算出值`；`表的最上一层的 <键> 没有收`。原来写在未填项里的原因原句移到回执 `warnings` 末尾
> （code：`top_level_dropped`、`formula_dropped`、`column_dropped`、`row_dropped`、`cell_dropped`、`expr_fail`），`stats.warnings` 不计。
> 卡上 `unfilled` 的说明改为“未填项：必填列没有值的格、没有收或没有算出值的格、没有数据行的表，每处一条，只说是哪一处；为空表示没有未填项”。函数集、`x-mengos-expr-params`、build 卡分工句不变。
> lock 变，须重新认证与人签。验收在 `tests/test_264_contract.py`。

> 2.6.3（mengosv2 工程设计-E6修法 2026-12-01 §A、§E）：
> **A**：`table.check` 回执的 `failed`（核验接入声明的 `pointer`）收齐整表类没过的核对项——`rows`、`columns`、`order`、`unique`、`nonempty`、`range`、`total`、`sorted`、`match`、`sum_equal` 与 `(内置)` 各条，
> `verdict` 为 `fail` 且不带 `na` 的每一条一句：`核对项“<原文>”没过：<reason>[：<where 前 5 项>][（现有 <actual>，要求<expected>）]`，次序同 `checks`，排在按格两类之前（下一轮只看得到前几条，缺表、缺列先看到）。
> 按格两类的句子、`verdict`、`checks`、`summary` 不变。句式常量在 `checker.py` 的 `WHOLE_FAIL_*`。
> **E**：`table.build` 的说明在“一格的值由别的格算出时写成格公式……整列算法相同的一律用列公式。”之后加 `$expr` / `$calc` 分工一句（`tools/make_registration.py` 的 `ADD_263`），只进 build 卡，核对、导出两份不加；函数集与 `x-mengos-expr-params` 不变。
> 两句进模型的文字是草稿，逐字待用户确认。lock 变，须重新认证与人签。验收在 `tests/test_263_failed_whole_table.py`、`tests/test_263_card_division.py`。

> 2.6.2（mengosv2 工程设计-结果分级与按需适用 2026-11-30 步 5；17 TL-21a 条目契约加可选 `na`，立法者 2026-11-30 已裁第 5 项）：
> `table.check` 回执的逐条结果里，被核的对象没有数据行时这一条加 `"na": true`（“这次不适用”）；**`verdict` 照常给，总判定、`failed`、`summary` 都不变**——
> 老引擎读到新回执行为不变，新引擎读到老回执也不变（没有 `na` 就当都适用）。标的情形：`nonempty`、`unique`、`range`、`total`、`sorted` 指明的表没有数据行；
> `match`、`sum_equal` 的目标表没有数据行，或来源表全都没有数据行；`sheet=*` 的全部表都没有数据行；内置“没有整列为空”“没有占位”那张表没有数据行。
> **不标**：`columns`、`order`、`optional`、`rows`（核表头、列序、可空列、行数），按格的 `cell` / `text`，表不存在（照常不过）。
> 给模型看的工具卡一字不动；`registration.json` 只在 `table.check` 输出 schema 的条目里多一个可选 `na`（布尔）。lock 变，须重新认证与人签。验收在 `tests/test_262.py`。

> 2.6.1（mengosv2 读图器 2.0 第 2 轮设计 T6）：列的 `key` 写了不合规的字符（如中文“量”）时不再整张表被拒——签名里列的 `key` 只要求是非空字符串（去掉 pattern），
> 执行体不拿它作 key（key 照“没写 key”补成 `c<序号>`），留作这一列的别名：对象行、公式、核对项里写它照样找得到这一列（`Sheet.find` 依次认 key、别名、标题）；
> 回执 `warnings` 记一条 `key_dropped`（提示句是逐字稿草稿）；表模型里写出 `alias`（只在有时写出，旧表的表模型逐字节不变），重读表模型时照样认。合规的 key 照旧。
> 几列写了同一个不合规 key（比时去空白、NFKC、不分大小写）⟹ 与合规 key 重复同样整件拒，拒因同一句“列的 key 重复：…”。
> 说明文字不改（仍写“字母、数字、下划线”）。
> registration 改了，lock 变（196434efb6c80a9c → 见 registration.json），须重新认证与人签。验收在 `tests/test_261.py`、金样 `b_key_dropped_261`；
> `tests/strip250.py` 的反向对照把列 key 换回 ID 的 pattern。

> 2.6.0（mengosv2 DXF 实验定版，并入未合的草稿 2.5.0–2.5.3（包仓 #60、#62、#64、#66）；功能清单《表格引用与 COMPARE》A1–A6、B2、B3、补一 D1、D3、D4，立法者 2026-11-23/24 定）：
> - **数量容器 `$count`**（2.5.0）：行里写 `{"$count": {列名: 值}}`，并入这一行；列可写 `count: true` 按必填对待（2.5.1）；按规范留空写 `{"$blank": "条文号"}`（2.5.2）。
> - **格公式认“表名/行名/列名”**：`{"$expr": 式}` 写在哪种格里都收（`$count` 里、直接写的格、文字列）；能跨表；被引的格是算式先算它；函数表加 sqrt。核对项与格公式用同一个找格（`model.locate`：行认 `$id` 或前三列里逐字同名，没有就说没有）与同一个求值器（formula.py）。旧写法 `@行id.列` 照收，说明里不再出现。
> - **一格写法不对只这一格不收**：写不通、指不到、所引的格空、成环、整数列算出小数、除以零、键名不认识、多套一层、写了表里没有的列——这一格不收，原因进未填项；行宽不对等行级错误仍整件拒。没写 type 而有格公式的列按 number。
> - **table.check 按格核对**（2.5.3）：`cell 表/行/列 = 算式 [tol=]`、`text 表/行/列 = "模板"`（判“含有”，模板里可写 `{=算式}`）；行尾可带作者提示“ # 提示：……”，未过时接在话后；回执多 `failed`（逐条未过项，一句一条；同一行的几条并成一句）。每条核对结果带 `cells`（被核的格与读到的格）、`restates`（被核的格是格公式且核对项就是它）、`inputs`（沿格公式追到底的读出量）、`self`（自检类：算式里含被核的那一格）。
> - **核验接入声明** `verify {for: [table], input: {table: {$best: "/table"}, expect: {"$checks": true}}, predicate: {/verdict equals pass}, report: {pointer: "/failed", checks: "/checks"}}`：核对项占位由 mengosv2 PLAN 换成选中规范包的核对项（15 MF-1k）；report 指明逐条未过项与逐条核验结果的位置（17 TL-21a report）。登记里没有任何领域的行名、算式。
> - **导出标黄**：table.export 读产出记录顶层的 `export_marks.expect`（引擎附的这份任务的核对项；不在入参签名里），只标数字格：没有出处的数（引擎记号）、由它算出的格、有值而没有任何通过的核对项核到或读到的格；被核到的格、有出处且被通过的核对项读到的格、用到的格都不带标记的格公式不标。有标黄格的表最后一行写“标黄数字：未严格审计”（不进合计、不算数据行）。没有核对项的任务只标没有出处的数。build 产出的 xlsx 不标。
> - 进模型的文字改动逐字见 mengosv2 发版 PR 与本包 PR 正文；`tools/make_registration.py` 补齐到与 registration.json 一致（table.check 的 cell/text、failed、verify），registration 由它生成。
> - registration 改了，lock 变，须重新认证与人签。`tests/conftest.py` 把钉旧行为的用例按名跳过（原因写明），新验收在 `tests/test_250.py`–`test_252.py`、`test_r19.py`–`test_r21.py`。

> 2.4.0（mengosv2《规格改句草案-未填项位置声明与交付子目标结论-2026-11-22》§六 A；立法者 2026-11-22 裁定第 1、2 项；17 TL-30e）：
> - **按行 $id 并入**：table.build 的 rows（单表、多表两处）合并标注由 append 改为 by-id（id 键 `$id`，即 2.2.0 起已有的行 id）。带 base 的增量只能写带 `$id` 的对象行：`$id` 相同的并入原来那一行、只改写到的格，没有的加在后面；缺 `$id` 的行合并报错（by-id 元素缺 id）。不带 base 整表重写照旧可写数组行。新增的整张 sheet（by-id 加 sheet）整件并入，不逐行合并。
> - **必填列**：列对象可写 `required: true`。必填输入列的格缺席、null、空串 ⟹ 未填；工具不因此拒收，只在回执里列出。公式列、编号列由工具生成，不列。表模型只在为真时写出 `required`，旧表的表模型逐字节不变。
> - **未填项清单**：table.build 回执新增 `unfilled`（字符串数组），output_schema 标 `"x-mengos-unfilled": true`。每个必填而未填的格一条（`表 <表 id> 行 <$id> 列 <key>（<标题>）未填`；行没有 `$id` 时写 `第 n 行（没有 $id）`；单表写法没有表 id 时写 `“表名”`），某张表没有任何数据行也报一条（`表 <表 id> 没有数据行`）。最多 100 条，超出时末条写“还有 n 处未列出”。次序稳定：表按 sheet_order（没写按 sheets 里的次序），表内按成表后的行序、行内按列序；引擎只取前 batch_max 条，要先补的表排在前面。带 base 的增量里出现数组行或不带 `$id` 的对象行 ⟹ 合并报错（by-id 元素缺 id，引擎判 TOOL_FAILED），不静默追加。
> - **分数串**：声明了数值类型的列（integer、number、money、percent）里，形如“整数/整数”的字符串按分数读（如计算器回执的精确值串 "4129/1380"，存十位小数）；整数列读出非整数照旧拒，拒因写明分数值与近似值；文本列、未声明类型的列照旧当文字；根式、π 等不认。
> - **整数列格公式算出小数**：拒因后接“；式里的值：<各操作数> = <值>”（本行的列按列标题，别格按 @行id.列）。
> - 卡上说明新增三句、改一句（逐字写法为草稿，以回放读数定，见 tools/make_registration.py 的 ADD_240、EDIT_240）。
> - registration 改了，lock 变，须重新认证。`tests/test_230.py` 比对 main 前先剥 2.4.0 的改动（_strip_240）；test_contribution、test_210、test_220 的 append 用例改按 by-id；table-merge-cases 三例改写、新增一例；新增用例在 tests/test_235.py。

> 2.3.5（mengosv2《逐字稿-table行宽歧义拒因与编号列type吸收-证件与签名一并报-2026-11-22》F1、F2；进模型的文字照立法者 2026-11-22 认可的 F2 r2 原文）：
> - **F1** 编号列写错 type 静默吸收：numbering outline 一律按 text；seq 只认 integer、text，其余按 integer。不报错、不加 warning，对齐随规范后的 type。原两句拒因删去。
> - **F2-1** 三件 `table` 字段说明的 rows 句统一为“rows 每行一个数组，按 columns 的顺序每列一格，格数等于列数；每格是字符串、数字、true/false 或 null（空格子）；公式列、编号列的值由工具生成，这两列的格写 null。”check、export 另补“行也可以写成对象（列的 key 或标题 → 值），缺的格子为空。”；formula 说明末尾去“，行里不用写”。B1 引用句照旧紧跟 rows 句。
> - **F2-2** 格数不对的拒因只陈述规则：“第 i 行有 k 格，这张表有 n 列；数组行每列一格”，提示“公式列、编号列的格写 null；行也可以写成对象（列的 key 或标题 → 值）；改了列要把已有的数组行按新列重写”。
> - **F2-3** 兼容：全宽、只写输入列、不写公式列（无歧义时）静默照旧；公式列数与编号列数都 ≥ 1 且相等时，宽 n − f 有两种对位，改判为拒；不写编号列、保留公式列位的宽度没有旧读法，拒。金样 `t2_02_seq_after_delete`（f = m = 1、宽 8）照新卡改写成全宽（公式列格写 null），期望不变。
> - **一次报全**（立法者 2026-11-22 定 A）：同一张表里列 type 声明（被公式或合计引用却没写 type）、逐行行宽、逐格内容（只对行宽合格的行）彼此独立的输入错误收齐后一起报：回执 `error` 照旧填首个错误的 message、where、hint；不止一处时另带 `error.errors: [{message, where?, hint?}…]` 列出全部，拒因都是现成句子。列定义一类彼此有依赖的错误照旧遇错即停。
> - registration 改了，lock 变，须重新认证。`tests/test_230.py`、`tests/test_contribution.py` 比对前把 rows 句与 formula 说明换回 2.3.4 原文（ROWS_235）；新增 `tests/test_235.py`。
> - 下文“数组行……等于非公式列数”一类旧说明以本条为准。

> 2.3.4（mengosv2 交付子目标，17 TL-25 v0.2.130）：只在包清单 types[] 给 table 加 title“数据表”，lock 不变。

> 2.3.3（mengosv2 工单 P4；进模型的文字照立法者 2026-11-21 批定的 P5 B1 定稿原文）：三件 `table` 字段说明加引用写法一句，执行体不改。
> - **B1**：“格里的值取自某张回执时，写 {"$ref": "回执id#路径"} 代替它：回执id 照输入材料里那张回执的 id 原样写；路径从回执顶层起照键名逐层写，每层前面写一个 /，所以路径以 / 开头；数组写序号（从 0 起）。”build 接在“每格是字符串、数字、true/false 或 null（空格子）。”之后；check、export 里那句以“；”接“有公式列时可以只写非公式列。”，接在这整句之后（调度 2026-11-21 定落点）。
> - registration 改了（`family_version` 照旧写 2.2.0），lock 变（0107cfe8935a2620 → f35bbd71664cd7bb），须重新认证。`tests/test_230.py` 去掉 B1、B2 两处后与 2.2.0 逐键相同；`tests/test_contribution.py` 的“只加不改”剥句表加 REF_ADD。

> 2.3.2（mengosv2 工单 P4，设计-模型指程序抄 §五；进模型的文字照立法者 2026-11-21 批定原文）：只改三件 `table` 字段说明一处，执行体不改。
> - **B2** “编号列写 numbering: outline…或 seq（1…n），值由工具编”前加“序号、”两字（序号列就是 2.2.0 起已有的 `numbering: seq`）。引用写法一句（P5 B1）暂缓，本版不加。
> - 序号不在入参里：工具每次重编，模型在序号列格里写了数也不用（出 `formula_value_ignored` 警告），所以不进证件账（mengosv2 08 PD-1e 只核入参的数据字段）。`tests/test_232.py` 钉双跑一致、排序与插删行后照规则重排、写了不用。
> - registration 改了（`family_version` 照旧写 2.2.0），lock 变（21248d86fa25fb1d → 0107cfe8935a2620），须重新认证。`tests/test_230.py` 的“入参与 2.2.0 逐键相同”改为去掉“序号、”后逐键相同。

> 2.3.1（渲染器选区；只改 `renderer/`，工具代码、登记与 lock 都不变，lock 仍为 2.3.0 的值，认证继承 TL-25）：mengosv2 局部追问 r10 §3.2、§十二 待定 3（推荐做法，工单 P-2），立法者 11-18（多处选区：同一张表、同一种，至多 200 格；修饰键 Ctrl / ⌘）。读 2.3.0 产出台数据的 `id`、`ids`、`src`、`col_kinds`。
> - **选法**：拖选格 = `cells`；点行号（可拖多行）= `rows`；点列头 = `column_def`（这一列的定义）。公式列的格吸附成该列的公式（`formula`），带式的输入格不吸附；输入格与公式列的格一起选，出两个收窄按钮“只改其余的格子”“改‘某列’这一列的公式”。
> - **不可选**：合计（`totals`：“合计由表格工具算出，不能单独选；要改合计，改上面的格子或公式”）、编号列的格、生成的组头、小计、合并行、派生表的行，发 `mengos.select_denied {why_not, message}`（totals、numbering、group、subtotal、merged、derived），带一句原因；超过 200 格（`too_many`）、加选的种类不同（`kind`）同样。
> - **判据按缺什么写**（立法者 2026-11-19，不认版本）：行上没有 `src` 而这张表有分组或合并（`layout`）⟹ 这些行不能选，`why_not: "no_row_source"`，原文“这张表分了组，行对不回原表，不能单独选”；表数据里有 `derive` ⟹ 按派生表拒（行上没有 `row_kind` 也照拒），用“派生表”那句。2.2.0 做的普通表照常能选。
> - **加选**：按住 Ctrl（Mac 上 ⌘）再选，同一张表、同一种才并，消息带 `additive: true`，`handles` 是当前全部选中；列的定义、列的公式一次一处。
> - **消息**：`mengos.select {handle_id, handles, kind, sheet_id, cells? [[行id, 列key]], rows? [行id], col?, label, anchor, additive?}`；句柄 `cell:表id/行id/列key`、`row:表id/行id`、`col:表id/列key`、`fx:表id/列key`。**行键用 `$id`，没写的用入参 `rows` 里的 `#序号`（分组挪过行时取视图的 `src` 对回）；表键用表 id，没写的用 `sheets` 里的 `#序号`**（包不补 id，单表写法为 `#0`）。宿主回 `mengos.open {handles}`（描边）、`mengos.close`、`mengos.busy {handles}`（呼吸）；只画线，不碰表格自己的底色、字色。
> - **排序挪到列头里的小箭头**（点列头本身改为选列定义）；有分组、合并的表照旧不排序。
> - 悬停小标：公式列的格写“公式（整列）：…”，编号列的格写“编号由工具生成”，带式的格照旧写格公式。
> - `tests/test_renderer.py` 9 条（静态）；浏览器走查 `tools/check_renderer_select.cjs` 22 项（含 2.2.0 做的普通表、分组表、派生表各一份，夹具 `tests/fixtures/views_220` 由 `tools/make_views_220.py` 在 2.2.0 代码上做）。

> 2.3.0（mengosv2 局部追问设计 r10 §3.2、§四、工单 P-1；本版取代 r9.2 B1 的做法）：**只加产出台数据的输出字段，入参不动**。三件工具的 `input_schema` 与 2.2.0 逐键相同，`table.build` 的输出不加字段；不收 `row_patch`，不出“规范化入参”，包不补表 id、行 id，不保留 `_r`、`_s` 前缀，不加报错；登记顶层没有 `local_patch`。局部修改的契约由引擎从 `table.build` 入参契约里的节点原样取来（选区即契约）。
> - **产出台数据新字段**（每张表）：`id` 表 id（入参写了才有）；`ids` 各行的 `$id`（没写的为 null，全没写不给）；`src` 各行对应的入参行序号（有分组或合并就给，原序也给；立法者 2026-11-19 第十一件）；`col_kinds` 列一级的单元种类（input / formula / numbering）；`deps` 公式列引用的列（`columns`）与带式的格引用的格（`cells: [行, 列, [[表id, 行id, 列key]…], [同行引用的列…]]`）；派生表 `row_kind: "derived"` 与 `derived_keys`（来源行“表/行”的集合，派生表的行不可选）；`layout_keys` 生成行（组头、小计、合并行）的键，与 `layout` 逐项对齐，数据行为 null。
> - 没写 id 的表、行，宿主按“#序号”定位：表在 `sheets` 里的序号、行在入参 `rows` 里的序号（分组时用 `src` 对回）。
> - 旧输入的表模型、Markdown、CSV 逐字节不变，xlsx 逐格相同；产出台数据只多上述字段（`tests/test_contribution.py` 整表金样照旧）。`tests/test_230.py` 9 条。
> - **2.2.0 做出的表逐字节不变**（架构线补查 b）：`tests/fixtures/out_220.json` 由 `tools/make_out_220.py` 在 2.2.0 代码上录，覆盖 `golden_cases.json` 里每条成功的 `table.build`、`table.export`（77 条）；本版同一入参：表模型、Markdown、CSV 逐字节相同，产出台数据去掉上述新字段后逐字节相同，xlsx 逐格相同（`tests/test_out_220.py`）。
> - model.py、render.py 改了，lock 变为 `21248d86fa25fb1d`（原 `7055a72c7b0db91d`；立法者 2026-11-19 第十一件：有 layout 一律给 src），须重新认证。

> 2.2.0（执行令《首发后-table包2.2.0》，调度 11-12 派单；依据 mengosv2 #710 §5.5–§5.8、§6.3、§6.3a，#711 §2.5–§2.7、§六，返工稿 #717（§六 调度已定：层级按一列文字映射、合并行不算格级覆盖、T9-06 判部分），kernel-spec v0.2.98 08 PD-1e、17 TL-30/TL-30b，引擎 #719 对包的两条要求）：G7–G11 与 G17 的包内一项。**只放宽**：只加可选字段、枚举值、函数、核对项、告警码与输出字段；不带新字段的合规输入，表模型、Markdown、CSV 照旧逐字节相同（`tests/test_contribution.py`；入参 schema 剥掉 2.1.0、2.2.0 的新增项后与 1.0.1 逐键相同）。
> - **G17 格公式**：输入列的格可写 `{"$expr": 式}`（数、函数、本行的列、`@行id.列`、`@表id/行id.列`），行带保留键 `$id`；`rows` 上声明 `"x-mengos-expr": true`（引擎沿 properties/items 可达），格的 schema 收 `{"$expr"}`；公式列、编号列的格写 `$expr` 回 BAD_INPUT（工具把关）。整本表一起算、成环报错；每格在 Excel 里写自己的公式（别表加引号）。取整的步长、位数可省（`ceiling(x)`、`roundup(x)`、`round(x)`），导出时补全为 `CEILING(…,1)` 等。不连续函数照 G4 用双精度再算一遍，不同就告警。
> - **G8 编号**：`numbering: seq | outline`；层级来源 `outline_from {column: 一列文字, levels: {文字: 1–4}}`，不收整数层级列。编号每次重算，存为文字（1.10 不会变成 1.1），层级为空不编。
> - **G7 分组与小计**：`group {by: 列}`（组头由工具生成，同组的行排到一起）或 `{by: "outline", rest_label}`（层级 1 的行自己就是组头，仍是数据行）；`subtotals`；行种类 group、subtotal 可在 `row_styles` 着色。Excel：分级显示，小计与合计写 `SUBTOTAL(…, 看得见的数据行)`。
> - **G9 按键合并**：`merge_rows {by, scope, agg: {列: sum | formula}, join}`；含取整的公式列不写 agg 回 BAD_INPUT；带式的列只能 sum；键按 NFKC 去首尾空白后逐字比，写法相近（大小写、x/X/*/＊ 与 ×）的不合并、告警 `merge_key_near`；各行不同又没写口径的列留空、告警 `merge_blank`。明细保留，视图与 Excel 默认折叠在合并行上方；CSV 只写看得见的行；口径逐列写进说明。
> - **G10 跨表**：`sumif(表id.条件列, 本行的列, 表id.求和列)`、`countif`、`total(表id.列)`，按依赖次序算、成环报错，对不上告警 `ref_no_match`；Excel 写等值匹配的 SUMPRODUCT（不用 SUMIF）。派生表 `derive {from, where, by, agg: sum}`，每格是引用来源格的求和公式。`sheet_order` 定表序。
> - **G11 核对**：unique 报出每组重复的每一行；有整行为空的行时内置提示（pass）；`sheet=*`；跨表 `match`、`sum_equal`；`optional 列…` 标明按规定可以整列为空的列；每条问题带 表、行、格、现值、应值（`problems`），回执加一句 `summary`（“全部通过”或几条不通过）。不在 build 里生成问题表。
> - **§二 补（立法者 11-12，17 TL-30 v0.2.99、TL-30b）**：公式与着色规则里的数不标出处；“if 的两支不收数字常数”定为长期规则；公式的结果不依赖任何一列时告警 `formula_no_column`；列显式写 text 而值都是数时告警 `numeric_as_text`（编号列、`identifier: true`、像标识符的值、标题像编号的列不告警）；编号是标识符，存文字；`rows` 上与 `x-mengos-expr` 同层声明 `x-mengos-expr-params`（round、roundup、rounddown、ceiling、floor 的第 2 个参数），引擎（#734）按声明跳过。
> - 顺带修正 2.0.x 起的一处：从表模型（`.table.json`）再导出时，百分比列被再除了一次 100。
> - 不做：G6、G12–G15；G16 随局部追问。上线次序：先引擎（#719 已在 main），后包。

> 2.1.0（执行令《首发后-table包2.1.0》，立法者 11-12 批准开工；依据 mengosv2 #710 §6.2、#711、kernel-spec v0.2.98 #713）：G1–G5 与公共项。**只放宽**：只加可选字段、枚举值、函数、告警码与输出字段；不带新字段的合规输入，表模型、Markdown、CSV 与 1.0.1 逐字节相同，产出台数据只多 `totals_fn` 一个输出字段，xlsx 逐格的值不变（`tests/test_contribution.py`）。
> - **第 0 步四个条件**：C1 样式跟着行走——行里的保留键 `$style`（`"x-mengos-display": true` 声明，17 TL-30 v0.2.98），不设按行号寻址的 `cell_styles`，`row_styles` 只按行种类（2.1.0 只有 total）。C2 恒真条件格式——LibreOffice 24.2.7.2 实测：两条规则同时命中同一格时**不按属性合并**（`readings/table-2.1.0-cf/读数-LibreOffice.md`），照 #711 §2.2 第 3 条退路：叠加口径改为与 Excel 相同（规则 > 格 > 行 > 列默认），**不写恒真规则**；Excel、WPS 的读数单在同目录，交本地施工方填。C3 取整与比较的参数按 15 位有效数字归整，Excel 一侧写 `ROUND(x,14-INT(LOG10(ABS(x)+(x=0))))`；不连续的函数再用双精度算一遍，不同就告警 `excel_float`，点名到格。C4 精度口径 b：公式列照旧逐行舍入，Excel 公式外包 `ROUND(…, 位数)`，合计行的平均值等也外包同样位数的 ROUND。
> - **G1 样式层与条件规则**：样式 `{fill, color, bold, italic}`，颜色取 12 色命名色板（浅色、深色主题与 Excel 各一套色值，也认英文名）。`columns[].style` 列默认、`header_style` 表头、`row_styles [{kind: total}]` 合计行、行里 `$style {row, cells}`。`rules` 有序、先命中先得、逐属性，条件直接写条件式（与公式同一种写法），`apply_to` 缺省给条件里的列、`"row"` 整行或列名数组；色阶 `{scale: {column, from, to}}`。规则只管数据行；不标 by-id，给了就整组替换；每张表最多 50 条。Excel 里写成公式型条件格式（带 COUNT/LEN 防空格当 0）与 2_color_scale，说明表列出规则次序。
> - **G2 函数**：roundup、rounddown、ceiling、floor（照 Excel），比较 `> >= < <= = <>`，and、or、not、if（两支暂不收数字常数；结果是文字时 type 写 text），total(列)、cumsum(列)；数后可带 %，日期写 `"YYYY-MM-DD"`。
> - **G3 合计口径**：fn 加 `formula`（合计行按本列公式重算，Excel 写合计行版本的公式）与 `none`；产出台数据带 `totals_fn`，悬停显示每格的算法；告警 `ratio_total`（比率列配了 sum、avg）与 `rounded_sum`（逐行舍入后相加与先加后舍入不同，T3-09）。
> - **G4**：同 C3、C4；公式引用的格有空时 Excel 写 `IF(COUNT(…)=n, 原式, "")`，与产出台“有空就空”一致。登记与说明照实写“产出台与 Excel 重算一致；个别边界值不一致时会告警”。
> - **G5 显示格式**：日期列 `date_format`（五种），数值列 `thousands`；CSV 仍写 ISO 日期与原值。
> - **公共**：三件工具的描述与 constraints 随改，non_goals 去掉“不做条件格式”；选择金样加 3 条；金样 40 → 76 例（测试集 24 条各一例另加边界与报错）；Excel 往返 `tools/lo_roundtrip.py`（LibreOffice 无头重算读回逐格比，45 例 0 处不一致）。渲染器按视图画样式（浅色、深色两套），说明区列出规则。
> - **补（立法者 11-12：表格数字默认就是数字）**：登记描述加一句“表格里能读成数的值一律存为数字，可以计算；不提供把数字列改成文本。用户要文本，如实说明：下载后在 Excel 里改。”包的行为不改（类型推断本来数字优先，xlsx 照旧写数字型，G5 不加“以文本存数字”的格式）。告警 numeric_as_text 等编号一类标识符的口径确认后再做，2.1.0 不做；编号照旧存文字。
> - 不做：G6；G8 的 seq 随 2.2.0。

> 2.0.1（立法者验收页面稿 表格说明区去重-2026-11-10；只改渲染器，认证继承 TL-25）：上方压成一行（副标题·日期＋搜索＋“N 行 × M 列”，行列数只出现一次；单表只显示副标题一句，没有才用表说明）；表格区撑满剩余高度，行少补空行到底，表头与合计固定；公式·来源·假设收成紧贴合计行的一行、点开在表格区内向上推，条目带 data-kind/data-key 钩子。工具代码、registration.json、schema、金样、导出均未改，lock 不变，只有 content_hash 变。

> 2.0.0（承执行令-2026-11-05-table包2.0.0 K 支；17 TL-30a）：table.build 接入贡献型声明，大表可以分多次写、由引擎累积，不再要求模型一次输出整张表。**输入契约收紧，所以升大版本。**
> - **破坏性变更①：table.build 里 sheets 的每张表 id 必填**（原为可选）。`required:["id"]` 写在 if/then/else 之外，整体写法与增量都生效。不带 id 的表没法被后续增量定位。table.check、table.export 的入参照 1.0.1，id 仍可选，照旧接受 1.x 的表对象。
> - **破坏性变更②：被公式或合计引用的列必须显式写 type**（只做 count 的列也要写，text 即可），缺了回 BAD_INPUT，报错点名是哪一列、被哪个公式或合计引用。不写 type 的列按行内容推断，零行或分批追加时推断结果会随行数变，被引用列于是时而能算、时而报错。不被引用的列仍按内容推断。只对 table.build 生效。
> - 数组行照旧严格：格数等于列数，或（有公式列时）等于非公式列数，其余拒收，不补 null。格数不符时报错带行号、期望与实际格数。分批追加行请用对象行（按列的 key 或标题对上）；改了列要把已有的数组行按新列重写。
> - 没有行的表（零行、rows 缺席）table.build 照常交付表头，另给 `no_rows` 警告。
> - table.build 顶层加 base 槽（`x-mengos-base`）；`table.sheets` 标 `x-mengos-merge {mode: by-id, id: id, label: name}`（不设 fill，与 document 的 `doc.tables` 同形：骨架里每张表是 `{id, label, rows: {$count: n}}`，rows 缺席的表不出 rows 键），`table.sheets[].rows` 与单表写法的 `table.rows` 标 `{mode: append}`；`columns` 不标（新值整体覆盖：行依赖列的顺序，且列的字符串简写没有 id）。必填放宽为 `if {required:[base]} then {required:[base]} else {required:[table]，table.title、sheets[].columns 必填}`。
> - 不带 base 的合规输入，产出与 1.0.1 逐字节相同（`tests/test_contribution.py`，金样在 1.0.1 代码上录，见 `tests/fixtures/whole-mode-1.0.1.json`）。
> - 包内预检三项：标注合法、base 槽唯一、引擎合并金样（`tests/fixtures/contribution/`，引擎夹具逐字节拷贝，来源与 sha256 见 `SOURCE.json`）；另有表专属合并金样 `tests/fixtures/table-merge-cases.json`，每例合并后再走一遍 build。合并代数的 Python 参照实现 `tests/contribution_ref.py` 与 document 包同一份。
> - 清单加别名：`title`「表格」，`tool_titles` 各件「生成表格」「核对表格」「导出表格」（只供显示，不在 lock 内）。

码本形态 `data_table` 的实现：把模型给出的表格计划（列、行、公式列、合计）变成可交付的表格，带 Excel / CSV / Markdown 三种文件与网页渲染器。

## 工具

| 工具 | 做什么 | 入 → 出 |
|---|---|---|
| `table.build` | 规范化表格计划，算公式列与合计，写出 `.table.json`、`.view.json`、`.md`，另按需 `xlsx`（默认）/`csv` | `table_plan` → `table` |
| `table.check` | 按 `expect` 逐行核对（列、行数、唯一、非空、范围、合计、排序），另有内置检查（空列、占位词、除零） | `table` → `verdict` |
| `table.export` | 从表格对象导出 `xlsx` / `csv` / `md` / `json` | `table` → `table_file` |

三件都是 T1、无副作用、无网络，进程执行器（`table_tool.py`，同步）。

## 表格计划写法（摘要）

```json
{"title": "钢材参数", "columns": ["牌号", {"title": "密度", "type": "number", "unit": "g/cm³"},
  {"title": "单价", "type": "money"}, {"title": "数量", "type": "integer"},
  {"title": "金额", "type": "money", "formula": "单价*数量"}],
 "rows": [["Q235", 7.85, 4.2, 100]], "totals": ["金额"]}
```

- 列类型：text / integer / number / money / percent（写百分点：12.5 即 12.5%）/ date / bool；不写就推断。被公式或合计引用的列必须写 type（2.0.0）。
- 公式列只能引用输入列和它左边的公式列；支持 + - * / 括号、round/abs/min/max，2.1.0 起另有 roundup/rounddown/ceiling/floor、比较与 and/or/not/if、total/cumsum；除零留空并给警告。
- 样式与条件规则（2.1.0）：见上方 2.1.0 说明与登记里的描述。
- 多张表用 `{"sheets": [{"id": "s1", …}, …]}`，table.build 里每张表的 id 必填（2.0.0）；`freeze_cols` 冻结左侧列。
- 上限：20 张表、200 列、10 万行、100 万格。
- 1.0.1 起，`table.build` 的 `rows`（单表与各 sheet）声明为数据字段（`"x-mengos-data": true`，17 TL-30）：引擎派单前核对行里每个数的证件（原文数、`{"$calc": 算式}` 或 `{"$ref": 计算器回执}`，08 PD-1e），算式由平台计算器求值后再交给本工具。工具本身行为不变。

## 自检

```
uv sync --frozen
.venv/bin/python -m pytest -q          # 单测
.venv/bin/python tools/run_golden.py   # 金样 112 例
.venv/bin/python tools/lo_roundtrip.py # Excel 往返：LibreOffice 无头重算读回逐格比（要 soffice 与系统 Python 的 uno）
```

改动源码后依次运行 `python tools/make_registration.py`、`python lock.py`、`python tools/make_package.py`。

## 文件

- `mengos-package.json` 清单；`registration.json` 工具登记（TL-6）
- `renderer/index.html` 渲染器（契约 v0.1，full + embed，无网络）
- `golden_cases.json`、`selection_cases.json`、`tools/run_golden.py` 认证材料
- `samples/` 四张样例表
- `readings/table-2.1.0-cf/` C2 恒真条件格式实测：样例工作簿、LibreOffice 读回、Excel 与 WPS 读数单
