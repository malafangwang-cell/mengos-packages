# mathdisc 1.3.0 · 数学核对与发现工具包

> 1.3.0（工具契约 v3：回执来源声明与担保范围；04-v3工具设计方案 4.2，17 TL-30h；设计线 2026-12-17 13:05“mathdisc 按自标等级”）：七件工具的 output_schema 写 `x-mengos-provenance`、`x-mengos-provenance-by`、`x-mengos-warrants`，证据门按声明判，不再走 receipt-map 的旧兜底（`mathLevel`）。执行体、给模型看的说明一字未改。
> - identity：根上 `x-mengos-provenance-by {"field": "/evidence/grade", "map": {"proven_symbolic": "measured"}}`（行内 JSON 指针，引擎正在加支持），其余等级落到根上的 `inferred`。
> - reach、recurrence：根上按 `/evidence/grade` 分流，`exact` ⟹ 量出；其余推断。
> - counterexample：根上按 `verdict` 分流，`refuted` ⟹ 量出；`rejected`、`undetermined` 推断。
> - formula、solve_closed、discover：整件推断。
> - 四件分流的工具在 `evidence` 节点上再写一次同一条件的分流（`grade` 字段；counterexample 用 `verified_on_data`，与 refuted 同一条件），并显式写担保 `["value"]`。
> - 诊断记回显：`evidence.reason`、`validity.outside`、`validity.note`、solve_closed 的 `proof`；运行库版本 `versions`、discover 的 `cost` 记回显；`assumptions` 推断，显式担保空。
> - 担保范围：量出处担保 value。verdict（恒等成立或不成立、递推逐项复现、算式等于目标、见证处不是素数）判断应担保 `["compare", "value"]`，不担保 `derive`——这些结论是程序把两边算出来比过的（两式之差化简为零、精确值与目标相等、逐项相等、素性判定为假且给出因子），属“比较”；而 07 JD-35 (5) 规定推出类的结论没有证据担保、一律记推断，写 derive 不起作用。但现引擎在声明所在节点上读担保范围，而 verdict 的来源来自根上的分流，根上又不许写担保范围（TL-30h、warrants-decl.ts），所以 verdict、method_complete 这一版只能走缺省（量出 ⟹ value，推断 ⟹ 不担保），compare 写不上去，送签（要引擎允许分流节点的担保写在根上，或允许叶子上的分流按根取字段）。
> - 与现兜底的差别（逐处列在 `tests/test_130_provenance.py` 的 CHANGED）：reach、recurrence 的 exact 一路由推断抬到有证；counterexample 的 refuted 一路由推断抬到有证（现兜底“refuted 带见证给有证”那一支在 grade 是串时走不到，counterex.py 总写 grade，所以现在实际是推断）；identity proven_symbolic 一路里 `evidence.reason`、`versions`、`assumptions`（这一路为空）由有证降到推断。引擎认行内指针之前，identity、reach、recurrence 根上的分流取不到，verdict 等落到推断（evidence 子树按自己的 grade 照样量出）。
> - **修订**（设计线 2026-12-17 13:48 裁定，未发版，仍为 1.3.0；上文“compare 写不上去、送签”一条作废）：mengosv2 引擎 provenance v1.7.0 起分流字段以 `#/` 开头的从回执根取值，于是 verdict、method_complete 叶子上各写一条分流，map 同根上的——identity `{"field": "#/evidence/grade", "map": {"proven_symbolic": "measured"}}`，reach、recurrence `{"field": "#/evidence/grade", "map": {"exact": "measured"}}`，counterexample `{"field": "#/verdict", "map": {"refuted": "measured"}}`；叶子上显式写担保：verdict `["compare", "value"]`，method_complete `["value"]`。根上原有的分流保留（split、validity 等其余字段靠它；删了这些字段判级要变）。修订前后每个位置的来源与级别逐处相同，变的只有量出时 verdict 的担保（缺省 value → compare、value）；与现兜底的差别名单不变。登记里 verdict 节点上的新关键字已过 mengosv2 认证程序（certify 已登记这些键名）。
> registration 改了（`family_version` 1.3.0），lock 变（4359c2cacde1cb10 → 4e724aeb516bc9c1；修订前为 f8e6e8cd088de253），须重新认证与人签。验收在 `tests/test_130_provenance.py`。

> 1.2.1（执行令 2026-11-10 §四 P1/P2）：`mathdisc.discover` 的输入类型改为“或”：`in_types: []`、`in_any: [math_table, math_sequence]`——它收一张数据表或一串数列，有一样即可（与 calc.algebra、cad.export 同一写法）。按旧形状两个类型会被读成“都要”。`mathdisc.formula`（`[math_relation, math_table]`）与 `mathdisc.recurrence`（`[math_relation, math_sequence]`）两样都要，不变。discover 的 `non_goals` 加一句“不做求和、平均这类已知算法的计算，那是 calc 的事”（只在登记资产里，不渲染给模型）。工具代码未改；registration 改了，lock 变（d47f318d18c30c2d → 4359c2cacde1cb10；本包七件共用一个 lock，七件 version 同变），须重新认证。包内测试与金样全过。

> 1.2.0：解释器要求收到 Python ≥3.12（与 cad、document 一致），`uv.lock` 只留 3.12 及以上的一支，四库版本即 `mathdisc.lock` 所写。新增第七件工具 `mathdisc.discover`（发现循环，从数据里找规律）。形态：`executor.kind = process`、`mode = async`、`trust_claim = T3`、`effect = none`；出网只有 `dashscope.aliyuncs.com`（`runtime.process.network`），凭据名 `DASHSCOPE_API_KEY` 经 `executor.credential_ref` 由平台注入，包内不存任何密钥。回执是 `{stop_reason, relations, assumptions, cost, relation_receipts}`：前四项是原投影（`ta_projection.json` 逐条把证据等级映射成假设，丢一条即违例），`relation_receipts[]` 只增不删，每条关系一项 `{expr, verdict, evidence, validity?, assumptions}`，`evidence` 取自检查门回执原样；`validity` 由 `md_tool.py` 按检查门实际用的拆分与同步判定工具同一口径算出（formula 为 `data_range`，recurrence 为 `index_range`），门回执本身不带就不带。入参不含 `mock`（`additionalProperties: false`）；空 ρ 只由环境变量 `MATHDISC_RHO_MOCK=1` 打开，供管道自检，发布档由平台拒启。ρ 模型锁在 `mathdisc.lock`（`qwen3.8-max-0902`，思考模式关）。随包公开的是 mathdisc 自带的提示词 `mathdisc/prompts/find_relations_v3.txt` 与 `mathdisc/llm/`。到点未跑完回 `stop_reason = undetermined`，不报错。离线回放金样见 `tests/test_discover.py`（阳性、阴性对照、v1 事故、超时），不调模型；真模型读数在部署后另跑。

> 1.1.1：包清单加显示名 `title`「数学猜想核验」与 `tool_titles`（`mathdisc.identity`「核验两式恒等」、`mathdisc.formula`「拟合并盲测数据公式」、`mathdisc.recurrence`「核验数列递推式」、`mathdisc.reach`「核验算式等于目标值」、`mathdisc.counterexample`「核验素数猜想反例」、`mathdisc.solve_closed`「穷举凑出目标整数」）。两字段只供界面显示（声明书、商店），不进工具选择，也不进给模型看的任何文字；不在 `tools_lock.covers` 内，lock 不变（工具版本与认证继承），只有 content_hash 变。工具代码与 registration.json 未改（其中 `family_version` 仍写 1.1.0）。

> 1.1.0：六件工具给模型看的说明按“这件工具是做什么的”重写，并逐件对照工具代码核准。mathdisc 是数学结论的裁判：结论由调用方提出，工具不经模型判定，回执是这条结论的证据。改正了与代码不符之处：恒等式的数值路只在一处取值比对（原写“多处”）；递推只收整数与 + − × ÷；凑数核对只收整数，可用 factorial 与完全平方数的 sqrt；反例只认“总是素数”一种猜想；恒等式第三条场景例的证据等级。工具代码未改；registration 改了，lock 变，须重新认证。

mathdisc 的七件工具，按工具包通用安装通道（17 TL-25、WP-W6 §2）安装。前六件确定性、零模型调用，T1；第七件 `mathdisc.discover` 见下。

| tool_id | 做什么 | 产出 |
|---|---|---|
| `mathdisc.identity` | 两个表达式是否恒等：两式之差化简为零或是多项式、有理式时符号判定，否则在一处固定取值上高精度比对并在加倍精度上复检 | 三值回执 |
| `mathdisc.formula` | 含参数的公式能否解释一张数据表：拟合 + 训练残差、参数上限、奇点扫描、留出残差四查 | 三值回执 |
| `mathdisc.recurrence` | 递推式能否精确复现已知项并盲测保留项（分数全程精确） | 三值回执 |
| `mathdisc.reach` | 只含数字的算式是否恰好等于目标值（分数精确） | 三值回执 |
| `mathdisc.counterexample` | 一个取值是不是 `isprime(...)` 型全称猜想的反例，给出质因数 | 三值回执 |
| `mathdisc.solve_closed` | 给定整数与四则运算，穷举找出等于目标的算式；穷举无解即证明 | math_solution |
| `mathdisc.discover` | 从数据里找规律：模型多轮提候选，每条过上面的检查门才交出（T3，异步，出网） | 候选关系 + 逐条回执 |

三值回执：`{verdict, method_complete, evidence, versions, assumptions}`，verdict ∈ established / refuted / undetermined / rejected。
- 证据等级不是证明级（`verified@N`、`verified_on_data`、递推的序列级）时，`assumptions` 逐条写明（17 TL-22a）。
- refuted 以精度自证为前提（D-2：√2²=2 永不 refuted，金样 `id-sqrt2-never-refuted`、`id-sqrt2-2000`）。
- 只在有限范围内核验过的成立结论带适用范围 `validity`（产出台规范 §3）：formula 给拟合与保留行的逐变量取值范围和误差（范围外是外推，离开越远越不可信）；identity 走数值路时给采样点；recurrence 给核验到第几项。假设句把范围写进去。
- 判定类工具到预算八成未判完，回 `undetermined`，不报错。

## 与源码库的关系

- 执行体源码来自 mathdisc/v0.1.0，只取 T1 需要的模块：`expr/`、`check/`、`forensics/`、`loop/solve_closed.py`。
- 新入口 `md_tool.py`：process 信封（与 probe、cad、calc、document 相同），入参校验、错误码、假设与适用范围投影都在这里。源码只改一处：`check/identity.py` 数值路把采样点记进证据。
- 1.2.0 起发现循环并入本包：`loop/solve.py`、`loop/rho.py`、`llm/`、`prompts/`、`forensics/`、`adapter_projection.py`、`ta_projection.json`，以及自 cli 的 run-solve 路径摘出的 `discover.py`（同步单元 `check.*`、`eval`、`validate`、`service/` 不随入）。本包出网只有 `llm/client.py` 一个出口，测试 `test_network_path_only_in_llm_client` 白盒核对。

## 替换（TL-24）

| 旧（引擎适配器 mathdisc-spawn） | 新 |
|---|---|
| check.identity / check.formula / check.recurrence / check.reach / check.counterexample / solve_closed | mathdisc.identity / .formula / .recurrence / .reach / .counterexample / .solve_closed |
| eval.evaluate | **calc.evaluate**（能力相同：符号代入、精确分数；不在本包重复登记，免得选型时两件撞车） |
| validate.grammar | 不进工具册：它是发布门内部用的文法检查，由施工方在引擎侧处理 |
| discover | mathdisc.discover（1.2.0 并入） |

## 认证材料

- `golden_cases.json`：42 条（含 discover 的 5 条输入校验用例），每件工具都有成立、反驳与 BAD_INPUT 用例；含 v1 事故转来的永久金样（√2²=2、`x+x` 冒充开普勒、阶乘 `n` 分词、费马数 F5）。
- `selection_cases.json`：每件 3 正 3–4 负；语义负例标 `stage: model`。
- `tools/run_golden.py`：按与引擎相同的进程信封调用；断言写成 `{path, eq|ne|in|contains|approx(+tol)|nonempty}`。

本地读数（`uv sync --frozen` 装出的环境，需要 lock 里的四库，不调模型）：
`pytest tests` 44 过；`python tools/run_golden.py` 42/42；`mathdisc.lock.verify_lock()` 通过。
discover 的金样只含输入校验用例（不调模型）；循环的回放金样（阳性、阴性对照、超时、v1 事故）在 `tests/test_discover.py`。

## 版本

改源码后依次：`python tools/make_registration.py` → `python lock.py` → `python tools/make_package.py` → `python tools/make_archive.py <输出目录>`（确定性归档，文件名为其 sha256）。
