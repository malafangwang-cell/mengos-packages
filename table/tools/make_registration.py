"""生成 registration.json（TL-6 登记资产）。说明文字站在调用方的观察点写（TL-16b、TL-19）。

2.0.0：table.build 接入贡献型声明（17 TL-30a），入参与核对、导出分成两份定义：
  · table.build：顶层 base 槽（x-mengos-base）；sheets 标 by-id（id 必填、label=name，不设 fill，与 document 的 doc.tables 同形），各处 rows 标 append；
    必填改为 if {required:[base]} then {required:[base]} else {原必填}，只有 sheet 的 id 必填写在分支之外；
  · table.check、table.export：表的定义照 1.0.1（sheet id 可选），不带贡献词汇——它们收的是表对象，不参与合并。

顺序：改本文件 → python tools/make_registration.py → python lock.py → python tools/make_package.py。
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from model import COLOR_NAMES, COUNT_KEY, DATE_FORMATS, DISPLAY_KEY, EXPR_KEY, ID_KEY, MAX_LEVEL, MAX_RULES, NUMBERINGS, ROW_KINDS  # noqa: E402  闭集与代码同一处定义
ID = {"type": "string", "pattern": "^[A-Za-z_][A-Za-z0-9_]{0,31}$"}
# 2.7.7（工-13 引-15）：表的 id（sheets[].id、sheet_order、derive.from）中文也收；与 model.SHEET_ID_RE 同一规则
# 卡上的说法（给模型看，待架构组审、负责人逐字签）；2.7.6 原句 SHEET_ID_DESC_276
SHEET_ID_DESC_276 = "id 必填（字母、数字、下划线，供后续修改时定位这张表）。"
SHEET_ID_DESC = "id 必填（可以用中文，照表名写也行；不能有空格和 / . , * = 引号；供后续修改时定位这张表）。"
SHEET_ID = {"type": "string", "pattern": "^[^\\s/.,*=\"“”]{1,64}$"}
CELL_PLAIN = {"type": ["string", "number", "boolean", "null"]}
# 2.2.0 G17：输入列的格可以是保留的式 {"$expr": 式}（08 PD-1e v0.2.98、17 TL-30b；在 rows 这一层写 "x-mengos-expr": true）
EXPR = {"type": "object", "required": [EXPR_KEY], "additionalProperties": False,
        "properties": {EXPR_KEY: {"type": "string", "minLength": 1, "maxLength": 500}}}
CELL = {"anyOf": [CELL_PLAIN, EXPR]}
NAME = {"type": "string", "pattern": "^[^/\\\\.:*?\"<>|\\s]{1,64}$", "description": "交付文件的名字（不含扩展名）；缺省取标题。"}

# 2.1.0 G1：样式值（四种属性，颜色取命名色板）；都不是数据字段（17 TL-30），不标 x-mengos-data
STYLE = {"type": "object", "additionalProperties": False, "properties": {
    "fill": {"enum": list(COLOR_NAMES)}, "color": {"enum": list(COLOR_NAMES)},
    "bold": {"type": "boolean"}, "italic": {"type": "boolean"}}}
# 2.7.2 TB-4（负责人 2026-12-03 22:59“不可更改只是一个样式气质”，23:04 要正向属性）：样式加 editable（布尔，不写即可以改），只在静态三层——列的默认样式、行与格的 $style——收；
#   表头、合计行、条件规则的样式不收（用 STYLE）。
STYLE_STATIC = {**STYLE, "properties": {**STYLE["properties"], "editable": {"type": "boolean"}}}
# 行里的保留键：本行、本格的显示设置，跟着这一行走（17 TL-30 v0.2.98，"x-mengos-display": true 声明它不是数据字段）
DISPLAY = {"type": "object", "x-mengos-display": True, "additionalProperties": False,
           "description": "这一行的显示设置：row 整行的样式，cells {列名: 这一格的样式}；排序、插行、删行以后仍属这一行",
           "properties": {"row": STYLE_STATIC, "cells": {"type": "object", "maxProperties": 200, "additionalProperties": STYLE_STATIC}}}
RULE = {"oneOf": [
    {"type": "object", "required": ["when", "style"], "additionalProperties": False, "properties": {
        "when": {"type": "string", "minLength": 1, "maxLength": 500},
        "apply_to": {"oneOf": [{"const": "row"}, {"type": "array", "minItems": 1, "maxItems": 200, "items": {"type": "string", "minLength": 1}}]},
        "style": STYLE, "label": {"type": "string", "maxLength": 200}}},
    {"type": "object", "required": ["scale"], "additionalProperties": False, "properties": {
        "scale": {"type": "object", "required": ["column"], "additionalProperties": False, "properties": {
            "column": {"type": "string", "minLength": 1}, "from": {"enum": list(COLOR_NAMES)}, "to": {"enum": list(COLOR_NAMES)}}},
        "label": {"type": "string", "maxLength": 200}}},
]}
COLREF = {"type": "string", "minLength": 1, "maxLength": 200}
COLREFS = {"type": "array", "minItems": 1, "maxItems": 20, "items": COLREF}
CARD_HEADS = "by 写 \"heads\" 时用：从哪几行起分段，每段上方写一句话。由引擎照填表回执放上，不用写"      # 2.11.9
STRUCT_PROPS = {     # 2.2.0 G7–G9：都是设计参数，不是数据字段（17 TL-30），不标 x-mengos-data
    "outline_from": {"type": "object", "required": ["column", "levels"], "additionalProperties": False, "properties": {
        "column": COLREF,
        "levels": {"type": "object", "minProperties": 1, "maxProperties": 50,
                   "additionalProperties": {"type": "integer", "minimum": 1, "maximum": MAX_LEVEL}}}},
    "group": {"type": "object", "required": ["by"], "additionalProperties": False, "properties": {
        "by": COLREF, "rest_label": {"type": "string", "minLength": 1, "maxLength": 100}, "label_column": COLREF,
        "heads": {"type": "array", "minItems": 1, "maxItems": 50, "description": CARD_HEADS, "items": {"type": "object", "required": ["row", "label"], "additionalProperties": False, "properties": {
            "row": {"type": "string", "minLength": 1}, "label": {"type": "string", "minLength": 1, "maxLength": 500}}}}}},      # 2.11.9
    "subtotals": {"type": "array", "maxItems": 200, "items": {"oneOf": [
        {"type": "string", "minLength": 1},
        {"type": "object", "required": ["column"], "additionalProperties": False, "properties": {
            "column": COLREF, "fn": {"enum": ["sum", "avg", "min", "max", "count", "formula"]}}}]}},
    "merge_rows": {"type": "object", "required": ["by"], "additionalProperties": False, "properties": {
        "by": COLREFS, "scope": {"enum": ["sheet", "group"]},
        "agg": {"type": "object", "maxProperties": 200, "additionalProperties": {"enum": ["sum", "formula"]}},
        "join": {"type": "array", "maxItems": 50, "items": COLREF}}},
}
DERIVE = {"type": "object", "required": ["from", "by"], "additionalProperties": False, "properties": {
    "from": {"type": "array", "minItems": 1, "maxItems": 20, "items": SHEET_ID}, "where": {"type": "string", "minLength": 1, "maxLength": 500},
    "by": COLREFS, "agg": {"type": "object", "maxProperties": 200, "additionalProperties": {"const": "sum"}}}}
ROW_STYLES = {"type": "array", "maxItems": len(ROW_KINDS), "items": {
    "type": "object", "required": ["kind"], "additionalProperties": False,
    "properties": {"kind": {"enum": list(ROW_KINDS)}, "style": STYLE}}}

# 2.6.1（mengosv2 读图器 2.0 第 2 轮 T6）：列的 key 在签名里只要求是字符串——写了不合规的字符（如中文）时不再整张表被引擎拒收，
#   由执行体丢掉这个 key、按标题引用、回执 warnings 记一条（model._drop_bad_key）。说明文字不改（仍写“字母、数字、下划线”）
COL_KEY = {"type": "string", "minLength": 1, "maxLength": 200}
COLUMN = {
    "oneOf": [
        {"type": "string", "minLength": 1, "maxLength": 200},
        {"type": "object", "required": ["title"], "additionalProperties": False, "properties": {
            "key": COL_KEY,
            "title": {"type": "string", "minLength": 1, "maxLength": 200},
            "type": {"enum": ["text", "integer", "number", "money", "percent", "date", "bool", "picture"]},
            "unit": {"type": "string", "maxLength": 40},
            "decimals": {"type": "integer", "minimum": 0, "maximum": 10},
            "formula": {"type": "string", "minLength": 1, "maxLength": 500},
            "width": {"type": "integer", "minimum": 4, "maximum": 100},
            "align": {"enum": ["left", "center", "right"]},
            "style": STYLE_STATIC,
            "date_format": {"enum": list(DATE_FORMATS)},
            "thousands": {"type": "boolean"},
            "numbering": {"enum": list(NUMBERINGS)},
            "identifier": {"type": "boolean"},
            "required": {"type": "boolean"},
            "count": {"type": "boolean"},   # 2.5.1：只认经 $count 写入的格
        }},
    ]
}
ROW_ID = {"type": "string", "pattern": "^[A-Za-z_][A-Za-z0-9_]{0,31}$", "description": "稳定的行 id：带 base 改这一行时用它指明是哪一行"}   # r19：原“格公式用 @行id.列 引用这一行”
# 17 TL-30b v0.2.99：取整函数的位数、步长参数不是数据，声明在 x-mengos-expr 同一层，引擎按声明跳过（只跳过“恰是一个数”的参数）
EXPR_PARAMS = {"round": [2], "roundup": [2], "rounddown": [2], "ceiling": [2], "floor": [2]}
# 2.5.0：数量容器 $count（17 TL-30c）——对象行里取自回执的格；值由引擎核证件、换成数后交工具。逐字写法为草稿（交调度，以实验定）
# r21（立法者 2026-11-24 批，逐字；各处同一句）：原“这一行里取自回执的格：{列名: 回执引用，或量全由引用给出的算式}。”
COUNT_DESC = "这一行的数量格：{列名: 值}。值写格公式 {\"$expr\": \"表名/行名/列名 的算式\"}、回执引用 {\"$ref\": \"<回执id>#<指针>\"}，或图上照写的数。"
# 2.5.2：$count 里的格另可写 {"$blank": 条文号}（count 列按规范留空）；条文号以字母开头，不是数，证件账不审它
BLANK = {"type": "object", "required": ["$blank"], "additionalProperties": False,
         "properties": {"$blank": {"type": "string", "pattern": "^[A-Za-z][A-Za-z0-9]{0,7}(\\.[0-9]{1,4}){0,3}$"}}}
COUNT = {"type": "object", "x-mengos-count": True, "maxProperties": 200, "description": COUNT_DESC,
         "additionalProperties": {"anyOf": [{"type": ["number", "string", "null"]}, BLANK]}}
# 2.5.0：行的 schema 由 oneOf 改成一个合并的 schema——数组行用 items、对象行用 properties/additionalProperties（JSON Schema 各管各的形态）。
#   引擎的证件账与可达性只沿 properties/items 走、不进 oneOf（mengosv2 engine/projection/credentials.ts），合并后 $count 的
#   x-mengos-count 与 $style 的 x-mengos-display 才可达；普通格仍落在未声明的键上，审法不变
ROWS = {"type": "array", "maxItems": 100000, "x-mengos-data": True, "x-mengos-expr": True, "x-mengos-expr-params": EXPR_PARAMS,
        "items": {"type": ["array", "object"], "maxItems": 200, "items": CELL,
                  "properties": {DISPLAY_KEY: DISPLAY, ID_KEY: ROW_ID, COUNT_KEY: COUNT}, "additionalProperties": CELL}}
ROWS_BUILD = {**ROWS, "x-mengos-merge": {"mode": "by-id", "id": ID_KEY}}   # 2.4.0：按行 $id 并入（原 append：带 base 的“填格”会变成追加重复行）
TOTALS = {"type": "array", "maxItems": 200, "items": {"oneOf": [
    {"type": "string", "minLength": 1},
    {"type": "object", "required": ["column"], "additionalProperties": False, "properties": {
        "column": {"type": "string", "minLength": 1},
        "fn": {"enum": ["sum", "avg", "min", "max", "count", "formula", "none"]},
        "value": {}}},
]}}
CARD_BANNER = "写在这张表上方的字，Excel 里在列名上面一行。由引擎照填表回执放上，不用写"      # 2.11.9
CARD_OPEN = "打开时先停在这一张表，最多一张写 true。由引擎照填表回执放上，不用写"      # 2.11.11
SHEET_PROPS = {
    "columns": {"type": "array", "minItems": 1, "maxItems": 200, "items": COLUMN},
    "rows": ROWS,
    "totals": TOTALS,
    "caption": {"type": "string", "maxLength": 500},
    "banner": {"type": "string", "maxLength": 500, "description": CARD_BANNER},      # 2.11.9
    "note": {"type": "string", "maxLength": 2000},
    "freeze_cols": {"type": "integer", "minimum": 0, "maximum": 10},
    "header_style": STYLE,
    "rules": {"type": "array", "maxItems": MAX_RULES, "items": RULE},
    "row_styles": ROW_STYLES,
    **STRUCT_PROPS,
}
TABLE_DESC = (
        "table：一张或几张数据表。title 标题（必填）。单张表直接写 columns 与 rows；几张表写 sheets，"
        "每张 {name 表名（最多 31 个字符）, columns, rows, totals, caption, note}。"
        "columns 按顺序列出各列：title 列标题（必填，只写名称，单位写进 unit）、key（可选，字母、数字、下划线，公式里用它引用这一列）、"
        "type（text 文字 / integer 整数 / number 数 / money 金额 / percent 百分比 / date 日期 / bool 是否；不写时按内容推断）、"
        "unit 单位（如 MPa、元/吨）、decimals 显示几位小数、formula 公式（同一行里数值列的 + - * / 与括号，可用 round、abs、min、max，"
        "用列的 key 或标题引用，例如 \"单价 * 数量\"；公式列的值由工具算）。列也可以只写标题字符串。"
        "公式还可用 roundup、rounddown（向上、向下取整，例如 roundup(总数量 * (1 + 损耗率))）、ceiling(x, 倍数)、floor(x, 倍数)，"
        "比较 > >= < <= = <> 与 and、or、not、if(条件, 甲, 乙)（状态这类文字列写 if，type 写 text，两支写双引号里的文字，不写数字常数），"
        "total(列) 取本列合计、cumsum(列) 从首行累加到本行。百分比列在公式里是小数：12.5% 是 0.125，100% 可直接写成 100%；"
        "百分比公式列算出来的也是小数（实际 / 预算）。"
        "rows 每行一个数组，按 columns 的顺序每列一格，格数等于列数；每格是字符串、数字、true/false 或 null（空格子）；公式列、编号列的值由工具生成，这两列的格写 null。行也可以写成对象（列的 key 或标题 → 值），缺的格子为空。"   # 2.3.5：F2-1 定稿原文（立法者 2026-11-22 认可）
        "格里的值取自某张回执时，写 {\"$ref\": \"回执id#路径\"} 代替它：回执id 照输入材料里那张回执的 id 原样写；路径从回执顶层起照键名逐层写，每层前面写一个 /，所以路径以 / 开头；数组写序号（从 0 起）。"   # 2.3.3：P5 B1 定稿原文；check/export 接在 rows 句之后（2.3.5 随 F2-1 改落点注释）
        "数值写数字，不带单位；百分比写百分数（12.5 表示 12.5%）；日期写 YYYY-MM-DD。"
        "表格里能读成数的值一律存为数字，可以计算；不提供把数字列改成文本。用户要文本，如实说明：下载后在 Excel 里改。"
        "totals 加末行合计：[{column, fn}]，fn 为 sum / avg / min / max / count，只写列名时按 sum；"
        "fn 写 formula 时合计行按本列公式重算（比率列：实际合计 ÷ 预算合计），写 none 留空。"
        "meta：lang（zh-CN 或 en，也可直接写在 table 顶层）、author、org、date、version。sources 列数据来源，assumptions 列数据成立的前提（如价格的时点）。"
        "2.1.0 起：样式 style 写 {fill 底色, color 字色, bold, italic}，颜色取色板：红、橙、黄、绿、蓝、深蓝、灰、浅灰、白、黑、浅红、浅黄。"
        "列的默认样式写在 columns[].style；表头写 header_style；合计行写 row_styles [{kind: \"total\", style}]。"
        "某一行、某一格的样式写在那一行里：行写成对象，加保留键 \"$style\": {row: 整行样式, cells: {列名: 这一格的样式}}，例如 "
        "{\"品名\": \"投影仪\", \"单价\": 12800, \"$style\": {\"cells\": {\"单价\": {\"fill\": \"黄\"}}}}；样式跟着行走，排序、插行、删行都不用改行号。"
        "条件规则 rules 按次序写 [{when 条件, apply_to, style}]：when 与公式同一种写法，例如 \"金额 > 10000\"、\"实际 > 预算\"、\"执行率 > 100%\"，"
        "日期写在双引号里（到货日期 > 后接双引号括起的 2026-11-20）；"
        "apply_to 缺省给条件里的列着色，写 \"row\" 整行着色，或写列名数组；色阶写 {scale: {column, from, to}}。"
        "规则只管数据行；同一属性先命中的规则先得；规则压过格、行、列上的样式（与 Excel 相同）。rules 给了就整组替换：要加一条，把原有的连同新的按次序一起写出。"
        "日期列可写 date_format（YYYY-MM-DD / YYYY/MM/DD / YYYY年M月D日 / M月D日 / YYYY.MM.DD），只改显示，Excel 里仍是日期；数值列可写 thousands true/false 定千分位。"
        "2.2.0 起：只有个别格算法不同时，把这一列当输入列（不写 formula），在格里写式 {\"$expr\": \"6*28\"}；式里可用数、函数（取整的步长、位数可省，如 ceiling(x)）、"
        "本行的列，引用别的行写 @行id.列、别的表写 @表id/行id.列，被引用的行写 \"$id\"（如 \"r1\"）；式里每个数都要有出处。整列算法相同的一律用列公式。"
        "跨表汇总写 sumif(表id.条件列, 本行的列, 表id.求和列)、countif(表id.条件列, 本行的列)、total(表id.列)；sheet_order [表id…] 定表的次序。"
        "层级：outline_from {column: 一列文字, levels: {主件: 1, 焊接子件: 2}}（不收整数层级列）；序号、编号列写 numbering: outline（1、1.1…，层级为空不编）或 seq（1…n），值由工具编。"
        "分组 group {by: 列}（组头由工具生成）或 {by: \"outline\", rest_label: \"五金件\"}（层级 1 的行自己就是组头）；subtotals [{column, fn}] 每组出小计；"
        "合并 merge_rows {by: [名称, 规格], agg: {列: \"sum\" | \"formula\"}, join: [备注]}：sum 是各行相加，formula 是合并后按本列公式重算，含取整的公式列必须写明；"
        "派生表 derive {from: [表id…], where: 条件式, by: [键列], agg: {列: \"sum\"}} 由工具从各表生成行。row_styles 的 kind 另有 subtotal、group。"
        "公式与着色规则里写的数是算法的一部分，不用标出处；但公式的条件分支不直接给数字常数（要数就引用一列，或把数写在输入格里，输入格的数照常标出处）。"
        "编号、代码一类的列是标识符，不是数：编号列用 numbering，其余写 type text 并加 \"identifier\": true。"
)
TABLE_DESC_BUILD = (
    "table：一张或几张数据表。title 标题。单张表直接写 columns 与 rows；几张表写 sheets，"
    "每张 {id, name 表名（最多 31 个字符）, columns, rows, totals, caption, note}，" + SHEET_ID_DESC + ""
    "columns 按顺序列出各列：title 列标题（必填，只写名称，单位写进 unit）、key（可选，字母、数字、下划线，公式里用它引用这一列）、"
    "type（text 文字 / integer 整数 / number 数 / money 金额 / percent 百分比 / date 日期 / bool 是否；不写时按内容推断，建议都写上；"
    "被公式或合计引用的列必须写 type，只做 count 的列也要写 type（text 即可））、"
    "unit 单位（如 MPa、元/吨）、decimals 显示几位小数、formula 公式（同一行里数值列的 + - * / 与括号，可用 round、abs、min、max，"
    "用列的 key 或标题引用，例如 \"单价 * 数量\"；公式列的值由工具算）。列也可以只写标题字符串。"
    "列可写 required: true 表示必填：必填列有格没有值时照样成表，回执的 unfilled 逐格列出，这些格都填上才算完成。"   # 2.4.0：必填列，草稿
    "公式还可用 roundup、rounddown（向上、向下取整，例如 roundup(总数量 * (1 + 损耗率))）、ceiling(x, 倍数)、floor(x, 倍数)，"
    "比较 > >= < <= = <> 与 and、or、not、if(条件, 甲, 乙)（状态这类文字列写 if，type 写 text，两支写双引号里的文字，不写数字常数），"
    "total(列) 取本列合计、cumsum(列) 从首行累加到本行。百分比列在公式里是小数：12.5% 是 0.125，100% 可直接写成 100%；"
    "百分比公式列算出来的也是小数（实际 / 预算）。"
    "rows 每行一个数组，按 columns 的顺序每列一格，格数等于列数；每格是字符串、数字、true/false 或 null（空格子）；公式列、编号列的值由工具生成，这两列的格写 null。"   # 2.3.5：F2-1 定稿原文（立法者 2026-11-22 认可）
    "格里的值取自某张回执时，写 {\"$ref\": \"回执id#路径\"} 代替它：回执id 照输入材料里那张回执的 id 原样写；路径从回执顶层起照键名逐层写，每层前面写一个 /，所以路径以 / 开头；数组写序号（从 0 起）。"   # 2.3.3：P5 B1 定稿原文（立法者 2026-11-21 批；mengosv2 工单 P4），逐字
    "行也可以写成对象（列的 key 或标题 → 值），缺的格子为空；分批追加行时请用对象行，改了列要把已有的数组行按新列重写。"
    "带 base 写增量时，行写成带 $id 的对象行，例如 {\"$id\": \"r2\", \"数量\": 3}：$id 相同的并入原来那一行，只改写到的格；没有这一行就加在后面。不带 base 整表重写时仍可写数组行；以后要按行补格的行请写上 $id。"   # 2.4.0：rows 改 by-id（按 $id 并入），逐字写法为草稿，以回放读数定
    "回执的 unfilled 列出还没填的格（表 id、行 $id、列 key）和还没有数据行的表，照着补。"   # 2.4.0：回执未填项清单（17 TL-30e），草稿
    "数值写数字，不带单位；百分比写百分数（12.5 表示 12.5%）；日期写 YYYY-MM-DD。"
    "表格里能读成数的值一律存为数字，可以计算；不提供把数字列改成文本。用户要文本，如实说明：下载后在 Excel 里改。"
    "totals 加末行合计：[{column, fn}]，fn 为 sum / avg / min / max / count，只写列名时按 sum；"
    "fn 写 formula 时合计行按本列公式重算（比率列：实际合计 ÷ 预算合计），写 none 留空。"
    "meta：lang（zh-CN 或 en，也可直接写在 table 顶层）、author、org、date、version。sources 列数据来源，assumptions 列数据成立的前提（如价格的时点）。"
    "2.1.0 起：样式 style 写 {fill 底色, color 字色, bold, italic}，颜色取色板：红、橙、黄、绿、蓝、深蓝、灰、浅灰、白、黑、浅红、浅黄。"
    "列的默认样式写在 columns[].style；表头写 header_style；合计行写 row_styles [{kind: \"total\", style}]。"
    "某一行、某一格的样式写在那一行里：行写成对象，加保留键 \"$style\": {row: 整行样式, cells: {列名: 这一格的样式}}，例如 "
    "{\"品名\": \"投影仪\", \"单价\": 12800, \"$style\": {\"cells\": {\"单价\": {\"fill\": \"黄\"}}}}；样式跟着行走，排序、插行、删行都不用改行号。"
    "条件规则 rules 按次序写 [{when 条件, apply_to, style}]：when 与公式同一种写法，例如 \"金额 > 10000\"、\"实际 > 预算\"、\"执行率 > 100%\"，"
    "日期写在双引号里（到货日期 > 后接双引号括起的 2026-11-20）；"
    "apply_to 缺省给条件里的列着色，写 \"row\" 整行着色，或写列名数组；色阶写 {scale: {column, from, to}}。"
    "规则只管数据行；同一属性先命中的规则先得；规则压过格、行、列上的样式（与 Excel 相同）。rules 给了就整组替换：要加一条，把原有的连同新的按次序一起写出。"
    "日期列可写 date_format（YYYY-MM-DD / YYYY/MM/DD / YYYY年M月D日 / M月D日 / YYYY.MM.DD），只改显示，Excel 里仍是日期；数值列可写 thousands true/false 定千分位。"
    "2.2.0 起：只有个别格算法不同时，把这一列当输入列（不写 formula），在格里写式 {\"$expr\": \"6*28\"}；式里可用数、函数（取整的步长、位数可省，如 ceiling(x)）、"
    "本行的列，引用别的行写 @行id.列、别的表写 @表id/行id.列，被引用的行写 \"$id\"（如 \"r1\"）；式里每个数都要有出处。整列算法相同的一律用列公式。"
    "跨表汇总写 sumif(表id.条件列, 本行的列, 表id.求和列)、countif(表id.条件列, 本行的列)、total(表id.列)；sheet_order [表id…] 定表的次序。"
    "层级：outline_from {column: 一列文字, levels: {主件: 1, 焊接子件: 2}}（不收整数层级列）；序号、编号列写 numbering: outline（1、1.1…，层级为空不编）或 seq（1…n），值由工具编。"
    "分组 group {by: 列}（组头由工具生成）或 {by: \"outline\", rest_label: \"五金件\"}（层级 1 的行自己就是组头）；subtotals [{column, fn}] 每组出小计；"
    "合并 merge_rows {by: [名称, 规格], agg: {列: \"sum\" | \"formula\"}, join: [备注]}：sum 是各行相加，formula 是合并后按本列公式重算，含取整的公式列必须写明；"
    "派生表 derive {from: [表id…], where: 条件式, by: [键列], agg: {列: \"sum\"}} 由工具从各表生成行。row_styles 的 kind 另有 subtotal、group。"
    "公式与着色规则里写的数是算法的一部分，不用标出处；但公式的条件分支不直接给数字常数（要数就引用一列，或把数写在输入格里，输入格的数照常标出处）。"
    "编号、代码一类的列是标识符，不是数：编号列用 numbering，其余写 type text 并加 \"identifier\": true。"
    "删行、插行、排序、对调或删表、调表序时，不带 base，整张表重写；只给某些行补格、改格时可以带 base，只写这些行。"   # 2.4.0：改值可带 base（by-id），原句“改既有的行（改值、……）……整张表重写。”随改，草稿
)


# 2.1.0 新增的说明句（上面两段说明里原样出现；tests/test_contribution.py 按它们剥回 1.0.1 的说明，证明只加不改）
Q = '"'
STYLE_DESC = [
 "2.1.0 起：样式 style 写 {fill 底色, color 字色, bold, italic}，颜色取色板：红、橙、黄、绿、蓝、深蓝、灰、浅灰、白、黑、浅红、浅黄。",
 f"列的默认样式写在 columns[].style；表头写 header_style；合计行写 row_styles [{{kind: {Q}total{Q}, style}}]。",
 f"某一行、某一格的样式写在那一行里：行写成对象，加保留键 {Q}$style{Q}: {{row: 整行样式, cells: {{列名: 这一格的样式}}}}，例如 ",
 f"{{{Q}品名{Q}: {Q}投影仪{Q}, {Q}单价{Q}: 12800, {Q}$style{Q}: {{{Q}cells{Q}: {{{Q}单价{Q}: {{{Q}fill{Q}: {Q}黄{Q}}}}}}}}}；样式跟着行走，排序、插行、删行都不用改行号。",
 f"条件规则 rules 按次序写 [{{when 条件, apply_to, style}}]：when 与公式同一种写法，例如 {Q}金额 > 10000{Q}、{Q}实际 > 预算{Q}、{Q}执行率 > 100%{Q}，",
 "日期写在双引号里（到货日期 > 后接双引号括起的 2026-11-20）；",
 f"apply_to 缺省给条件里的列着色，写 {Q}row{Q} 整行着色，或写列名数组；色阶写 {{scale: {{column, from, to}}}}。",
 "规则只管数据行；同一属性先命中的规则先得；规则压过格、行、列上的样式（与 Excel 相同）。rules 给了就整组替换：要加一条，把原有的连同新的按次序一起写出。",
 "日期列可写 date_format（YYYY-MM-DD / YYYY/MM/DD / YYYY年M月D日 / M月D日 / YYYY.MM.DD），只改显示，Excel 里仍是日期；数值列可写 thousands true/false 定千分位。",
]
FORMULA_ADD = [
 "公式还可用 roundup、rounddown（向上、向下取整，例如 roundup(总数量 * (1 + 损耗率))）、ceiling(x, 倍数)、floor(x, 倍数)，",
 "比较 > >= < <= = <> 与 and、or、not、if(条件, 甲, 乙)（状态这类文字列写 if，type 写 text，两支写双引号里的文字，不写数字常数），",
 "total(列) 取本列合计、cumsum(列) 从首行累加到本行。百分比列在公式里是小数：12.5% 是 0.125，100% 可直接写成 100%；",
 "百分比公式列算出来的也是小数（实际 / 预算）。",
]
TOT_ADD = ["fn 写 formula 时合计行按本列公式重算（比率列：实际合计 ÷ 预算合计），写 none 留空。"]
NUMBER_ADD = ["表格里能读成数的值一律存为数字，可以计算；不提供把数字列改成文本。用户要文本，如实说明：下载后在 Excel 里改。"]   # 立法者 2026-11-12：表格数字默认就是数字（执行令 2.1.0 §一 补 第 1 条）
STRUCT_DESC = ['2.2.0 起：只有个别格算法不同时，把这一列当输入列（不写 formula），在格里写式 {\"$expr\": \"6*28\"}；式里可用数、函数（取整的步长、位数可省，如 ceiling(x)）、', '本行的列，引用别的行写 @行id.列、别的表写 @表id/行id.列，被引用的行写 \"$id\"（如 \"r1\"）；式里每个数都要有出处。整列算法相同的一律用列公式。', '跨表汇总写 sumif(表id.条件列, 本行的列, 表id.求和列)、countif(表id.条件列, 本行的列)、total(表id.列)；sheet_order [表id…] 定表的次序。', '层级：outline_from {column: 一列文字, levels: {主件: 1, 焊接子件: 2}}（不收整数层级列）；序号、编号列写 numbering: outline（1、1.1…，层级为空不编）或 seq（1…n），值由工具编。', '分组 group {by: 列}（组头由工具生成）或 {by: \"outline\", rest_label: \"五金件\"}（层级 1 的行自己就是组头）；subtotals [{column, fn}] 每组出小计；', '合并 merge_rows {by: [名称, 规格], agg: {列: \"sum\" | \"formula\"}, join: [备注]}：sum 是各行相加，formula 是合并后按本列公式重算，含取整的公式列必须写明；', '派生表 derive {from: [表id…], where: 条件式, by: [键列], agg: {列: \"sum\"}} 由工具从各表生成行。row_styles 的 kind 另有 subtotal、group。']   # 2.2.0 新增的说明句
NUM22_DESC = ['公式与着色规则里写的数是算法的一部分，不用标出处；但公式的条件分支不直接给数字常数（要数就引用一列，或把数写在输入格里，输入格的数照常标出处）。', '编号、代码一类的列是标识符，不是数：编号列用 numbering，其余写 type text 并加 \"identifier\": true。']   # 2.2.0 §二 补（立法者 11-12，17 TL-30 v0.2.99）
REF_ADD = ["格里的值取自某张回执时，写 {\"$ref\": \"回执id#路径\"} 代替它：回执id 照输入材料里那张回执的 id 原样写；路径从回执顶层起照键名逐层写，每层前面写一个 /，所以路径以 / 开头；数组写序号（从 0 起）。"]   # 2.3.3 新增的说明句（P5 B1）
BUILD_ONLY_ADD = ["改既有的行（改值、删行、插行、排序、对调）或删表、调表序时，不带 base，整张表重写。"]
# 2.4.0（mengosv2 规格改句草案-未填项位置声明 §六 A；逐字写法为草稿，以回放读数定）：新增三句与改一句
ADD_240 = ["列可写 required: true 表示必填：必填列有格没有值时照样成表，回执的 unfilled 逐格列出，这些格都填上才算完成。", "带 base 写增量时，行写成带 $id 的对象行，例如 {\"$id\": \"r2\", \"数量\": 3}：$id 相同的并入原来那一行，只改写到的格；没有这一行就加在后面。不带 base 整表重写时仍可写数组行；以后要按行补格的行请写上 $id。".replace('\\"', '"'), "回执的 unfilled 列出还没填的格（表 id、行 $id、列 key）和还没有数据行的表，照着补。"]
EDIT_240 = [("删行、插行、排序、对调或删表、调表序时，不带 base，整张表重写；只给某些行补格、改格时可以带 base，只写这些行。", "改既有的行（改值、删行、插行、排序、对调）或删表、调表序时，不带 base，整张表重写。")]
assert all(x in TABLE_DESC for x in FORMULA_ADD + TOT_ADD + STYLE_DESC + NUMBER_ADD)
assert all(x in TABLE_DESC_BUILD for x in FORMULA_ADD + TOT_ADD + STYLE_DESC + STRUCT_DESC + [n for n, _ in EDIT_240] + ADD_240)
assert all(x in TABLE_DESC for x in STRUCT_DESC + NUM22_DESC)
assert all(x in TABLE_DESC_BUILD for x in NUM22_DESC)
assert all(x in TABLE_DESC and x in TABLE_DESC_BUILD for x in REF_ADD)
# 2.5.0：数量容器 $count 的说明句，接在 $ref 那句之后（逐字写法为草稿，交调度，以实验定）
ADD_250 = ["数量格的值要来自回执时，对象行里写保留键 $count：{列名: 值}，值写 {\"$ref\": \"回执id#路径\"}，或写 {\"$calc\": \"算式\", \"refs\": {名字: \"回执id#路径\"}}，算式里的量用 refs 里的名字，常数只写所引规范里写明的数。$count 里的格并入这一行，同一列只写一处。"]
TABLE_DESC = TABLE_DESC.replace(REF_ADD[0], REF_ADD[0] + ADD_250[0], 1)
TABLE_DESC_BUILD = TABLE_DESC_BUILD.replace(REF_ADD[0], REF_ADD[0] + ADD_250[0], 1)
assert all(x in TABLE_DESC and x in TABLE_DESC_BUILD for x in ADD_250)
# 2.5.1：列属性 count 的说明句，接在 required 那句之后（只在 build 的说明里；逐字为草稿，交调度以实验定）
ADD_251 = ["列可写 count: true：这一列的值只认写在行的 $count 里的格；别处写的值不进表，回执的 unfilled 逐格列出，写进这一行的 $count 才算填上。"]
TABLE_DESC_BUILD = TABLE_DESC_BUILD.replace(ADD_240[0], ADD_240[0] + ADD_251[0], 1)
assert all(x in TABLE_DESC_BUILD for x in ADD_251)
# 2.5.2：按规范留空的写法，接在 count 那句之后（只在 build 的说明里；逐字为草稿，交调度以实验定）
ADD_252 = ["count 列的格按规范要留空时，在 $count 里写 {\"$blank\": \"条文号\"}（如 {\"数量\": {\"$blank\": \"T2.3\"}}）：这一格留空、不算未填，回执的 blanks 记下所依据的条文。"]
TABLE_DESC_BUILD = TABLE_DESC_BUILD.replace(ADD_251[0], ADD_251[0] + ADD_252[0], 1)
assert all(x in TABLE_DESC_BUILD for x in ADD_252)
# ═══ 2.6.5 卡上旧句改字 K1–K5（工程设计-table265与na闸 2026-12-01 §3.1，立法者 2026-12-01「确认开工」；改句只改这里）═══
#   2.6.5 的回执不再带原因、现值、应值，告警移出 output；卡上与之不符的五句按此改。K4 在能力声明里（不进 GEN），同步改。
CARD_K1_CHECK = "每条给出结论 pass（满足）/ fail（未满足）/ unknown（核不了）与未满足的位置，并给总判定。"
CARD_K2_EXPECT = "未满足的核对项只报哪一条、哪几处、还差多少（报法见本工具说明）。"
CARD_K3_BUILD = "产出台与 Excel 重算一致；个别取整或比较的边界值可能不一致，记在诊断文件里供人查。"
CARD_K4_RECALC = "个别边界值不一致时记入诊断文件（excel_float）"
CARD_K5_EXPR = "核对项原文里“=”后面的算式可以原样写进来。"
# ═══ 2.6.5 卡上说明（mengosv2 工程设计-table265与na闸 2026-12-01 §1.4 S2–S5；Fable 审定稿 2026-12-01，待用户确认，改句只改这里）═══
#   S1（table.check 的 summary 计数句）在 checker.py 的 SUMMARY_*。
#   §3.2：S2、S3、S5 进 table.check 的 input_schema 顶层说明（接在 K1 后），S4 进 table.build 的顶层说明；output_schema 里的同句保留。
CARD_S2_FAILED = "未满足项：每条未满足的核对项一句（同一行按格的几条并成一句），只说哪一条、哪几处、还差多少；为空表示没有未满足的核对项"
CARD_S3_CHECKS = ("逐条结果：每条核对项的原文 src、种类 kind、结论 verdict（pass 满足、fail 未满足、unknown 核不了）、这次不适用 na、"
                  "牵涉的格 cells、未满足的位置 where、规范包作者的提示 hint")
# 2.6.6：S4 在“没有算出值的格或列公式”后补括注，公示“公式算得出”拆成的子要求各报到哪一处（最小改动，其余逐字不变）。
# 2.9.2：表最上一层不带数据的键、rows 是空的表移到 notices。新句待负责人逐字签
CARD_S4_UNFILLED = ("未填项：必填列没有值的格；没有收的格或行；表最上一层写了、没有收的 columns、rows、totals；"
                    "没有算出值的格或列公式（用了不在可用函数里的哪些函数、引用的哪一格没有值、除数为零）；没有数据行的表（写了 rows 而它是空的不算）。"
                    "每处一条，只说是哪一处；为空表示没有未填项")
CARD_N1_NOTICES = "工具报的事实，不是未填项：表最上一层写了、工具没有收、又不带数据的键；rows 是空的表；CSV 里放不下的 notice、banner。只在有时写出"
CARD_NOTICES_EXPORT = "CSV 里放不下的 notice、banner。只在有时写出"
CARD_NOTICE = "标在总标题旁边的一句话。由引擎照填表回执放上，不用写"
CARD_S5_UNMET = ("未满足的核对项按种类报：按格的核对项只说这一条；整本、整列的核对项和工具内置的核对列出不合的格或列"
                 "（至多 5 处，再多写“等 n 处”，n 是总处数）；指到的表不存在写“缺表 表名”；行数不够或超出写“还差 n 行”“多了 n 行”；"
                 "缺列或次序不对列出列名；两处一致、合计相等列出对不上的键或格；规范包作者写在核对项后面的提示，照原文接在句末（“。提示：……”）。")

# r19（功能清单 A1、A2、A6、B1；逐字为草稿，待立法者定）：格公式改用“表名/行名/列名”指别的格（旧的 @行id.列 照收、说明里不再出现），
#   $calc 的举例去掉（功能保留），$ref 不再只说数量格，count 列直接写的格也收，未填项按“表名/行名/列名”指格。说明里各处一起改（核对、导出两份与 build 一份）。
R19 = [
    ("本行的列，引用别的行写 @行id.列、别的表写 @表id/行id.列，被引用的行写 \"$id\"（如 \"r1\"）；式里每个数都要有出处。整列算法相同的一律用列公式。",
     "本行的列。一格的值由别的格算出时写成格公式：{\"$expr\": \"物料/钢板/数量 * 单价/钢板/值\"}——用 表名/行名/列名 指别的格，行名写那一行前三列里的名字；"
     + CARD_K5_EXPR + "数量格也可以这样写。整列算法相同的一律用列公式。"),
    (ADD_250[0],
     "数量格的值也可以写在行的保留键 $count 里：{列名: 值}，值的写法与普通格相同（数、{\"$ref\": \"回执id#路径\"} 或格公式）。$count 里的格并入这一行，同一列只写一处。"),
    (ADD_251[0], "列可写 count: true：这一列按必填对待，值写在格里或写在这一行的 $count 里都可以。"),
    (ADD_240[2], "回执的 unfilled 列出还没填、算不出或没有收的格（写成 表名/行名/列名）和还没有数据行的表，照着补。"),
]
for _old, _new in R19:
    assert _old in TABLE_DESC_BUILD, _old
    TABLE_DESC_BUILD = TABLE_DESC_BUILD.replace(_old, _new)
    TABLE_DESC = TABLE_DESC.replace(_old, _new)
    for _lst in (STRUCT_DESC, ADD_240, ADD_250, ADD_251):
        _lst[:] = [_new if x == _old else x for x in _lst]
assert "@行id" not in TABLE_DESC + TABLE_DESC_BUILD and "$calc" not in TABLE_DESC + TABLE_DESC_BUILD
# 2.6.3 修法 E（mengosv2 工程设计-E6修法 2026-12-01 §E）：build 卡点明 $expr / $calc 分工，接在“一格的值由别的格算出时写成格公式……
#   整列算法相同的一律用列公式。”之后。只进 build 一份，核对、导出两份不加。进模型的话，草稿，逐字待用户确认；改句只改 ADD_263。
ADD_263 = ["表里要算的格写格公式 {\"$expr\": …}，由本工具算，函数用本说明里的（round、roundup、rounddown、ceiling、floor、if 等）。"
           "不要写成 {\"$calc\": …}：$calc 交给计算器另算，计算器只认它自己的函数（没有 round、ceiling、if），算不出的格不收。"]
assert TABLE_DESC_BUILD.count(R19[0][1]) == 1
TABLE_DESC_BUILD = TABLE_DESC_BUILD.replace(R19[0][1], R19[0][1] + ADD_263[0], 1)
assert "@行id" not in TABLE_DESC + TABLE_DESC_BUILD and "$calc" not in TABLE_DESC + TABLE_DESC_BUILD.replace(ADD_263[0], "")
assert ADD_263[0] in TABLE_DESC_BUILD and ADD_263[0] not in TABLE_DESC
# ═══ 2.6.7 卡上可用函数合成一处（mengosv2 实验-残差口径对照 §17.5、§17.7，立法者 2026-12-02「同意。」；改句只改这里）═══
#   原来分散两处（“可用 round、abs、min、max”与“公式还可用 roundup、…、ceiling(x, 倍数)、floor(x, 倍数)”），缺 sqrt、sumif、countif，
#   ceiling、floor 写成两参数。合成一处完整清单，从求值器的函数表生成（formula.FN_NAMES、FUNCS 的元数），以后与函数表不会不一致；
#   别处列举函数的地方改成指向这一处。公示补全，不新增规则。核对、导出两份与 build 一份一起改（$calc 分工句只在 build）。
import formula as F  # noqa: E402


def _fn_card():
    """卡上唯一一处可用函数清单：名单照函数表次序；取整五个函数的元数照 FUNCS 写（都是一个或两个参数）。"""
    grp = F.FN_DIGITS + F.FN_MULTIPLE
    assert {F.FUNCS[n] for n in grp} == {(1, 2)}, "取整函数的元数变了，改这句"
    d, m = "、".join(F.FN_DIGITS), "、".join(F.FN_MULTIPLE)
    return (f"可用函数：{F.FN_LIST}。"
            f"{'、'.join(grp)} 写一个或两个参数：只写一个时取到整数，例如 roundup(总数量 * (1 + 损耗率))、ceiling(x)；"
            f"写两个时，第二个参数在 {d} 里是保留的小数位数，在 {m} 里是取整的倍数，例如 ceiling(x, 50)。")


CARD_FN = _fn_card()
CARD_267 = [   # (旧, 新)；diag.card_267_edits() 反过来用，把卡还原成 2.6.6 比对更早的钉值
    ("与括号，可用 round、abs、min、max，", "与括号和下面的可用函数，"),
    ("公式还可用 roundup、rounddown（向上、向下取整，例如 roundup(总数量 * (1 + 损耗率))）、ceiling(x, 倍数)、floor(x, 倍数)，"
     "比较 > >= < <= = <> 与 and、or、not、if(条件, 甲, 乙)",
     CARD_FN + "比较 > >= < <= = <> 与 if(条件, 甲, 乙)"),
    ("式里可用数、函数（取整的步长、位数可省，如 ceiling(x)）、", "式里可用数、可用函数、"),
    ("函数用本说明里的（round、roundup、rounddown、ceiling、floor、if 等）。", "函数用上面的可用函数。"),
]
for _old, _new in CARD_267:
    assert TABLE_DESC_BUILD.count(_old) == 1, _old
    TABLE_DESC_BUILD = TABLE_DESC_BUILD.replace(_old, _new)
    assert TABLE_DESC.count(_old) == (0 if _old in ADD_263[0] else 1), _old
    TABLE_DESC = TABLE_DESC.replace(_old, _new)
ADD_263[0] = ADD_263[0].replace(CARD_267[3][0], CARD_267[3][1])
assert TABLE_DESC_BUILD.count(CARD_FN) == 1 and TABLE_DESC.count(CARD_FN) == 1
# ═══ 2.6.9 表格卡引用说明句定稿（K-0 第五轮复跑新乙首写 10/10；用户 2026-12-03 定稿，逐字，标点也算；
#   mengosv2 claude/pm-handoff pm-handoff/pm/cards/表格卡末句定稿-交表格工具线.md；改句只改这里）═══
#   原 2.3.3 P5 B1 句（REF_ADD[0]）整句换成定稿句：整张表的行取自回执里一整块行时 rows 整个写一条整块引用（引擎 LD-E1 整块代入），
#   零散单格才逐格写；几张表一起写在 sheets 里一次交出。build、check、export 三份一起改（各一处）。$count 说明与字段描述里的单值 $ref 不动。
CARD_269_FINAL = ("整张表的行取自某张回执里的一整块行（例如取数回执的 readings.rows）时，rows 整个写成一条 {\"$ref\": \"回执id#/readings/rows\"}，"
                  "由系统按回执整块搬入，不逐行抄写，也不逐格写引用：回执id 照输入材料里那张回执的 id 原样写；"
                  "路径从回执顶层起照键名逐层写，每层前面写一个 /，所以路径以 / 开头；数组写序号（从 0 起）。"
                  "只有零散的单格取自回执时，才在那一格写 {\"$ref\": \"回执id#路径\"} 代替它。"
                  "要一起交的几张表（例如读数表与出量表），都写在 sheets 里，一次交出，不要只交其中一张。")
CARD_269 = [(REF_ADD[0], CARD_269_FINAL)]   # (旧, 新)；diag.card_269_edits() 反过来用，把卡还原成 2.6.8 比对更早的钉值
for _old, _new in CARD_269:
    assert TABLE_DESC_BUILD.count(_old) == 1 and TABLE_DESC.count(_old) == 1, _old
    TABLE_DESC_BUILD = TABLE_DESC_BUILD.replace(_old, _new)
    TABLE_DESC = TABLE_DESC.replace(_old, _new)
assert TABLE_DESC_BUILD.count(CARD_269_FINAL) == 1 and TABLE_DESC.count(CARD_269_FINAL) == 1

# 2.7.2 TB-4：样式加 editable。进模型的两处说明，负责人 2026-12-03 23:08 定稿（“editable 同意”；一期/10 己节 F4-1、F4-2，claude/project-thread-08buap @5d27530c），一字不改。
CARD_272_RO_STYLE = "样式 style 写 {fill 底色, color 字色, bold, italic, editable 可否更改}，"
CARD_272_RO_WHERE = "editable 只写在列的默认样式和行、格的 $style 里；不写就是可以改；写 false 的格在表上不能选中去改，也不能直接改，格上写 true 可解开。"
CARD_272 = [("样式 style 写 {fill 底色, color 字色, bold, italic}，", CARD_272_RO_STYLE),
            ("样式跟着行走，排序、插行、删行都不用改行号。", "样式跟着行走，排序、插行、删行都不用改行号。" + CARD_272_RO_WHERE)]
# 2.7.2 TB-3 A（架构线 12-03 23:03）：单格引用的写法说清楚（同表也写表名；点号只用在跨表汇总的函数里）。负责人 2026-12-03 23:26 逐字定稿（26 号 L1）。
CARD_272_REF = ("用 表名/行名/列名 指别的格，三段用斜杠隔开，表名也可写表 id；同一张表里的格也要写表名，如 出量表/立柱/数量、读数表/列数/value；"
                "点号 表id.列 只用在跨表汇总的函数里，指单格不用点号；同一张表里由别的格算出的格也写格公式，不写 {\"$ref\": …}，$ref 只用来引回执；")
CARD_272.append(("用 表名/行名/列名 指别的格，", CARD_272_REF))
for _old, _new in CARD_272:
    assert TABLE_DESC_BUILD.count(_old) == 1 and TABLE_DESC.count(_old) == 1, _old
    TABLE_DESC_BUILD = TABLE_DESC_BUILD.replace(_old, _new)
    TABLE_DESC = TABLE_DESC.replace(_old, _new)


CARD_FILLED = "填表结果整本：一条引用 {\"$ref\": \"回执id#/book\"}，回执是 table.fill 的。填好的各张表照它出，不用再写；要在其中一张表里加行，sheets 里写那张表的 id 和 rows，接在填好的行后面；标着 closed 的表不收。"
CARD_FILLED_SAME = "填表结果整本：一条引用 {\"$ref\": \"回执id#/book\"}，回执是 table.fill 的。写法和 table.build 的 table 一样，那时在 sheets 里另加的行、另加的表照样写上。"


# 必填的几样：标题，每张表的列。2.11.15：写了 filled 的，标题照填表结果，在填好的表里加行也不用写列
WHOLE_UNLESS_FILLED = {"if": {"required": ["filled"]}, "then": {}, "else": {"required": ["title"], "properties": {"sheets": {"items": {"required": ["columns"]}}}}}


# 表里的图（2.12.0）。新字待负责人签。收图位置用现成声明 x-mengos-attachment-file（只沿 properties、items 找得到，所以图放在表这一层，格里写 id）
CARD_PICTURES = "表里的图，格的类型是 picture 的列写图的 id。由引擎照填表回执放上，不用写"
PICTURES = {"type": "array", "maxItems": 50, "description": CARD_PICTURES, "items": {"type": "object", "required": ["id"], "additionalProperties": False, "properties": {
    "id": {"type": "string", "pattern": "^[A-Za-z0-9_-]{1,40}$"}, "file": {"type": "object", "x-mengos-attachment-file": True},
    "caption": {"type": "string", "maxLength": 200}, "sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"}}}}
PICTURE_INTAKE = {"media_types": ["image/png"], "max_bytes": 5 * 1024 * 1024, "max_total_bytes": 80 * 1024 * 1024, "max_count": 50}


# 2.13.0（17 TL-30n 收逐项数据的声明，负责人 2026-12-31 签）：不属于哪一行的整体结果收在 whole（工具另起一张表）；声明只写在出成品那件的单张表 rows 上
WHOLE_PAIRS = {"type": "array", "maxItems": 1000, "x-mengos-data": True,
               "items": {"type": "object", "required": ["name", "value"], "additionalProperties": False,
                         "properties": {"name": {"type": "string", "maxLength": 200}, "value": CELL}}}
ITEMS_DECL = {"id": ID_KEY, "columns": {"at": "/table/columns", "title": "title"}, "product": "/table/title", "note": "/table/note",
              "whole": {"at": "/table/whole", "name": "name", "value": "value"}, "list": "/table/list_name"}
# 17 TL-30n：交回的整份入参和来处表，只给引擎用
WHOLE_BACK = {"input_whole": {"type": "object", "x-mengos-provenance": "echo", "x-mengos-engine-only": True,
                              "x-mengos-whole-args": {"list": "/input_whole_from", "at": "at", "from": "from"}},
              "input_whole_from": {"type": "array", "x-mengos-provenance": "echo", "x-mengos-engine-only": True, "items": {
                  "type": "object", "required": ["at", "from"], "additionalProperties": False, "properties": {"at": {"type": "string"}, "from": {"type": "string"}}}}}


def table_def(build=False):
    """build=True：table.build 的贡献型定义；否则核对与导出用的 1.x 定义（逐键同 1.0.1）。"""
    rows = ROWS_BUILD if build else ROWS
    sheet_props = {**SHEET_PROPS, "rows": rows}
    sheet = {"type": "object", **({"required": ["id"]} if build else {}), "additionalProperties": False,
             "properties": {"id": SHEET_ID, "name": {"type": "string", "maxLength": 200}, **sheet_props, "open": {"type": "boolean", "description": CARD_OPEN}, "derive": DERIVE,
                            "sources": {"type": "array", "maxItems": 100, "items": {"type": "string", "maxLength": 1000},
                                        "description": "写在这里也行，并入整张表的 sources"},
                            "assumptions": {"type": "array", "maxItems": 100, "items": {"type": "string", "maxLength": 1000},
                                            "description": "写在这里也行，并入整张表的 assumptions"}}}
    sheets = {"type": "array", "minItems": 1, "maxItems": 20, "items": sheet}
    if build:
        sheets = {**sheets, "x-mengos-merge": {"mode": "by-id", "id": "id", "label": "name"}}
    t = {"type": "object"}
    t["additionalProperties"] = False
    t["description"] = TABLE_DESC_BUILD if build else TABLE_DESC
    t["properties"] = {
        "schema": {"const": "mengos.table/1"},
        "title": {"type": "string", "minLength": 1, "maxLength": 200},
        "subtitle": {"type": "string", "maxLength": 200},
        "notice": {"type": "string", "title": "表上那句提示", "maxLength": 1000, "description": CARD_NOTICE},      # 2.11.8；2.11.10 加 title：引擎给人看的话里用这个名字
        "name": {"type": "string", "maxLength": 200, "description": "单张表写法里的表名；缺省取标题"},
        "lang": {"enum": ["zh-CN", "en"], "description": "meta.lang 的简写"},
        "meta": {"type": "object", "additionalProperties": False, "properties": {
            "lang": {"enum": ["zh-CN", "en"]},
            "author": {"type": "string", "maxLength": 200},
            "org": {"type": "string", "maxLength": 200},
            "date": {"type": "string", "pattern": "^(\\d{4}-\\d{2}-\\d{2})?$"},
            "version": {"type": "string", "maxLength": 200}}},
        "sheets": sheets,
        "sheet_order": {"type": "array", "maxItems": 20, "items": SHEET_ID, "description": "表的次序（表 id 的数组）；没列进去的表排在后面"},
        "pictures": PICTURES,
        **sheet_props,
        **({"rows": {**rows, "x-mengos-items": ITEMS_DECL}} if build else {}),
        "whole": WHOLE_PAIRS,
        "list_name": {"type": "string", "maxLength": 200},
        "sources": {"type": "array", "maxItems": 100, "items": {"type": "string", "maxLength": 1000}},
        "assumptions": {"type": "array", "maxItems": 100, "items": {"type": "string", "maxLength": 1000}},
    }
    t["properties"]["filled"] = {"type": ["object", "array"], "x-mengos-data": True, "x-mengos-ref-only": True, "description": CARD_FILLED if build else CARD_FILLED_SAME, "properties": {"pictures": PICTURES}}      # 2.11.15；2.11.16 核对、导出也收；2.11.18 写上 array：引到一串行的也送到工具，由工具说该引哪里
    if not build:
        t.update(WHOLE_UNLESS_FILLED)
    return t


TABLE = table_def()
TABLE_BUILD = table_def(build=True)
BASE_SLOT = {"type": "string", "x-mengos-base": True,
             "description": "上一版产物的回执节点 id（取输入材料中标 $best:true 的那条）；给出时只写改动的部分，引擎按标注合并"}
# 不带 base 时的必填（整体写法）：与 1.0.1 相同——table 必填，table.title 必填，每张 sheet 的 columns 必填
WHOLE_REQUIRED = {"required": ["table"], "properties": {"table": WHOLE_UNLESS_FILLED}}
SHA = {"type": "string", "pattern": "^[0-9a-f]{64}$"}

# 2.9.0（工具契约 v3 第二期，04-v3工具设计方案 4.2、7.2）：回执字段的来源声明。
#   x-mengos-provenance 写在父节点上管整棵子树，子节点可覆盖；三件工具都在回执顶层写 echo，再逐个标出量出、推断、缺项。
#   六种来源里本包用到四种：measured（量出）、echo（回显）、inferred（推断）、missing（缺项）；没有查表与人补。
PROV = "x-mengos-provenance"
MEASURED, ECHO, INFERRED, MISSING = "measured", "echo", "inferred", "missing"


# 2.9.1（17 TL-30h 担保范围声明；共同说明第 4 条）：量出处显式写 x-mengos-warrants ["value"]（与缺省相同，证据门只认写过担保范围的工具为新契约）。
#   担保范围与来源声明写在同一节点（引擎在声明所在节点上读），不写在回执根上（TL-30h 禁写）；table.check 的 verdict 两层不写（认证不认）。
WAR = "x-mengos-warrants"
WARRANTS = {MEASURED: ["value"]}


def prov(src, schema, **extra):
    """给一段 schema 加来源声明（不改原对象）。extra 用于 x-mengos-derived-from 等同层关键字。量出处同时写担保范围（2.9.1）。"""
    out = {**schema, PROV: src, **({WAR: WARRANTS[src]} if src in WARRANTS else {})}
    for k, v in extra.items():
        out["x-mengos-" + k.replace("_", "-")] = v
    return out


# 合计按“派生随入参”判（04 4.2 第 3 条、7.2）：合计值由入参 table 里标了 x-mengos-data 的行算出，
#   引擎查证件账，行都引自有证回执才算量出，有一格是手写的就降为推断。指针指入参 table 整体（单表 /table/rows、多表 /table/sheets/*/rows 都在其下）
TOTALS_DERIVED_FROM = "/table"

FILES = {"type": "array", "items": {"type": "object", "required": ["path", "format", "role", "media_type", "bytes", "sha256"],
                                    "additionalProperties": False, "properties": {
    "path": {"type": "string", "pattern": "^[^/\\\\]+$", "description": "相对 workdir 的文件名"},
    "format": {"enum": ["json", "view", "md", "xlsx", "csv", "png"]},
    # 2.6.5（17 TL-4c）：诊断文件（build、export 的告警全文）与核对报告（check 的全字段逐条结果），供人查
    "role": {"enum": ["table.model", "table.view", "table.text", "table.excel", "table.csv", "table.diagnostics", "table.check.report", "table.picture"]},
    "media_type": {"type": "string"},
    # 2.9.0：文件确实写出了，字节数与 sha256 由工具量出（7.2 table.export 一行；build、check 的 files 同一份 schema，同样标）
    "bytes": prov(MEASURED, {"type": "integer", "minimum": 1}),
    "sha256": prov(MEASURED, SHA)}}}
OBJECT = {"type": "object", "description": "object：要处理的表（table）；也可以直接给表的内容 table，二选一。"}
EXEC = {"kind": "process", "entry": "table_tool.py", "mode": "sync"}
EXPORT_FORMATS = ["xlsx", "csv", "md", "json"]

BUILD = {
    "tool_id": "table.build",
    "trust_claim": "T1",
    "effect": "none",
    "executor": EXEC,
    "cost": {"latency": 300, "price": 0, "timeout": 60000},
    "input_example": {"table": {
        "title": "减速机物料清单",
        "columns": [{"key": "part", "title": "零件"}, {"key": "qty", "title": "数量", "type": "integer"},
                    {"key": "price", "title": "单价", "type": "money", "unit": "元"},
                    {"key": "amount", "title": "金额", "type": "money", "unit": "元", "formula": "qty * price"}],
        "rows": [["输入轴", 1, 860], ["齿轮", 2, 1250.5], ["轴承 6208", 4, 95]],
        "totals": ["金额"]}},
    "signature": {
        "input_schema": {
            "type": "object", "additionalProperties": False,
            "if": {"required": ["base"]}, "then": {"required": ["base"]}, "else": WHOLE_REQUIRED,
            "description": (
                "要交付一张表格时用：清单、台账、明细、对照表、报价单、排班表，或要 Excel、CSV 文件。"
                "你把数据写进 table：各列、各行的值，需要的公式列与合计；任务只给了要求时，数据由你按要求整理。"
                "本工具统一各列的类型、单位与小数位，按公式算出公式列和合计；交付 Excel 文件（表头、冻结首行、筛选、数字格式、能重算的公式、样式与条件格式），"
                "以及产出台上可排序查看的版本和 Markdown 原文。任务要 CSV 时，在与 table 并列的 formats 里写 [\"xlsx\", \"csv\"]。"
                + CARD_K3_BUILD + CARD_S4_UNFILLED + "。"),
            "properties": {
                "base": BASE_SLOT,
                "table": TABLE_BUILD,
                "name": NAME,
                "formats": {"type": "array", "uniqueItems": True, "items": {"enum": ["xlsx", "csv"]},
                            "description": "除表模型、产出台数据与 Markdown 外还要哪些文件：xlsx（Excel，缺省）、csv。写在 table 外面、与 table 并列，例如 {\"table\": {…}, \"formats\": [\"xlsx\", \"csv\"]}。"},
            },
        },
        "output_schema": {
            "type": "object", "additionalProperties": False, PROV: ECHO,   # 2.9.0：title、name、table_sha256 及没另标的字段为回显
            # 2.6.5（17 TL-4c）：去掉 warnings（全文进 <名>.diagnostics.json，files 里 role table.diagnostics）；stats 不再计告警条数
            "required": ["title", "table_sha256", "name", "sheets", "stats", "files"],
            "properties": {
                **WHOLE_BACK,
                "title": {"type": "string"},
                "table_sha256": SHA,
                "name": {"type": "string"},
                "sheets": {"type": "array", "items": {"type": "object", "required": ["name", "rows", "columns"], "properties": {
                    # 2.9.0：行数、列为量出；表名为回显；合计值量出并随入参降级，合计的列名与算法为回显
                    "name": {"type": "string"}, "rows": prov(MEASURED, {"type": "integer"}),
                    "columns": prov(MEASURED, {"type": "array", "items": {"type": "string"}}),
                    "totals": {"type": "array", "items": {"type": "object", "required": ["column", "fn", "value"], "properties": {
                        "column": {"type": "string"}, "fn": {"type": "string"},
                        "value": prov(MEASURED, {"type": ["string", "null"]}, derived_from=TOTALS_DERIVED_FROM)}}}}}},
                "stats": prov(MEASURED, {"type": "object", "required": ["sheets", "rows", "columns", "cells", "empty_cells", "formula_columns"],
                          "additionalProperties": False,
                          "properties": {k: {"type": "integer"} for k in ("sheets", "rows", "columns", "cells", "empty_cells", "formula_columns")}}),
                "files": FILES,
                "pictures": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["id", "data"], "properties": {
                    "id": {"type": "string"}, "data": {"type": "object", "additionalProperties": False, "required": ["object_ref", "media_type"], "properties": {
                        "object_ref": {"type": "string", "pattern": "^[0-9a-f]{64}$"}, "media_type": {"const": "image/png"}}}}}},
                "assumptions": prov(INFERRED, {"type": "array", "items": {"type": "string"}}),
                # 2.4.0（17 TL-30e）：未填项清单——必填格没有值、表没有数据行，各一条；引擎只看空不空、原样给模型
                # 2.5.2：按规范留空的格（$blank），每格一条，带所依据的条文号；只在有时写出
                "blanks": prov(MISSING, {"type": "array", "items": {"type": "string"}}),   # 2.9.0：7.2 表 blanks 为缺项
                # 2.9.2（方案第三十六节第 3 条、三十六补之二）：说的都是入参本身，来源为回显（不是缺项，引它不判未满足）
                "notices": prov(ECHO, {"type": "array", "items": {"type": "string"}, "description": CARD_N1_NOTICES}),
                # 2.6.4（残差契约口径 §T.3，用户 2026-12-01 逐字确认）：每处只说是哪一处；原因进 warnings
                "unfilled": {"type": "array", "items": {"type": "string"}, "x-mengos-unfilled": True, PROV: MISSING,
                             "description": CARD_S4_UNFILLED},
            },
        },
    },
    "capability": {
        "ops": ["generate"],
        "in_types": ["table_plan"],
        "out_types": ["table"],
        "constraints": {"max_sheets": 20, "max_columns": 200, "max_rows": 100000, "max_cells": 1000000,
                        "column_types": ["text", "integer", "number", "money", "percent", "date", "bool", "picture"],
                        "formula_functions": list(F.FN_NAMES),   # 2.6.7：从函数表生成（值不变）
                        "cell_expr": "输入列的格可写 {\"$expr\": 式}：数、函数、本行的列、表名/行名/列名；公式列与编号列不收",
                        "expr_params_not_data": EXPR_PARAMS,
                        "numbering": list(NUMBERINGS), "max_outline_level": MAX_LEVEL,
                        "merge_agg": ["sum", "formula"], "derive_agg": ["sum"],
                        "formula_operators": ["+", "-", "*", "/", ">", ">=", "<", "<=", "=", "<>"],
                        "totals": ["sum", "avg", "min", "max", "count", "formula", "none"],
                        "style_properties": ["fill", "color", "bold", "italic", "editable"],
                        "palette": list(COLOR_NAMES[:12]),
                        "rule_kinds": ["when", "scale"], "max_rules": MAX_RULES, "row_style_kinds": list(ROW_KINDS),
                        "date_formats": list(DATE_FORMATS),
                        "excel_recalc": "产出台与 Excel 重算一致；取整、比较的参数先归整到 15 位有效数字，" + CARD_K4_RECALC,
                        "deterministic_files": True,
                        "latency_note": "几百行约 0.1 s；一万行约 1 s（含 Excel）"},
        "examples": [
            {"input": "把 20 种常用钢材的密度、屈服强度和参考价格列成一张 Excel 表", "output": "你整理好 20 行数据填进 table，单位写进各列的 unit → Excel 与产出台表格"},
            {"input": "导出这台减速机的物料清单，带数量、单价和金额合计", "output": "金额列 formula=\"数量 * 单价\"，totals [金额] → 带合计行的 Excel"},
            {"input": "把斐波那契数列前 30 项列成表，另给一份 CSV", "output": "两列 n、F(n)，30 行，formats [xlsx, csv]"},
            {"input": "排一张客服组下周的值班表，七天三班倒", "output": "列：日期、早班、中班、晚班；7 行"},
            {"input": "预算表里执行率超过 100% 的标红，合计行的执行率按公式算", "output": "rules [{when: \"执行率 > 100%\", style: {color: 红}}]，totals 里执行率 fn formula"},
        ],
        "non_goals": [
            "不替你找数据：表里的数据都由调用方给出，工具只整理、计算与排版",
            "不写成文的报告：表只是文章里的一部分时，交给长文工具",
            "不画图表，不做数据透视；跨表引用只在同一份工作簿内，不引用别的产出",
            "不读入已有的 Excel 文件",
            "不直接交 PDF",
        ],
    },
}

# 2.7.6（工-13 引-8）：不写死表名的两种写法。新句待架构组审、负责人逐字签
CHECK_EXPECT_W13 = ("sheets 列 sheet=名单表（名单表这一列里写的每个表名，工作簿里都要有这张表；缺的表逐个报出）；"
                    "sheet=* 可加 except=表,表（这几张表不核）。")
# 2.8.0（工-13，负责人 12-10 10:39、10:40）：result。新句待架构组审、负责人逐字签
CHECK_EXPECT_280 = ("result 列 … reason=理由列 [because=样子,样子]（每一格要么有值，要么这一行理由列里有一句“名空：理由”；只核一列时名不限，核几列时名写列名或这一行的名，几列可合写“列A、列B空：……”；"
                    "写了 because= 时理由要合其中一种样子，“…”代表任意字；只核有没有、合不合样子）；")
# 2.11.0：一条管一组表、一组行，五种新的核对。新句待设计线审、负责人逐字签
CHECK_EXPECT_2110 = ("2.11.0 起：表名写成结尾带 * 的（b*）管 id 以它开头的每一张表，sheet=、against=、from=、except= 都能这样写（unique 合起来查重，别的逐张核）；"
                     "cell、text 的行名里写“…”，那张表里合样子的每一行各核一遍，右边行名里的“…”是同一段字；实际对上了哪几张（哪几行）见回执 matched，没核到的见 unchecked；"
                     "rows 也可写 sheet=*；range 可加 int（整数，空格不核）；filled 列 min=N（至少 N 格有值）；numbered 列 from=1（从这个数起连着编，一张表一编）；"
                     "oneof 列 值 值 …（只取这几个值，空格不核）；row 列 = 算式 [tol=误差]（每一行拿同一行别的列算一遍，标题带斜杠的写 key，要用的格空着的行不核）；"
                     "order 可加 only（正好这些列）；sheet_order 表 表 … [only]（点名的表都在，按此先后；带 * 的有几张算几张；only 是没有别的表）；")
CHECK_EXPECT_ADD = ("2.2.0 起：sheet=* 管整本工作簿（nonempty、range 逐表核，unique 各表合起来查重）；"
                    "match 列 sheet=目标表 key=键列 against=表,表 [where=列:值]（按键比一列，如各分部的主件与总清单一致）；"
                    "sum_equal 列 sheet=目标表 by=键列,键列 from=表,表 [where=列:值]（按键之和相等，如标准件等于各分部五金之和）；"
                    "optional 列 …（这些列按规定可以整列为空）。" + CHECK_EXPECT_W13 + CHECK_EXPECT_280 + CHECK_EXPECT_2110 + CARD_K2_EXPECT + "要一张问题表时，把回执写成一张普通的表交 table.build。")

# 核验结果里格的位置（2.6.0；条目 cells / inputs 用）
POS = {"type": "object", "properties": {"sheet": {"type": "integer"}, "sheet_id": {"type": ["string", "null"]}, "row": {"type": "integer"},
       "rid": {"type": ["string", "null"]}, "col": {"type": ["string", "null"]}, "title": {"type": "string"}, "label": {"type": "string"},
                                          "at": {"type": "string"}}}      # 2.11.17：这一格写在入参里的哪里（JSON Pointer）

# 内置核对那一句。2.7.2 原句；2.7.4（工-09，负责人 2026-12-09 17:28 批）加过“有没有只有列名没有行的表、”与“（读数表里如实标为没读出的行不算）”；
# 2.7.5（判-13 第十一节、十一之二）：“有数据行”撤了，整列为空、占位字只提醒。新句待负责人逐字签
CHECK_BUILTIN_272 = "内置核对公式有没有除以零、有没有整列为空、有没有“待补”之类占位。"
CHECK_BUILTIN = "内置核对公式有没有除以零；另外提醒整列为空的列、写着“待补”之类占位的格（读数表里如实标为没读出的行不算），只提醒，不算未满足。"

CHECK = {
    "tool_id": "table.check",
    "trust_claim": "T1",
    "effect": "none",
    "executor": EXEC,
    "cost": {"latency": 200, "price": 0, "timeout": 60000},
    "input_example": {"table": BUILD["input_example"]["table"], "expect": "columns 零件 数量 单价 金额\nunique 零件\nnonempty *\ntotal 金额 sum=3741"},
    "signature": {
        "input_schema": {
            "type": "object", "additionalProperties": False, "oneOf": [{"required": ["table"]}, {"required": ["object"]}],
            "description": (
                "核对表格是否达到交付要求：要的列是否都在、顺序是否对，行数是否在范围内，主键有没有重复，必填的格子有没有空，"
                "数值是否在合理范围，合计是否等于给定值，是否按某一列排好序；" + CHECK_BUILTIN
                + CARD_K1_CHECK + CARD_S2_FAILED + "。" + CARD_S3_CHECKS + "。" + CARD_S5_UNMET),
            "properties": {
                "table": TABLE,
                "object": OBJECT,
                "expect": {"type": "string", "maxLength": 20000, "description": (
                    "expect：期望清单，一行一条（可省略，省略时只做内置核对）。列名用列标题或 key，含空格时加引号；每条都可以加 sheet=表名（行首行尾都行），也可单独一行写 sheet=表名、管到下一个这样的行；都不写时核对第一张表。"
                    "columns 列A 列B …（这些列都在）；order 列A 列B …（按此顺序）；rows min=N max=N（行数）；unique 列A [列B …]（合起来不重复）；"
                    "nonempty 列A … 或 nonempty *（没有空格子）；range 列 min=X max=Y（数值范围，百分比列写百分数）；"
                    "total 列 sum=V（或 avg= / min= / max= / count=，可加 tol=误差）；sorted 列 asc|desc（已排序）。"
                    + CHECK_EXPECT_ADD)},
            },
        },
        "output_schema": {
            "type": "object", "additionalProperties": False, "required": ["verdict", "covered", "checks", "table_sha256", "files"],
            # 2.9.0：根上写量出，verdict、failed、checks 下 verdict、na、where 继承；其余逐个覆盖成回显，assumptions 为推断。
            #   verdict 这一层不写来源：引擎认证（certify.ts）与发布门（MF-21）用 strict Ajv 编译 verify.predicate 指针处的子 schema，
            #   那两处还没登记 x-mengos-provenance，写在 /verdict 上会报 unknown keyword（长文线 2026-12-17 告知）
            PROV: MEASURED,
            "description": CARD_S5_UNMET,      # 2.6.5 S5：每类要求的未满足部分怎么报
            "properties": {
                "verdict": {"enum": ["pass", "fail", "unknown"]},
                "covered": prov(ECHO, {"type": "boolean", "description": "verdict 为 unknown 时为 false（TL-22 覆盖范围外）"}),
                # 2.6.5（17 TL-4c、TL-21a 条目契约）：条目只留要求、位置、结论与适用性；reason、expected、actual、problems、message、
                #   self、tol、note 只进 check-report.json（files 里 role table.check.report）
                "checks": {"type": "array", "description": CARD_S3_CHECKS,
                           "items": {"type": "object", "required": ["line", "src", "kind", "verdict"], "additionalProperties": False, "properties": {
                    "line": prov(ECHO, {"type": "integer"}), "src": prov(ECHO, {"type": "string"}), "kind": prov(ECHO, {"type": "string"}),
                    "verdict": {"enum": ["pass", "fail", "unknown"]},
                    "where": prov(MEASURED, {"type": "array", "items": {"type": "string"}}),   # 2.9.1：显式量出并写担保（原继承根上）
                    # 2.6.0：按格核对（cell、text）的条目另带（mengosv2 17 TL-21a report.checks 契约）——牵涉的格、恒真、读出量、作者提示
                    "hint": prov(ECHO, {"type": "string"}), "restates": prov(ECHO, {"type": "boolean"}),
                    # 2.6.2（17 TL-21a 条目契约加可选 na）：被核的对象没有数据行，这条这次不适用；verdict 照常给
                    "na": prov(MEASURED, {"type": "boolean"}),   # 2.9.1：显式量出并写担保（原继承根上）
                    # 2.11.0：表名带 *、行名带“…”的，实际对上了哪几张表、哪几行；一张都没对上是空数组，这条标 na
                    "matched": prov(MEASURED, {"type": "array", "maxItems": 200, "items": {"type": "string"}}),
                    "unchecked": prov(MEASURED, {"type": "array", "maxItems": 200, "items": {"type": "string"}}),
                    "cells": prov(ECHO, {"type": "object", "properties": {"target": POS, "reads": {"type": "array", "items": POS}}}),
                    "inputs": prov(ECHO, {"type": "array", "items": POS})}}},
                "table_sha256": prov(ECHO, SHA),
                "summary": prov(ECHO, {"type": "string", "description": "一句话：几条核对项未满足、共几处，核不了、这次不适用的各几条；或适用的核对项都已满足"}),
                "assumptions": prov(INFERRED, {"type": "array", "items": {"type": "string"}}),
                # 2.5.3 起：逐条未过项（一句一条，进引擎的残差；mengosv2 17 TL-21a report.pointer）
                "failed": prov(MEASURED, {"type": "array", "items": {"type": "string"}, "description": CARD_S2_FAILED}),   # 2.9.1：显式量出并写担保
                # 2.11.1：空着、而理由列已照核对要求写明原因的格；引擎再看那一行是不是填表回执带来的，是的才不退回；不给模型看
                "blank_reasoned": prov(ECHO, {"type": "array", "items": {"type": "object", "required": ["row", "cell", "reason"], "properties": {k: {"type": "string"} for k in ("row", "cell", "reason", "unfilled")}},
                                               "x-mengos-blank-reasoned": {"at": "row", "cell": "cell", "why": "reason", "line": "unfilled"}, "x-mengos-engine-only": True}),
                "files": prov(ECHO, FILES),   # path、role 等回显；bytes、sha256 在 FILES 里另标量出
            },
        },
    },
    "capability": {
        "ops": ["check"],
        "in_types": ["table"],
        "out_types": ["verdict"],
        "constraints": {"three_valued": True, "max_expect_lines": 300,
                        "kinds": ["columns", "order", "rows", "unique", "nonempty", "range", "total", "sorted", "match", "sum_equal", "optional", "sheets", "result",
                                  "filled", "numbered", "oneof", "row", "sheet_order", "cell", "text"],
                        "sheet_scope": ["表名或 id", "id 的开头加 *", "*"],
                        "latency_note": "约 0.1 s"},
        "examples": [
            {"input": "核对物料清单的金额合计是不是 128,600 元", "output": "total 金额 sum=128600 → pass"},
            {"input": "检查员工表的工号有没有重复", "output": "unique 工号 → fail：员工!A7 与前面的行重复"},
            {"input": "排班表每天三个班都要有人", "output": "nonempty 早班 中班 晚班 → pass"},
            {"input": "报价单里还有没有没填的格子和“待补”", "output": "nonempty * 与内置占位核对 → 列出单元格位置"},
        ],
        "non_goals": ["不判断数据本身是否属实（例如价格对不对）", "不改表，只报告"],
    },
    "review_coverage": {"by_predicate": ["table_meets_spec"]},
    # 2.5.3 起：核验接入声明（mengosv2 17 TL-21a、15 MF-1k）——核对项占位 {"$checks": true} 由 PLAN 换成选中规范包的核对项；
    # 2.6.0：report 指明逐条未过项（/failed）与逐条核验结果（/checks）的位置，引擎只按这两个位置取
    # 2.6.5（17 TL-21a report.na）：条目里 na 的位置（相对条目的指针）
    "verify": {"for": ["table"], "input": {"table": {"$best": "/table"}, "expect": {"$checks": True}},
               "predicate": {"pointer": "/verdict", "op": "equals", "value": "pass"},
               "report": {"pointer": "/failed", "checks": "/checks", "na": "/na"}},
}

EXPORT = {
    "tool_id": "table.export",
    "trust_claim": "T1",
    "effect": "none",
    "executor": EXEC,
    "cost": {"latency": 300, "price": 0, "timeout": 60000},
    "input_example": {"table": {"title": "季度销量", "columns": ["地区", "一季度", "二季度"], "rows": [["华东", 120, 135], ["华南", 98, 110]]},
                      "formats": ["xlsx", "csv"]},
    "signature": {
        "input_schema": {
            "type": "object", "additionalProperties": False, "oneOf": [{"required": ["table"]}, {"required": ["object"]}],
            "description": (
                "把表格交成需要的文件：Excel（可直接编辑，带表头、筛选、数字格式与能重算的公式）、"
                "CSV（每张表一个文件，UTF-8，Excel 直接打开不乱码）、Markdown 原文，以及可以再次编辑的表模型。"),
            "properties": {
                "table": TABLE,
                "object": OBJECT,
                "name": NAME,
                "formats": {"type": "array", "minItems": 1, "uniqueItems": True, "items": {"enum": EXPORT_FORMATS},
                            "description": "xlsx（Excel）、csv、md（Markdown）、json（表模型）中的一个或多个；也可写单个 format。"},
                "format": {"enum": EXPORT_FORMATS},
            },
        },
        "output_schema": {
            # 2.6.5（17 TL-4c）：去掉 warnings（全文进 <名>.diagnostics.json）
            "type": "object", "additionalProperties": False, "required": ["table_sha256", "name", "files"],
            PROV: ECHO,   # 2.9.0：name、table_sha256 为回显；files 下 bytes、sha256 为量出（见 FILES）
            "properties": {"table_sha256": SHA, "name": {"type": "string"}, "files": FILES,
                           "notices": prov(ECHO, {"type": "array", "items": {"type": "string"}, "description": CARD_NOTICES_EXPORT})},
        },
    },
    "capability": {
        "ops": ["convert"],
        "in_types": ["table"],
        "out_types": ["table_file"],
        "constraints": {"formats": EXPORT_FORMATS, "deterministic_files": True, "max_file_mb": 64,
                        "csv": "UTF-8 带 BOM、CRLF；每张表一个文件；不含合计行；数值不加千分位，百分比写百分数",
                        "latency_note": "约 0.1–1 s，视行数"},
        "examples": [
            {"input": "把报价表导出成 Excel", "output": "formats [xlsx]"},
            {"input": "要一份 CSV 导进 ERP", "output": "formats [csv]"},
            {"input": "给我 Markdown 版本贴进文档", "output": "formats [md]"},
        ],
        "non_goals": ["不交 PDF、WPS、ODS 格式", "不读入已有的 Excel 文件"],
    },
}

# ═══ 2.10.0 table.fill（方案第三十二节、第三十五节第六条）。卡上与参数说明是新字，待设计线审、负责人逐字签 ═══
CARD_FILL = ("域包带了出表清单时用：照清单把整本表的各行填好。每一格按清单写的填法取读数、算数、查记录、拼字；填不出的留空并写原因，不猜。"
             "本工具只交填好的行，不出成品：接着调 table.build，表的编号、名字、caption、banner、列照回执 sheets 里的写，有 extra 的把里面的键也写在表上；"
             "一张表有 parts 的，rows 照次序写每一段的引用，例如 [{\"$ref\": \"回执id#/sheets/1/parts/0\"}, {\"$ref\": \"回执id#/sheets/1/parts/1\"}]；"
             "没有行的，rows 整个写一条 {\"$ref\": \"回执id#/sheets/1/empty\"}；写着 source 的，rows 整个引用那块材料原来的回执。填好的行不逐格抄写，也不改。"
             "也可以整本交过去：table 只写 filled，值是一条引用 {\"$ref\": \"回执id#/book\"}，各张表都照填表结果出，不用再写。")
CARD_FILL_SOURCES = ("清单要的几份材料，每份写 {name, block}：name 照清单里的名字，block 是一条整块引用，指到那张回执里的一整块。"
                     "回执里已经分成几段的，每段写一条，name 相同，照原来的次序。清单要的每一份都要给，这次没有的写进 without。")
CARD_FILL_WITHOUT = "清单要而这次没有的材料：图上没有这类内容，或者没有查过。只写名字；写在这里的按“没有”填，不写又不给的不收。"
CARD_FILL_GIVEN = "清单要的、任务原话里给的几个值，每个写 {name, value}，照原样写；清单要一串记录的，value 写成数组，一条记录一个对象，栏名照清单，次序照原话。清单要的每一个都要写，任务没有说的 value 写 null。"
PKG_IN = "x-mengos-package-input"
REF = "x-mengos-ref"              # 回执的这个位置可以被引用；没标的，引擎不让引
WITNESS = "x-mengos-witness"      # 标记名与节点 4 线对过（2026-12-22），待设计线定
DERIVED_ROWS = "x-mengos-derived-rows"   # 2.11.0：每一行每一格由哪几处入参算出，看 origins（节点 4 线定的名字，待设计线定）
SAME = "x-mengos-witness-same"    # 2.11.4：交给 table.build 时要照回执原样写的一栏；引擎的见证拿它比（标记名待设计线定）
STRS = {"type": "array", "items": {"type": "string"}}


def _obj(props, required=None, **kw):
    return {"type": "object", "additionalProperties": False, "required": required or list(props), "properties": props, **kw}


FILL_FILES = {**FILES, "items": {**FILES["items"], "properties": {
    **FILES["items"]["properties"], "format": {"enum": ["json"]}, "role": {"enum": ["table.fill.report"]}}}}
FILL = {
    "tool_id": "table.fill",
    "trust_claim": "T1",
    "effect": "none",
    "executor": EXEC,
    "cost": {"latency": 300, "price": 0, "timeout": 60000},
    "input_example": {"sources": [{"name": "读数", "block": {"$ref": "回执id#/readings/rows"}}],
                      "given": [{"name": "项目编号", "value": "A-001"}]},      # 认证另用 samples/fill/example.json（清单 certification_material.example_inputs）
    "signature": {
        "input_schema": {
            "type": "object", "additionalProperties": False, "required": ["sources"],
            "description": CARD_FILL,
            "properties": {
                "plan": {"type": "object", PKG_IN: True},
                "package": {"type": "string", "minLength": 1, PKG_IN: True},
                "version": {"type": "string", "minLength": 1, PKG_IN: True},
                "sources": {"type": "array", "maxItems": 50, "description": CARD_FILL_SOURCES, "items": _obj({
                    "name": {"type": "string", "minLength": 1},
                    "block": {"type": ["array", "object"], "x-mengos-data": True, "x-mengos-ref-only": True}})},
                "without": {"type": "array", "maxItems": 50, "uniqueItems": True, "description": CARD_FILL_WITHOUT, "items": {"type": "string", "minLength": 1}},
                "given": {"type": "array", "maxItems": 50, "description": CARD_FILL_GIVEN, "items": _obj({
                    "name": {"type": "string", "minLength": 1},
                    "value": {"type": ["string", "number", "array", "null"], "x-mengos-data": True}})},
            },
        },
        "output_schema": _obj({
            "plan": _obj({"package": {"type": "string"}, "version": {"type": "string"}, "sha256": SHA}),
            "title": {"type": "string"},
            "notice": {"type": "string", SAME: True},      # 2.11.8：引擎照它放进出表的 table.notice，模型不用写
            "sheets": {"type": "array", "items": _obj({
                # 2.11.0：表名、表头那句可以引用（标法与节点 4 线对过，2026-12-22）
                "id": {"type": "string"}, "name": {"type": "string", REF: True}, "columns": {"type": "array", "items": {"type": "object"}, SAME: True},
                "caption": {"type": "string", REF: True}, "banner": {"type": "string", REF: True, SAME: True}, "extra": {"type": "object"}, "closed": {"type": "boolean"}, "source": {"type": "string"}, "rows": prov(MEASURED, {"type": "integer"}),
                # 填好的行：每个数由材料里的数和清单里的定值照清单算出；材料有一处没证的，跟着降级
                "parts": prov(MEASURED, {"type": "array", "items": {"type": "array", "items": {"type": "object"}}, REF: True, DERIVED_ROWS: {"list": "/origins", "at": "at", "from": "from", "absent": "absent", "assumed": "assumed"}}, derived_from="/sources"),
                "empty": {"type": "array", "maxItems": 0, REF: True}}, ["id", "name", "columns"])},
            # 2.11.15：整本，交 table.build 时只引这一处。里面的位置去掉开头的 under 就是 sheets 里的位置，来处照 origins 查；不给模型看
            "book": {"type": "object", REF: True, "x-mengos-engine-only": True, "properties": {
                "pictures": {"type": "array", "items": _obj({"id": {"type": "string"}, "file": {"type": "object"}, "caption": {"type": "string"}}, ["id", "file"])},
                "sheets": {"type": "array", "items": {"type": "object", "properties": {
                    "parts": prov(MEASURED, {"type": "array", "items": {"type": "array", "items": {"type": "object"}},
                                             DERIVED_ROWS: {"list": "/origins", "at": "at", "from": "from", "absent": "absent", "assumed": "assumed", "under": "/book",
                                                            "claims": {"list": "/claims", "at": "at", "level": "level"}}}, derived_from="/sources")}}}}},
            "stats": prov(MEASURED, {"type": "object", "additionalProperties": {"type": "integer"}, REF: True}),
            "tally": prov(MEASURED, {"type": "array", REF: True, "items": _obj({
                "table": {"type": "string"}, "column": {"type": "string"}, "rows": {"type": "integer"}, "filled": {"type": "integer"}, "blank": {"type": "integer"}})}),
            "blanks": prov(MISSING, {"type": "array", "items": {"type": "object"}, REF: True}),
            "roots_why": prov(MISSING, {"type": "array", "items": {"type": "object"}, REF: True}),
            "witness": {"type": "array", WITNESS: {"item": "item", "at": "at", "filled": "filled", "blank": "blank", "clause": "clause"},
                        "items": _obj({"item": {"type": "string"}, "clause": STRS, "at": STRS, "filled": STRS, "blank": STRS})},
            "origins": {"type": "array", "items": _obj({"at": STRS, "from": STRS, "absent": STRS, "checked": STRS, "assumed": STRS}, ["at", "from"])},
            # 2.11.16：有字的格自称是读出来的、推出来的，还是没有说；配不配得上由引擎顺着 origins 查
            "claims": {"type": "array", "x-mengos-engine-only": True, "items": _obj({"level": {"enum": ["proved", "inferred", "unsaid"]}, "at": STRS})},
            "not_applied": {"type": "array", WITNESS: {"item": "item", "why": "why", "clause": "clause"},
                            "items": _obj({"item": {"type": "string"}, "clause": STRS, "why": {"enum": ["when", "unknown", "none"]}})},
            "unused": prov(MEASURED, {"type": "array", REF: True, "items": _obj({"source": {"type": "string"}, "items": STRS})}),
            # 没写出来的备注：哪一行、出自哪几条、缺哪一处；都写出来了就没有这一栏
            "unsaid": prov(MISSING, {"type": "array", "items": _obj({"row": {"type": "string"}, "clause": STRS, "lacks": {"type": "string"}}), REF: True}),
            # 点了名、照清单这一次没有出的行：哪一处点的、哪个编号、哪一行、为什么没有出；没有就没有这一栏
            "rows_away": prov(MISSING, {"type": "array", "items": _obj({"at": {"type": "string"}, "id": {"type": "string"}, "row": {"type": "string"}, "why": {"enum": ["when", "unknown"]}}), REF: True}),
            "files": FILL_FILES,
        }, ["plan", "title", "notice", "sheets", "stats", "tally", "blanks", "roots_why", "witness", "origins", "claims", "not_applied", "unused", "book", "files"], **{PROV: ECHO}),
    },
    "capability": {
        "ops": ["generate"],
        "in_types": ["table_plan"],
        "out_types": ["table_plan"],
        "constraints": {"plan_format": 2, "max_items_per_part": 100, "deterministic": True, "latency_note": "几百格约 0.1–0.3 s"},
        "examples": [
            {"input": "照域包的出表清单，用这张图的读数把总清单填好", "output": "sources 里引用读数那一块 → 填好的各行，再交 table.build"},
            {"input": "图上改了两处尺寸，重新出一遍材料单", "output": "重新取数以后，sources 引用新的那张回执，整本重填"},
            {"input": "清单要项目编号，任务里写了 A-001", "output": "given 写 {name: 项目编号, value: A-001}"},
        ],
        "non_goals": ["没有出表清单的任务不用本工具", "不出成品文件", "不改清单，也不补清单里没有写的行"],
    },
}

for _u in (BUILD, CHECK, EXPORT):
    _u["attachment_file"] = PICTURE_INTAKE

REG = {
    "family": "table",
    "family_version": "2.3.0",
    "lock_hash": "",
    "note": ("字段严格按 kernel-spec 17 章 TL-6；族名在顶层 family，由引擎下发到各件。cost 的 latency 与 timeout 单位为毫秒，price 为每次调用的平台计价单位。"
             "选择金样（TL-12 ⑥）是认证材料，在 selection_cases.json。类型由本包的 mengos-package.json 声明、经安装器入册（TL-25）；verdict 为平台类型。"
             "文件产出按 TL-9a：结果对象顶层的 files。本包按安装包交付，仓库现行结构如需额外字段，报工具侧补入，施工方不改包内文件。"),
    "units": [BUILD, CHECK, EXPORT, FILL],
}

if __name__ == "__main__":
    p = ROOT / "registration.json"
    old = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    if old:
        REG["lock_hash"] = old.get("lock_hash", "")
        for u, o in zip(REG["units"], old.get("units", [])):
            if o.get("tool_id") == u["tool_id"]:
                u["version"] = o.get("version", "")
    for u in REG["units"]:
        u.setdefault("version", "")
    p.write_text(json.dumps(REG, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("registration.json", len(REG["units"]), "units")
