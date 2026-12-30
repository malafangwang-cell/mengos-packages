"""生成 registration.json（只在改登记内容时运行；version 由 lock.py 写入）。"""
import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENTRY = "cad_tool.py"   # 相对包目录（TL-25）；命令为 ⟨包环境的 python⟩ ⟨包目录⟩/cad_tool.py
PLAN_DOMAIN = (
    "plan：零件计划，一行一个操作，# 之后不读。单位 mm；x 向右、y 向后、z 向上。至多 300 行，每行至多 400 字符，至多 400 个特征，单个尺寸 0.01–10000 mm。\n"
    "行：操作 参数…；行首可以加“名字:”给这一步起名。参数为位置参数或 键=值。值为数、表达式（+ - * / %、括号、pi、let 变量，以及函数 sin cos tan（参数按度）、asin acos atan atan2（结果按度）、sqrt abs min max）、括号元组 (a,b,…) 或单词。"
    "名字由字母、数字、下划线组成，是特征的句柄，倒角、阵列、镜像、核对都按名字引用。\n"
    "声明：units mm；material 牌号（6061-T6、7075、Q235、45、304、316、TC4、HT200、HT250、QT450、ABS、PLA、PETG 等，用于算质量）；let 变量 = 表达式，一行可以写几个，用逗号隔开，例如 let L = 424, W = 174。\n"
    "下文各操作里，“可加”后面列的参数可以不写。\n"
    "实体。单独一行为加料；写在 add 后面为并上，写在 cut 后面为减去；add、cut 后面也可以写前面已建实体的名字，例如 inner: cylinder d=30 h=16 之后写 cut inner：\n"
    "· box L W H，可加 at=(x,y,z)，at 为最小角点；\n"
    "· cylinder d= h=，可加 axis=x|y|z、at=(x,y,z)，at 为底面圆心；cone d1= h=，可加 d2=（缺省 0）、axis=、at=；sphere d=，可加 at=，at 为球心；\n"
    "· prism (u,v) (u,v) (u,v) … h=，可加 plane=xy|xz|yz、off=、twist=度、smooth、at=(x,y,z)：平面轮廓拉伸。xy 的点为 (x,y)，沿 +z；"
    "xz 的点为 (x,z)，沿 +y；yz 的点为 (y,z)，沿 +x；off 为起始平面的坐标。点写成 (u,v,r) 时该顶点倒圆，半径 r；只写 (u,v) 的顶点保持尖角。"
    "smooth 为过各点的光滑闭合曲线。twist 为拉伸过程中绕平面原点转过的角度；at 为把整个实体平移到的位置；\n"
    "· polygon n= d=|s= h=，可加 plane=xy|xz|yz、off=、at=(u,v)|(x,y,z)、angle=、r=：正 n 边形拉伸。d 为外接圆直径（过各顶点），s 为对边距，二者给一个；at=(u,v) 为中心，at=(x,y,z) 为底面中心；plane、off 与拉伸方向同 prism；angle 为第一个顶点从 u 轴转过的角度，缺省时第一个顶点在 +u 上；r 给各顶点倒圆；\n"
    "· revolve (r,z) (r,z) …，可加 angle=（缺省 360）、axis=（缺省 z）、at=：r ≥ 0 的轮廓绕轴回转，点可写 (r,z,圆角半径)，at 为轴上的原点；\n"
    "· sweep d= (x,y,z) (x,y,z) …，可加 r=、id=：圆截面沿折线路径扫掠，r 为各拐角的弯曲半径，给 id（内径）为管；\n"
    "· helix d= pitch= h= wire=，可加 axis=、at=、hand=right|left：螺旋弹簧，d 为中径，wire 为线径，at 为底面中心；\n"
    "· gear m= z= width=，可加 alpha=（缺省 20）、bore=、at=：直齿渐开线齿轮，以 at 为中心、从 at 向 +z。\n"
    "加工，从零件的外表面向里：\n"
    "· hole d= through|depth=，可加 at=center|(u,v)、from=top|bottom|front|back|left|right、cbore=(直径,深)、csk=(直径,角度)；\n"
    "· hole d= at=(x,y,z) dir=(dx,dy,dz) through|depth=，可加 cbore=、csk=：任意方向的孔。dir 为钻入方向，通孔的 dir 也可以写成 axis=x|y|z，at 为孔轴上的一点，不写 from；入口落在沿 dir 碰到的第一个材料表面，depth 从入口处的轴上量起；\n"
    "· pocket rect w= l=，可加 r=、angle=；或 pocket circle d=；两种都要写 at= from= through|depth=，矩形的 w 沿 u、l 沿 v；\n"
    "· slot w= l= at= from= through|depth=，可加 angle=：长圆槽，l 为总长，沿 u；\n"
    "· at 为孔、型腔、槽的中心；(u,v) 的取法：top/bottom 为 (x,y)，front/back 为 (x,z)，left/right 为 (y,z)，写成点 (x,y,z) 时取其中这两个坐标；angle 为从 u 向 v 转的角度；"
    "入口落在沿 from 方向在 at 处碰到的第一个材料表面，depth 从入口量起。\n"
    "修饰：fillet r=、chamfer c=，可加 edges=，edges 取 all、vertical、面名（top 等）或特征名；edges 后面还可以写一个或几个点 (x,y,z)，这时只倒 edges 选出的边里离各点最近的那一条，点要落在边上：直边取棱的中点最稳妥，圆孔口取孔口圆上的一点，不取圆心；按 all、vertical 或面名倒角时，个别边旁的面太窄容不下，跳过这几条边并给告警；shell t=，可加 open=top|…|none，向内抽壳。\n"
    "复制已命名的加料或去料特征：pattern 名字 linear n= dx=，可加 dy=、dz=；pattern 名字 circular n= center=(u,v)，可加 angle=（缺省 360）、axis=x|y|z，绕过 center 的轴转：去料特征的轴为它的加工方向，center 的取法同 at；加料特征与按 dir= 打的孔，轴为 z，center 为 (x,y)；写 axis= 时绕该坐标轴，center 为另两个坐标（axis=x 为 (y,z)，axis=y 为 (x,z)）；"
    "pattern 名字 grid n= m= 加两个方向的间距（如 dx= dy=），共 n×m 个；mirror 名字 plane=yz|xz|xy，可加 off=。\n"
    "数只写数：直径写 d=25（写成 d=Φ25 也认），角度写 angle=38（写成 38° 也认），长度一律毫米（12mm 也认）；乘号 × 按 * 读，所以三个尺寸要用空格分开（box 80 50 20，不写 80×50×20）；公差不写进计划。\n"
    "不执行代码，只认上述语法；出错时按行号报错并给提示。"
)
# ---- cad.build 贡献型声明（2.5.0）----
# 只有 cad.build 声明 x-mengos-base 与 plan 的 x-mengos-merge；cad.check / cad.export 的 schema 不动。
# 行名正则恰一个捕获组、匹配包含冒号：与计划解析器认的行名一致（字母、下划线、汉字开头，后接字母数字下划线汉字与点），
# 全角冒号解析前会转成半角，这里一并认。
LINE_NAME = "^\\s*([A-Za-z_\\u4e00-\\u9fff][A-Za-z0-9_\\u4e00-\\u9fff.]*)\\s*[:：]"
# base 说明（r4 R 已裁、S2 签）：共有句两件逐字相同（TD-10），各件再单列一句
BASE_SHARED = "上一版产物的 id（输入材料里标 $best:true 的那条）；给出它时只写要改动的部分。"
BASE_DESC = BASE_SHARED + "计划按行名替换或追加。"
BASE_SLOT = {"type": "string", "x-mengos-base": True, "description": BASE_DESC}
BUILD_CONVENTION = (
    "\n分多次写：给 base 时，plan 只写要新增或要改的行，与上一版的计划按行合并。"
    "带名字的行（名字: 操作 …）与上一版同名时，整行替换并留在原来的位置；名字是新的，追加在末尾。"
    "不带名字的行（material、units、let、fillet、chamfer、pattern、mirror、shell，以及注释行、空行）一律追加在末尾，不会替换已有的行；"
    "追加的 let 只对其后的行生效。"
    "每个特征行（实体、add、cut、hole、pocket、slot、fillet、chamfer、shell、pattern、mirror）都要写名字："
    "没有名字的特征行会收到 unnamed_feature 告警，以后也不能单独改它。"
    "名字后面必须有操作，不要留只有名字的空行。注释行与空行可以写，但每次追加都会留在计划里。"
    "不给 base 时 plan 照常是完整的计划。"
)
FILE_ITEM = {
    "type": "object",
    "required": ["path", "format", "role", "media_type", "bytes", "sha256"],
    "additionalProperties": False,
    "properties": {
        "path": {"type": "string", "pattern": "^[A-Za-z0-9_\\-]+\\.(step|glb|stl|3mf|svg|dxf)$",
                 "description": "相对 workdir 的文件名"},
        "format": {"enum": ["step", "glb", "stl", "3mf", "svg", "dxf"]},
        "role": {"enum": ["model.exact", "model.view", "mesh.print", "drawing"]},
        "media_type": {"type": "string"},
        "bytes": {"type": "integer", "minimum": 1},
        "sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
    },
}
FORMATS = {"type": "array", "uniqueItems": True, "maxItems": 6,
           "items": {"enum": ["step", "glb", "stl", "3mf", "svg", "dxf"]}}
PLAN = {"type": "string", "minLength": 1, "maxLength": 20000}
NAME = {"type": "string", "pattern": "^[A-Za-z0-9_\\-]{1,64}$"}
VEC3 = {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3}
HOLE = {
    "type": "object",
    "required": ["d", "axis", "at", "center", "dir", "length", "through", "open_ends"],
    "properties": {
        "d": {"type": "number"}, "axis": {"type": ["string", "array"]}, "at": {"type": ["array", "null"]},
        "center": VEC3, "dir": VEC3, "length": {"type": "number"}, "through": {"type": "boolean"},
        "open_ends": {"type": "integer"}, "depth": {"type": "number"},
        "cbore": {"type": "object"}, "csk": {"type": "object"},
    },
}
MEASURE = {
    "type": "object",
    "required": ["bbox", "volume_mm3", "area_mm2", "center_of_mass", "solids", "faces", "edges", "valid",
                 "holes", "material", "density_g_cm3", "mass_g"],
    "properties": {
        "bbox": {"type": "object", "required": ["min", "max", "size"],
                 "properties": {"min": VEC3, "max": VEC3, "size": VEC3}},
        "volume_mm3": {"type": "number"}, "area_mm2": {"type": "number"}, "center_of_mass": VEC3,
        "solids": {"type": "integer"}, "faces": {"type": "integer"}, "edges": {"type": "integer"},
        "valid": {"type": "boolean"}, "holes": {"type": "array", "items": HOLE},
        "material": {"type": ["string", "null"]}, "density_g_cm3": {"type": ["number", "null"]},
        "mass_g": {"type": ["number", "null"]}, "watertight": {"type": "boolean"}, "triangles": {"type": "integer"},
    },
}
WARN = {"type": "array", "items": {"type": "object", "required": ["line", "message"],
                                   "properties": {"line": {"type": "integer"}, "message": {"type": "string"},
                                                  "code": {"enum": ["unnamed_feature"]}, "feature": {"type": "string"}}}}
# ---- 2.6.0 局部修改用的输出（只加字段；2.5.2 的五个字段照旧）----
FACE_DIGEST = {"type": "array", "description": "名下各面的 [曲面键, 面积 mm²]，按键排序，面积取 3 位小数",
               "items": {"type": "array", "prefixItems": [{"type": "string"}, {"type": "number"}], "minItems": 2, "maxItems": 2}}
SCOPE = {"enum": ["global", "local"], "description": "global：作用到整件（抽壳；按 all、vertical 或面名选边的圆角、倒角）；local：其余"}
WHY_NOT = {"enum": ["unnamed", "declaration", "no_faces", "comment"]}
FEATURES = {"type": "array", "items": {"type": "object",
            "required": ["id", "op", "line", "src", "faces", "selectable", "face_digest", "uncertain_faces", "attribution",
                         "refs", "referenced_by", "scope"],
            "properties": {"id": {"type": "string"}, "op": {"type": "string"}, "line": {"type": "integer"},
                           "src": {"type": "string"}, "faces": {"type": "integer"},
                           "selectable": {"type": "boolean"}, "why_not": WHY_NOT, "face_digest": FACE_DIGEST,
                           "uncertain_faces": {"type": "integer", "minimum": 0,
                                               "description": "名下键里含面积的面（非平面、非圆柱面）个数：这些面的归属不确定"},
                           "attribution": {"enum": ["certain", "uncertain"],
                                           "description": "名下面的归属是否认准：uncertain_faces 为 0 时 certain，否则 uncertain"},
                           "refs": {"type": "array", "items": {"type": "string"},
                                    "description": "本行显式引用的特征名（edges=名、pattern 名、mirror 名）；不含隐式依赖，只是下限"},
                           "referenced_by": {"type": "array", "items": {"type": "string"},
                                             "description": "显式引用本特征的行（refs 的反向）；只是下限"},
                           "scope": SCOPE,
                           "group": {"type": "object", "required": ["kind", "source", "instances"],
                                     "properties": {"kind": {"enum": ["pattern", "mirror"]}, "source": {"type": "string"},
                                                    "instances": {"type": "integer", "minimum": 2}}}}}}
LINES = {"type": "array", "description": "全行表：计划里每一行一项",
         "items": {"type": "object", "required": ["line", "kind", "selectable"],
                   "properties": {"line": {"type": "integer"}, "name": {"type": "string"}, "op": {"type": "string"},
                                  "kind": {"enum": ["feature", "declaration", "modifier", "copy", "comment"]},
                                  "feature_id": {"type": "string"}, "selectable": {"type": "boolean"},
                                  "why_not": WHY_NOT, "scope": SCOPE}}}
PART = {"type": "object", "required": ["material", "density", "mass"],
        "properties": {"material": {"type": ["string", "null"]}, "density": {"type": ["number", "null"]},
                       "mass": {"type": ["number", "null"]}}}
FEATURE_TABLE = {"type": "object", "required": ["features", "part"],
                 "properties": {"features": {"type": "array", "items": {"type": "object", "required": ["id", "src", "face_digest"]}},
                                "part": PART}}
# ---- 局部补丁的形状（2.6.0，K8）：服务端建“改零件”的 run 时按已装版本取来，填进 GEN 的 schema ----
PATCH_LINE = "^[ \\t]*[A-Za-z_\\u4e00-\\u9fff][A-Za-z0-9_\\u4e00-\\u9fff.]*[ \\t]*[:：][ \\t]*[^\\s#][^\\n\\r]*$"
LOCAL_PATCH = {
    "tool_id": "cad.build",
    "field": "plan",
    "schema": {"type": "object", "required": ["lines"], "additionalProperties": False,
               "properties": {"lines": {"type": "array", "minItems": 1, "maxItems": 300,
                                        "items": {"type": "string", "maxLength": 400, "pattern": PATCH_LINE}}}},
    "description": (
        "只改零件计划里选中的几行。lines 里每一项是一整行计划，写成“名字: 操作 参数…”，名字后面必须有操作。"
        "名字与原计划里某一行相同 ⟹ 整行替换那一行，位置不变；名字是新的 ⟹ 追加在计划末尾。"
        "只写要改或要新增的行，不要抄没改的行，不写注释行与空行；不能删行，也不能把新行插到中间。"
        "整行要写全：替换的行里没写的参数按缺省值算，不沿用原来那一行。"
        "行的写法与零件计划相同：一行一个操作，单位 mm，x 向右、y 向后、z 向上；数只写数（d=25、angle=38）。"
    ),
}
SHA = {"type": "string", "pattern": "^[0-9a-f]{64}$"}
EXECUTOR = {"kind": "process", "entry": ENTRY, "mode": "sync"}
NOT_TYPES = [
    {"ops": ["generate"], "required_type": "document", "expect_selected": False},
    {"ops": ["compute"], "required_type": "number", "expect_selected": False},
    {"ops": ["retrieve"], "required_type": "data_record", "expect_selected": False},
]

units = [
    {
        "tool_id": "cad.build",
        "trust_claim": "T1",
        "effect": "none",
        "executor": EXECUTOR,
        "cost": {"latency": "简单零件约 0.3 s；齿轮、多孔阵列约 1–3 s（含 STEP、GLB、三视图）", "price": 0, "timeout": 60000},
        "description": "做出可以加工或 3D 打印的三维零件：给出外形、体积、质量、孔位等测量值，以及精确模型（STEP）、网页可看的模型（GLB）和三视图（SVG）。",
        "input_domain": PLAN_DOMAIN + " formats 缺省为 step、glb、svg；formats 与 plan 并列写，不写进 plan；文件写入引擎给的 workdir。",
        "input_example": {
            "plan": "material 6061-T6\nbase: box 80 50 20\nh1: hole d=20 at=center from=top through\nc1: chamfer c=0.5 edges=h1",
            "name": "plate", "formats": ["step", "glb"]},
        "signature": {
            "input_schema": {"type": "object", "required": ["plan"], "additionalProperties": False,
                             "properties": {"plan": PLAN, "name": NAME, "formats": FORMATS}},
            "output_schema": {"type": "object", "additionalProperties": False,
                              "required": ["name", "plan_sha256", "measure", "features", "warnings", "files", "lines", "part"],
                              # 2.10.2：features、part 写明可引用（17 TL-30d），cad.compare 的 old、new 引它们
                              "properties": {"name": NAME, "plan_sha256": SHA, "measure": MEASURE,
                                             "features": dict(FEATURES, **{"x-mengos-ref": True}),
                                             "warnings": WARN, "files": {"type": "array", "items": FILE_ITEM},
                                             "lines": LINES, "part": dict(PART, **{"x-mengos-ref": True})}},
        },
        "capability": {
            "ops": ["generate"], "in_types": ["cad_plan"], "out_types": ["cad_part"],
            "constraints": {"units": "mm", "exact_geometry": True, "code_execution": False, "max_plan_lines": 300,
                            "max_features": 400, "max_size_mm": 10000, "deterministic_files": True},
            "examples": [
                {"input": "做一块 80×50×20 的 6061 铝板，中间打 Φ20 通孔，孔口倒角 0.5",
                 "output": "plan 四行 → STEP + GLB；体积 73700.845 mm³，质量 199.0 g，孔 d=20 通"},
                {"input": "法兰：Φ120×12 盘，Φ60×18 凸台，Φ30 中心孔，PCD90 上 6×Φ10 螺栓孔",
                 "output": "cylinder + cylinder + hole + hole + pattern circular n=6 → 7 个孔，质量 1254 g（Q235）"},
                {"input": "外径 120、宽 40 的 V 带轮，Φ25 轴孔",
                 "output": "revolve (12.5,0) (60,0) (60,10) (48,14) (48,16) (60,20) (60,40) (12.5,40) → 回转体"},
                {"input": "Φ12 圆棒弯成的 U 形拉手，腿距 100、高 40、弯曲半径 15",
                 "output": "sweep d=12 (0,0,46) (0,0,6) (100,0,6) (100,0,46) r=15"},
                {"input": "线径 2、中径 20、螺距 6、高 48 的压缩弹簧",
                 "output": "helix d=20 pitch=6 h=48 wire=2"},
            ],
            "non_goals": ["不做运动仿真", "不做有限元与强度校核", "不做自由曲面造型（放样、样条曲面）",
                          "不读入外部模型文件", "不执行代码", "不标注尺寸与公差（三视图只有图线、中心线与标题栏）"],
        },
        "selection_cases": [
            {"ops": ["generate"], "required_type": "cad_model", "expect_selected": True},
            {"ops": ["generate"], "required_type": "cad_part", "expect_selected": True},
        ] + NOT_TYPES,
    },
    {
        "tool_id": "cad.check",
        "trust_claim": "T1",
        "effect": "none",
        "executor": EXECUTOR,
        "cost": {"latency": "约 0.1–1 s（含建模）", "price": 0, "timeout": 60000},
        "description": "按期望清单逐条核对零件（外形、包络、体积、质量、质心、孔、特征、有效性、水密），每条 pass/fail/unknown，给总判定。",
        "input_domain": PLAN_DOMAIN + " expect：期望清单，一行一条，每类的写法："
                        "bbox 80 50 20 tol=0.05（外形尺寸）；fits 130 70 60（能放进这个包络，允许换方向）；"
                        "volume 73700 rtol=0.001（体积，数后可加 mm3 或 cm3）；area 21000 rtol=0.01（表面积，数后可加 mm2 或 cm2）；"
                        "mass 199 g rtol=0.01（质量，单位 g 或 kg；计划没写 material 时判 unknown）；"
                        "mass max=350 g（只给上限或下限，用 max= 或 min=，volume、area 同）；"
                        "com (40,25,10) tol=0.1（质心）；solids 1（实体个数）；valid（模型有效）；watertight（网格水密）；"
                        "holes 7（孔的总数）；holes 6 d=10（直径 10 的孔有 6 个，还可加 axis=z）；"
                        "hole d=10 axis=z at=(45,0) through（有这样一个孔；通孔写 through，盲孔写 blind，还可加 depth= cbore=(直径,深) csk=(直径,角度)）；"
                        "feature boss（计划里有名叫 boss 的特征，且它在零件上还有面）。",
        "input_example": {
            "plan": "material 6061-T6\nbase: box 80 50 20\nh1: hole d=20 at=center from=top through",
            "expect": "bbox 80 50 20\nholes 1 d=20\nhole d=20 axis=z at=(40,25) through\nmass 200 g rtol=0.01\nvalid"},
        "signature": {
            "input_schema": {"type": "object", "required": ["plan", "expect"], "additionalProperties": False,
                             "properties": {"plan": PLAN, "expect": {"type": "string", "minLength": 1, "maxLength": 20000}}},
            "output_schema": {"type": "object", "additionalProperties": False,
                              "required": ["verdict", "covered", "checks", "plan_sha256"],
                              "properties": {
                                  "verdict": {"enum": ["pass", "fail", "unknown"]},
                                  "covered": {"type": "boolean", "description": "verdict 为 unknown 时为 false（TL-22 覆盖范围外）"},
                                  "plan_sha256": SHA,
                                  "checks": {"type": "array", "items": {
                                      "type": "object", "required": ["line", "src", "kind", "verdict"],
                                      "properties": {"line": {"type": "integer"}, "src": {"type": "string"},
                                                     "kind": {"type": "string"},
                                                     "verdict": {"enum": ["pass", "fail", "unknown"]},
                                                     "expected": {}, "actual": {}, "tol": {}, "reason": {"type": "string"},
                                                     "note": {"type": "string"}}}}}},
        },
        "capability": {
            "ops": ["check"], "in_types": ["cad_plan", "cad_spec"], "out_types": ["verdict"],
            "constraints": {"three_valued": True, "max_checks": 200, "default_tol_mm": 0.01, "default_rtol": 0.001,
                            "kinds": ["bbox", "fits", "volume", "area", "mass", "com", "solids", "valid", "watertight",
                                      "holes", "hole", "feature"]},
            "examples": [
                {"input": "核对这块板是不是 80×50×20、中间有一个 Φ20 通孔",
                 "output": "expect: bbox 80 50 20 / hole d=20 through → pass"},
                {"input": "法兰的螺栓孔应当是 8 个",
                 "output": "expect: holes 8 d=10 → fail（实际 6）"},
                {"input": "这个零件能不能放进 220×220×250 的打印机",
                 "output": "expect: fits 220 220 250 → pass"},
                {"input": "支架质量不超过 0.35 kg（计划没写材料）",
                 "output": "expect: mass 350 g → unknown（缺材料，covered=false）"},
            ],
            "non_goals": ["不核对壁厚、拔模角、可加工性", "不核对公差配合", "不改计划，只报告"],
        },
        "review_coverage": {"by_predicate": ["cad_model_meets_spec"]},
        "verify": {   # 2.7.1：核验接入声明（17 TL-21a），照 mengosv2《逐字稿-零件建模四条约束与cad.check核验接入-2026-11-21》§三原文
            "for": ["cad_part"],
            "input": {
                "plan": {"$best": "/plan"},
                "expect": "solids 1\nvalid"
            },
            "predicate": {"pointer": "/verdict", "op": "equals", "value": "pass"}
        },
        "selection_cases": [
            {"ops": ["check"], "required_type": "verdict", "expect_selected": True},
        ] + NOT_TYPES,
    },
    {
        "tool_id": "cad.export",
        "trust_claim": "T1",
        "effect": "none",
        "executor": EXECUTOR,
        "cost": {"latency": "约 0.1–2 s，视格式与零件复杂度", "price": 0, "timeout": 60000},
        "description": "把零件交成需要的文件：给加工厂的精确模型（STEP）、3D 打印用的网格（STL、3MF）、网页查看用的模型（GLB）、三视图图纸（SVG、DXF，第一角画法）。",
        "input_domain": PLAN_DOMAIN + " object：要导出的三维模型（cad_model）；也可以直接给建模计划 plan，二选一。"
                        " formats：step、glb、stl、3mf、svg、dxf 中的一个或多个；也可写单个 format。文件写入引擎给的 workdir。",
        "input_example": {"plan": "base: box 80 50 20\nh1: hole d=20 at=center from=top through",
                          "name": "plate", "formats": ["stl", "dxf"]},
        "signature": {
            "input_schema": {"type": "object", "additionalProperties": False,
                             "oneOf": [{"required": ["plan"]}, {"required": ["object"]}],
                             "properties": {"plan": PLAN, "object": {"type": "object"}, "name": NAME,
                                            "formats": dict(FORMATS, minItems=1),
                                            "format": {"enum": ["step", "glb", "stl", "3mf", "svg", "dxf"]}}},
            "output_schema": {"type": "object", "additionalProperties": False,
                              "required": ["name", "plan_sha256", "files"],
                              "properties": {"name": NAME, "plan_sha256": SHA,
                                             "files": {"type": "array", "items": FILE_ITEM}}},
        },
        "capability": {
            "ops": ["convert"], "in_types": [], "in_any": ["cad_plan", "cad_model", "cad_part"], "out_types": ["cad_file"],
            "constraints": {"formats": ["step", "glb", "stl", "3mf", "svg", "dxf"], "deterministic_files": True,
                            "drawing_projection": "first_angle", "max_file_mb": 64},
            "examples": [
                {"input": "把支架导出成 STL 给 3D 打印", "output": "formats [stl] → bracket.stl"},
                {"input": "给加工厂发 STEP 和 DXF 三视图", "output": "formats [step, dxf]"},
                {"input": "要一个能在网页里转着看的模型", "output": "formats [glb]"},
            ],
            "non_goals": ["不导出 DWG、IGES、Parasolid", "不做格式间的反向转换（不读入文件）"],
        },
        "selection_cases": [
            {"ops": ["convert"], "required_type": "cad_file", "expect_selected": True},
        ] + NOT_TYPES,
    },
    {
        "tool_id": "cad.compare",
        "trust_claim": "T1",
        "effect": "none",
        "executor": EXECUTOR,
        "cost": {"latency": "约 0.05 s，不建模", "price": 0, "timeout": 60000},
        "description": "比较同一零件改前、改后的两份特征表，说出哪些特征的计划行改了、哪些跟着变了、哪些只是被邻居切大切小，"
                       "零件的材料、密度、质量有没有变，以及改了的行逐个参数的前后值。不建模，只读特征表。",
        "input_domain": "old、new：改前、改后的特征表，即两次建模各自的产出（含 features 与 part），特征按名字对应。",
        "input_example": {
            "old": {"features": [{"id": "boss", "src": "boss: cylinder d=60 h=18 at=(0,0,12)",
                                  "face_digest": [["C|0.0|0.0|1.0|0.0|0.0|0.0|30.0", 3392.92]]}],
                    "part": {"material": "Q235", "density": 7.85, "mass": 1254}},
            "new": {"features": [{"id": "boss", "src": "boss: cylinder d=70 h=18 at=(0,0,12)",
                                  "face_digest": [["C|0.0|0.0|1.0|0.0|0.0|0.0|35.0", 3958.41]]}],
                    "part": {"material": "Q235", "density": 7.85, "mass": 1395}}},
        "signature": {
            "input_schema": {"type": "object", "required": ["old", "new"], "additionalProperties": False,
                             "properties": {"old": FEATURE_TABLE, "new": FEATURE_TABLE}},
            "output_schema": {"type": "object", "additionalProperties": False,
                              "required": ["changed", "followed", "trimmed", "added", "removed", "part_changed", "param_diffs"],
                              "properties": {
                                  "changed": {"type": "array", "items": {"type": "string"},
                                              "description": "计划行变了的特征（只看代码部分，注释与空白不算）"},
                                  "followed": {"type": "array", "items": {"type": "string"},
                                               "description": "计划行没变、名下曲面变了的特征（跟着变）"},
                                  "trimmed": {"type": "array", "items": {"type": "string"},
                                              "description": "计划行没变、曲面没变、只有面积变了的特征（被邻居切大切小）"},
                                  "added": {"type": "array", "items": {"type": "string"}},
                                  "removed": {"type": "array", "items": {"type": "string"}},
                                  "part_changed": {"type": "array", "items": {"enum": ["material", "density", "mass"]},
                                                   "description": "变了的零件级属性。质量随几何变化是常事，只在密度变了或有无质量变了时列出"},
                                  "param_diffs": {"type": "array", "items": {
                                      "type": "object", "required": ["name", "param", "before", "after"],
                                      "properties": {"name": {"type": "string"}, "param": {"type": "string"},
                                                     "before": {"type": ["string", "null"]}, "after": {"type": ["string", "null"]}}},
                                      "description": "改了的行逐个参数的前后值，原样取自计划行（如 d 60→70）；位置参数记为 arg1、arg2…"}}},
        },
        "capability": {
            "ops": ["check"], "in_types": ["cad_feature_table"], "out_types": ["cad_diff"],
            "constraints": {"geometry": False, "rebuild": False, "match_by": "feature_name"},
            "examples": [
                {"input": "法兰凸台直径 60 改 70 前后的两份特征表",
                 "output": "changed [boss]，followed [fl]，trimmed [plate]，param_diffs boss d 60→70"},
                {"input": "螺栓孔 b1 直径 10 改 12 前后的两份特征表",
                 "output": "changed [b1]，followed [ring]（阵列跟着源孔走），trimmed [plate]"},
                {"input": "材料 Q235 改 7075 前后的两份特征表",
                 "output": "changed []，part_changed [material, density, mass]"},
            ],
            "non_goals": ["不建模、不读几何文件", "不判断改动是否越出选区，只报事实", "不比较两个不同零件"],
        },
        "selection_cases": [
            {"ops": ["check"], "required_type": "cad_diff", "expect_selected": True},
        ] + NOT_TYPES,
    },
]

# ---- 收成严格的 TL-6 形状（检查点 E 之后，2026-10-02 晚）----
# · 一句话用途写进 input_schema.description；入参写法写进各属性的 description；
# · cost 全为数值：latency、timeout 单位毫秒，price 为每次调用的平台计价单位；人读的说明进 constraints.latency_note；
# · 选择金样是认证材料（TL-12 ⑥），单独写 selection_cases.json，每件应选与不应选各 3 条。
LATENCY = {"cad.build": (1500, "简单零件约 0.3 s；齿轮、多孔阵列约 1–3 s；扫掠、螺旋约 3–15 s（含 STEP、GLB、三视图）"),
           "cad.check": (800, "约 0.1–1 s（含建模）"),
           "cad.export": (2000, "约 0.1–2 s，视格式与零件复杂度"),
           "cad.compare": (50, "约 0.05 s，不建模")}
SELECTION = {
    "cad.build": [("画一个 80×50×20 的铝底座，中间打 Φ20 通孔", ["generate"], "cad_model", True),
                  ("做一个 m=2、z=30 的直齿轮模型", ["generate"], "cad_part", True),
                  ("设计一个能 3D 打印的 L 形支架", ["generate"], "cad_model", True),
                  ("写一份项目周报", ["generate"], "document", False),
                  ("求 2^10 + 3^5 的精确值", ["compute"], "number", False),
                  ("核对这个零件外形是不是 80×50×20", ["check"], "verdict", False)],
    "cad.check": [("核对这个零件外形是不是 80×50×20", ["check"], "verdict", True),
                  ("检查法兰的螺栓孔是不是 6 个 Φ10", ["check"], "verdict", True),
                  ("这个零件能不能放进 220×220×250 的打印机", ["check"], "verdict", True),
                  ("画一个带孔的铝底座", ["generate"], "cad_model", False),
                  ("把支架导出成 STL", ["convert"], "cad_file", False),
                  ("写一份项目周报", ["generate"], "document", False)],
    "cad.export": [("把支架导出成 STL 给 3D 打印", ["convert"], "cad_file", True),
                   ("给加工厂发 STEP 和 DXF 三视图", ["convert"], "cad_file", True),
                   ("要一个能在网页里转着看的 GLB", ["convert"], "cad_file", True),
                   ("画一个带孔的铝底座", ["generate"], "cad_model", False),
                   ("核对零件外形", ["check"], "verdict", False),
                   ("求 2^10 的值", ["compute"], "number", False)],
    "cad.compare": [("比较零件改前改后的两份特征表，哪些特征跟着变了", ["check"], "cad_diff", True),
                    ("凸台直径改了以后，列出被牵连的特征", ["check"], "cad_diff", True),
                    ("改了材料以后，零件的材料、密度、质量哪些变了", ["check"], "cad_diff", True),
                    ("核对这个零件外形是不是 80×50×20", ["check"], "verdict", False),
                    ("画一个带孔的铝底座", ["generate"], "cad_model", False),
                    ("把支架导出成 STL", ["convert"], "cad_file", False)],
}
selection_out = []
for u in units:
    tid = u["tool_id"]
    lat, note = LATENCY[tid]
    u["cost"] = {"latency": lat, "price": 0, "timeout": u["cost"]["timeout"]}
    u["capability"]["constraints"]["latency_note"] = note
    if tid == "cad.build":
        u["capability"]["constraints"]["max_line_chars"] = 400   # 2.4.1（17 TL-16b 正面约束）
    sch = u["signature"]["input_schema"]
    sch["description"] = u.pop("description")
    dom = u.pop("input_domain")
    if "plan" not in sch["properties"]:          # cad.compare（2.6.0）：不读计划，入参说明写在 old、new 上
        for k in ("old", "new"):
            # 2.10.2：两份特征表是建模回执里现成的，写明是数据位置（17 TL-30b），features、part 可整块引用，不必重抄
            sch["properties"][k] = dict(sch["properties"][k], description=dom, **{"x-mengos-data": True})
        u.pop("selection_cases", None)
        for task, ops, typ, exp in SELECTION[tid]:
            selection_out.append({"tool_id": tid, "task": task, "ops": ops, "required_type": typ, "expect_selected": exp})
        continue
    sch["properties"]["plan"] = dict(sch["properties"]["plan"], description=PLAN_DOMAIN)
    if tid == "cad.build":
        sch["properties"]["plan"]["description"] = PLAN_DOMAIN + BUILD_CONVENTION
        sch["properties"]["plan"]["x-mengos-merge"] = {"mode": "named-lines", "name": LINE_NAME}
        sch["properties"] = {"base": BASE_SLOT, **sch["properties"]}
        sch.pop("required")
        sch["if"] = {"required": ["base"]}
        sch["then"] = {"required": ["base"]}
        sch["else"] = {"required": ["plan"]}
    rest = dom[len(PLAN_DOMAIN):].strip()
    if "expect" in sch["properties"]:
        sch["properties"]["expect"] = dict(sch["properties"]["expect"], description=rest)
    if "object" in sch["properties"]:
        obj_desc, rest = rest.split(" formats：", 1)
        rest = "formats：" + rest
        sch["properties"]["object"] = dict(sch["properties"]["object"], description=obj_desc)
    if "formats" in sch["properties"]:
        sch["properties"]["formats"] = dict(sch["properties"]["formats"], description=rest)
    u.pop("selection_cases", None)
    for task, ops, typ, exp in SELECTION[tid]:
        selection_out.append({"tool_id": tid, "task": task, "ops": ops, "required_type": typ, "expect_selected": exp})

# ---- cad.assemble（2.9.0，S2 定稿 2026-12-08 负责人签；附录 A 为 r4 已裁文字）----
# 进模型的文字逐字取自 S2 送签稿第一节与附录 A；不另起草。
ASM_ROOT = ("要把几个零件装成一台整机或部件时用：你给出每种零件的零件计划和一张摆位表，它把零件建出来、按表一件件摆好，"
            "检查零件之间有没有互相穿透，给出零件明细表（件数、材料、质量）、整体外形与质量、每一行摆位是否定死，"
            "以及装配模型（STEP）、网页可看的模型（GLB）、明细表（CSV）和装配三视图（SVG）。")
ASM_LAYOUT = (
    "摆位表：一行摆一处零件，从上到下依次摆，后面的行只能引用前面已经摆好的行。由上一步工具给出摆位表时，整块引用即可。# 之后不读。至多 1000 行。\n"
    "行：名字: fix 零件名 约束…，或 名字: put 零件名 约束…。名字由字母、数字、下划线或汉字组成，中间没有点，是这一处零件的句柄。\n"
    "下文各行里，“可加”后面列的参数可以不写。\n"
    "· fix 零件名，可加 at=(x,y,z)、rot=(rx,ry,rz)：基准件，至少一行；零件自己的坐标就是装配坐标。\n"
    "· put 零件名 at=(x,y,z)，可加 rot=(rx,ry,rz)：直接给位置和转角（度，先绕 x、再绕 y、再绕 z），这一行只写这两项。\n"
    "· put 零件名 coaxial=轴 face=本件面 to=面，可加 axis=本件特征名、gap=距离 或 flush（二者写一个）、angle=度 或 mesh=行名（二者写一个）：先同轴，再贴一对面定沿轴的位置。"
    "axis 缺省取本件第一个圆柱、孔、回转体或齿轮。angle 是绕轴的转角，缺省 0。"
    "mesh= 让本件的直齿轮与那一行的齿轮啮合并自动对齿，要求模数与压力角相同、两轴距离等于 m×(z1+z2)/2；本件有几个齿轮时加 gear=特征名。\n"
    "· put 零件名 face=本件面 to=面，可加 gap= 或 flush（二者写一个）；还可加第二对 face2= to2=、第三对 face3= to3=，每对同样可加 gap2= 或 flush2、gap3= 或 flush3：只用平面贴合，三对的朝向两两垂直时定死。\n"
    "· pattern 行名 linear n=，可加 dx=、dy=、dz=；或 pattern 行名 circular n= axis=轴，可加 angle=（缺省 360）；这一行的行首可以不写“名字:”：把已摆好的一处复制成 n 处（含原来那处），"
    "复制出来的叫 行名.2、行名.3…，后面的行可以像行名一样引用它们，例如 coaxial=bt1.2。\n"
    "轴写成 行名 或 行名.特征名；面写成 行名.特征名.方位、行名.方位 或 行名.特征名。"
    "方位是 top、bottom、front、back、left、right，指（该特征的）朝那一侧的最外平面，按零件自己的坐标。本件的面与轴只写特征名或方位。"
    "贴合是两面相对贴上；flush 是两面朝向相同、齐平；gap= 沿 to 面朝外的方向留出距离，可以为负。"
    "与先建的面在同一平面上的面，归先建的那个特征，这时写零件的方位，例如 b.left。\n"
    "行末可写 layer=图层名，这一行摆的零件在三视图 DXF 里都放进这个图层；不写时放在“0”层。"
    "行末还可写 group=组名，给这一行摆的零件分组，供 views 选用。"
)
ASM_DESC = {
    "name": "装配体的名字，用作文件名：字母、数字、下划线、连字符，1–64 个字符，例如 reducer。",
    "parts": "装配体用到的每一种零件，一种写一项；同一种零件装在几处也只写一项，在摆位表里摆几次。至多 40 种。",
    "parts.id": "零件名：字母、数字、下划线或汉字，以字母或汉字开头，中间没有点，例如 箱座、齿轮1。摆位表和明细表都用这个名字。",
    "parts.scene": "scene: true 表示这是场景里的东西，如建筑柱、墙：画进三维和三视图，照样参加干涉检查，不进零件明细表，不算件数。",
    # formats：负责人 2026-12-08 20:52 改定，cadx 是元件格式、不是装配文件，回到 r4 已裁的原句（只删不加，待重签）
    "formats": "要哪些文件：step（装配模型）、glb（网页查看）、csv（零件明细表）、svg 和 dxf（装配三视图）。"
               "缺省为 step、glb、csv、svg。只想先看摆得对不对时 formats 只写 glb，快得多。",
    "views": "三视图画哪几幅，一行一幅，写成：标题 视图 组名 组名…。标题是这一幅的名字，写在图上，中间没有空格；视图是 front、top 或 side；"
             "写了组名的，这一幅只画 group= 为所列各组的零件；不写组名的，这一幅画全部零件。没写 group= 的行，只出现在不写组名的那几幅里。"
             "不给 views 时画主视、俯视、侧视三幅，每幅画全部零件。至多 12 幅。通常由上一步工具给出，整块引用即可。",
    "dims": "三视图上要标的尺寸链，一行一条，写成：视图 方向 位置 位置…，行末可写 label=文字。给了 views 时，视图写那一幅的标题；没给时写 front、top 或 side。"
            "方向是这一幅里看得见的轴：主视（front）可写 x 或 z，俯视（top）可写 x 或 y，侧视（side）可写 y 或 z。"
            "位置写摆位表的行名，取这一行零件的原点在这个方向上的坐标；一行摆了多处的，每一处各算一个位置。"
            "写 行名.min 或 行名.max 时，取这一行零件在这个方向上坐标最小或最大的那个外表面。"
            "工具把各个位置按坐标从小到大排好，标出相邻两个之间的距离；位置有三个或更多时，再标一道总长。"
            "写了 label= 时，这条尺寸链的每个尺寸数字前都写上这段文字，看图的人和读图都靠它认出是哪一种量。至多 20 条。要了 svg 或 dxf 才起作用。",
    "bom": "零件明细表，竖线分列，第一行是表头；第一列写零件名，最后一列写数量，中间的列照写，工具不解释。"
           "模型里的每种零件在表里恰好占一行，数量等于这种零件摆了几处；第一列不是零件名的行，是只进明细表、不建模型的件，如螺栓、销、辅料。"
           "表照给的次序和列出，不重排。不给时，工具按模型自己列明细表。通常由上一步工具给出，整块引用即可。",
    # params：交付包没有了，去掉“和交付包”四字（架构组 21:12，待补签）
    "params": "方案参数，原样放进产出台的参数区，不参与装配。通常由上一步工具给出，整块引用即可。",
    # source：交付包没有了，第二句按架构组 20:52 建议改（待重签）
    "source": "这份方案的来历，各一条文字：计划的指纹、规格库版本、规则册版本、编译工具及其版本。工具把它们记进方案参数文件，供以后核对这份方案是按哪一版库、规则和工具出的。通常由上一步工具给出，整块引用即可。",
    "checks": "上一步工具检查行业和企业规则的结果：total、passed、failed 三个数，以及 failures 未过清单，至多 20 条，每条写 rule（条号）和 text（一句话）。"
              "工具把它与自己检查的项合成一份检查摘要：共查、通过、未过三个数各自相加，放在产出台上。",
}
ASM_ROLES = ["model.exact", "model.view", "model.view.work", "drawing", "table.bom", "assembly.params",
             "assembly.checks.summary", "assembly.instances"]
ASM_FORMATS = ["step", "glb", "csv", "svg", "dxf"]
ASM_FILE = {
    "type": "object",
    "required": ["path", "format", "role", "media_type", "tier", "bytes", "sha256"],
    "additionalProperties": False,
    "properties": {
        "path": {"type": "string", "pattern": "^[A-Za-z0-9_\\-]+(\\.[a-z]+)*\\.(step|glb|csv|svg|dxf|json)$",
                 "description": "相对 workdir 的文件名"},
        "format": {"enum": ASM_FORMATS + ["json"]},
        "role": {"enum": ASM_ROLES},
        "media_type": {"type": "string"},
        "tier": {"enum": ["delivery", "engineering"], "description": "delivery：交付档；engineering：工程档，不进分享"},
        "bytes": {"type": "integer", "minimum": 1},
        "sha256": SHA,
    },
}
ROWNAME = {"type": "string"}
ASM_MEASURE = {
    "type": "object",
    "required": ["bbox", "volume_mm3", "mass_g", "center_of_mass", "com_basis", "parts", "instances", "pieces"],
    "properties": {
        "bbox": {"type": "object", "required": ["min", "max", "size"],
                 "properties": {"min": VEC3, "max": VEC3, "size": VEC3}},
        "volume_mm3": {"type": "number"}, "mass_g": {"type": ["number", "null"]}, "center_of_mass": VEC3,
        "com_basis": {"enum": ["mass", "volume"]},
        "parts": {"type": "integer"}, "instances": {"type": "integer", "description": "摆了几处，含场景件"},
        "pieces": {"type": "integer", "description": "件数，不含场景件"},
    },
}
ASM_OUTPUT = {
    "type": "object", "additionalProperties": False,
    "required": ["name", "plan_sha256", "measure", "bom", "interference", "mesh", "constraint_counts", "constraints",
                 "parts", "instances", "checks", "warnings", "files"],
    "properties": {
        "name": NAME, "plan_sha256": SHA, "measure": ASM_MEASURE,
        "bom": {"type": "array", "items": {"type": "object", "required": ["item", "part", "qty"],
                                           "properties": {"item": {"type": "integer"}, "part": {"type": "string"},
                                                          "qty": {"type": "integer"}, "material": {"type": ["string", "null"]},
                                                          "unit_mass_g": {"type": ["number", "null"]},
                                                          "total_mass_g": {"type": ["number", "null"]}}}},
        "interference": {"type": "object", "required": ["pairs_total", "pairs_checked", "count", "hits"],
                         "properties": {"pairs_total": {"type": "integer"}, "pairs_checked": {"type": "integer"},
                                        "count": {"type": "integer"},
                                        "hits": {"type": "array", "items": {"type": "object", "required": ["a", "b"],
                                                                            "properties": {"a": ROWNAME, "b": ROWNAME,
                                                                                           "volume_mm3": {"type": "number"},
                                                                                           "at": VEC3, "mesh": {"type": "boolean"},
                                                                                           "status": {"type": "string"},
                                                                                           "reason": {"type": "string"}}}}}},
        "mesh": {"type": "array", "items": {"type": "object", "required": ["a", "b", "ok"]}},
        "constraint_counts": {"type": "object", "required": ["total", "satisfied", "unsatisfied"],
                              "properties": {k: {"type": "integer"} for k in ("total", "satisfied", "unsatisfied")}},
        "constraints": {"type": "array", "description": "只列带备注或未满足的摆位行；完整计数见 constraint_counts",
                        "items": {"type": "object", "required": ["line", "row", "op", "status"]}},
        "parts": {"type": "array", "items": {"type": "object",
                                             "required": ["id", "plan_sha256", "material", "mass_g", "volume_mm3", "size", "features"],
                                             "properties": {"id": {"type": "string"}, "plan_sha256": SHA,
                                                            "material": {"type": ["string", "null"]},
                                                            "mass_g": {"type": ["number", "null"]}, "volume_mm3": {"type": "number"},
                                                            "size": VEC3, "features": {"type": "array", "items": {"type": "string"}},
                                                            "warnings": WARN}}},
        "instances": {"type": "array", "description": "每一处摆位：行名、零件、明细表序号；坐标与外框在 assembly.instances 文件里",
                      "items": {"type": "object", "required": ["row", "part", "item"],
                                "properties": {"row": ROWNAME, "part": {"type": "string"},
                                               "item": {"type": ["integer", "null"]}}}},
        "checks": {"type": "object", "required": ["total", "passed", "failed"],
                   "properties": {k: {"type": "integer", "minimum": 0} for k in ("total", "passed", "failed")}},
        "warnings": {"type": "array", "items": {"type": "object", "required": ["line", "message"]}},
        "files": {"type": "array", "items": ASM_FILE},
        "bom_table": {"type": "object", "required": ["rows", "unmodeled_rows"],
                      "properties": {"rows": {"type": "integer"}, "unmodeled_rows": {"type": "integer"}}},
        "triangles": {"type": "object", "required": ["unique", "shown"],
                      "properties": {"unique": {"type": "integer"}, "shown": {"type": "integer"}}},
    },
}
ASM_EXAMPLE = {
    "name": "flange_bolts",
    "parts": [
        {"id": "法兰", "plan": "material Q235\nfl: cylinder d=120 h=12\nbore: hole d=30 at=center from=top through\n"
                             "b1: hole d=11 at=(45,0) from=top through\npattern b1 circular n=6 center=(0,0)"},
        {"id": "螺栓", "plan": "material 45\nshank: cylinder d=10 h=30 at=(0,0,-30)\nhead: add cylinder d=16 h=7"}],
    "layout": "f: fix 法兰\nb: put 螺栓 coaxial=f.b1 face=head.bottom to=f.top\npattern b circular n=6 axis=f.bore",
    "formats": ["step", "glb", "csv"],
}
DATA = {"x-mengos-data": True}
asm_unit = {
    "tool_id": "cad.assemble",
    "trust_claim": "T1",
    "effect": "none",
    "executor": EXECUTOR,
    "cost": {"latency": 15000, "price": 0, "timeout": 60000},
    "input_example": ASM_EXAMPLE,
    "signature": {
        "input_schema": {
            "type": "object", "additionalProperties": False, "description": ASM_ROOT,
            "anyOf": [{"required": ["base"]}, {"required": ["parts", "layout"]}],
            "properties": {
                "base": {"type": "string", "x-mengos-base": True, "description": BASE_SHARED + "零件按 id 替换或新增，摆位表按行名替换或追加。"},
                "name": dict(NAME, description=ASM_DESC["name"]),
                "parts": {"type": "array", "minItems": 1, "maxItems": 40, "description": ASM_DESC["parts"], **DATA,
                          "x-mengos-merge": {"mode": "by-id", "id": "id"},
                          "items": {"type": "object", "required": ["id", "plan"], "additionalProperties": False,
                                    "properties": {
                                        "id": {"type": "string", "pattern": "^[A-Za-z_\\u4e00-\\u9fff][A-Za-z0-9_\\u4e00-\\u9fff]{0,63}$",
                                               "description": ASM_DESC["parts.id"]},
                                        "plan": dict(PLAN, description=PLAN_DOMAIN),
                                        "scene": {"type": "boolean", "description": ASM_DESC["parts.scene"]}}}},
                "layout": {"type": "string", "minLength": 1, "maxLength": 100000, "description": ASM_LAYOUT, **DATA,
                           "x-mengos-merge": {"mode": "named-lines", "name": LINE_NAME}},
                "formats": {"type": "array", "uniqueItems": True, "maxItems": 5, "items": {"enum": ASM_FORMATS},
                            "description": ASM_DESC["formats"], **DATA},   # 2.10.2：rack.compile 的 assemble_args 里带着这一栏，同其余各栏可整块引用
                "views": {"type": "string", "maxLength": 20000, "description": ASM_DESC["views"], **DATA},
                "dims": {"type": "string", "maxLength": 20000, "description": ASM_DESC["dims"], **DATA},
                "bom": {"type": "string", "maxLength": 20000, "description": ASM_DESC["bom"], **DATA},
                "params": {"type": "object", "maxProperties": 100, "description": ASM_DESC["params"], **DATA},
                "source": {"type": "array", "maxItems": 10, "items": {"type": "string"}, "description": ASM_DESC["source"], **DATA},
                "checks": {"type": "object", "required": ["total", "passed", "failed"], "additionalProperties": False,
                           "description": ASM_DESC["checks"], **DATA,
                           "properties": {"total": {"type": "integer", "minimum": 0}, "passed": {"type": "integer", "minimum": 0},
                                          "failed": {"type": "integer", "minimum": 0},
                                          "failures": {"type": "array", "maxItems": 20,
                                                       "items": {"type": "object", "required": ["rule", "text"],
                                                                 "additionalProperties": False,
                                                                 "properties": {"rule": {"type": "string"}, "text": {"type": "string"}}}}}},
            },
        },
        "output_schema": ASM_OUTPUT,
    },
    "capability": {
        "ops": ["generate"], "in_types": ["cad_assembly_plan"], "out_types": ["cad_assembly"],
        "constraints": {"units": "mm", "max_parts": 40, "max_instances": 1000, "max_layout_lines": 1000,
                        "max_plan_chars": 20000, "deterministic_files": True, "formats": ASM_FORMATS,
                        "constraint_kinds": ["fix", "pose", "coaxial", "face", "flush", "gap", "angle",
                                             "pattern_linear", "pattern_circular", "mesh_spur"],
                        "latency_note": "简单装配约 2–6 s；二三十件带齿轮的约 15–30 s（含 STEP、GLB、明细表、三视图）；只要 GLB 约快一半"},
        "examples": [
            {"input": "在 Φ120 法兰的 6 个螺栓孔里装上 M10 螺栓",
             "output": "法兰 1 件 + 螺栓 6 件（环形阵列），无干涉；STEP、GLB、明细表"},
            {"input": "做一台钳口宽 100、最大开口 80 的平口虎钳装配体，输出零件明细表",
             "output": "8 种零件 12 件，两钳口板相距 80，无干涉；明细表 CSV 与装配三视图"},
            {"input": "设计一台两级展开式直齿圆柱齿轮减速器，总传动比约 12.5",
             "output": "19 种 29 件，两对齿轮自动对齿，中心距 90、138，传动比 12.6，无干涉"},
            {"input": "轴装进轴承座后检查有没有顶到端盖",
             "output": "干涉 1 处：轴与端盖，公共体积 4810.6 mm³，并给出位置"},
            {"input": "把这台装配体的明细表导成表格",
             "output": "明细表 CSV：序号、名称、数量、材料、单件质量、合计质量，末行合计"},
        ],
        "non_goals": ["不做运动仿真与机构运动范围", "不做公差与配合分析", "不做有限元与强度校核", "不带标准件库",
                      "不读入外部模型文件", "只做直齿轮啮合（不做斜齿轮、蜗轮蜗杆）", "不做多个约束联立求解",
                      "三视图不带序号气泡"],
    },
}
units.append(asm_unit)
SELECTION["cad.assemble"] = [
    ("把法兰和 6 颗 M10 螺栓装在一起，检查有没有干涉", ["generate"], "cad_assembly", True),
    ("做一台钳口宽 100、最大开口 80 的平口虎钳装配体，输出零件明细表", ["generate"], "cad_assembly", True),
    ("设计一台两级展开式直齿圆柱齿轮减速器，总传动比约 12.5", ["generate"], "cad_assembly", True),
    ("画一个 80×50×20 的铝合金底座，中间打 Φ20 通孔", ["generate"], "cad_model", False, "model"),
    ("做一个 Φ120×12 的法兰，PCD90 上 6 个 Φ10 螺栓孔", ["generate"], "cad_model", False, "model"),
    ("设计一个能 3D 打印的 L 形支架", ["generate"], "cad_model", False, "model"),
]
for task, ops, typ, exp, *stage in SELECTION["cad.assemble"]:
    selection_out.append({"tool_id": "cad.assemble", "task": task, "ops": ops, "required_type": typ, "expect_selected": exp,
                          **({"stage": stage[0]} if stage else {})})

# ---- 来源声明（2.10.0，工具契约 v3 回执面；04-v3工具设计方案 第 4.2 节、第七节 7.3 cad 包对齐表）----
# 每件工具在 output_schema 根上写 echo（不写来源的字段本就按回显判，这里写明），再逐个覆盖量出、查表、推断的位置。
# 写在父节点上管整棵子树，子节点可以覆盖。路径里 a.b 指 properties，a[] 指数组的 items。
# 对齐表没列到的字段一律留在回显：宁可少证，不可错证（4.2 规则 1）。
P = "x-mengos-provenance"
PROVENANCE = {
    "cad.build": {
        "": "echo",                                   # name、plan_sha256、lines、warnings（4.2 规则 5：诊断标回显）
        "measure": "measured",                        # 包围盒、体积、面积、质心、实体数、面数、边数、有效、孔、水密、三角面数
        "measure.material": "echo",
        "measure.density_g_cm3": "lookup",            # 按材料名查包内密度表
        "measure.mass_g": "lookup",
        # features 下各面：按行分流（设计线 2026-12-17 定甲）。行上写 provenance-by，faces、face_digest 不写、由它定；
        # 行里其余字段逐个写明，不受分流影响。uncertain_faces 是工具对自己工作的如实计数，整列量出。
        "features[]": {"x-mengos-provenance-by": {"field": "attribution", "map": {"certain": "measured", "uncertain": "inferred"}}},
        **{f"features[].{k}": "echo" for k in ("id", "op", "line", "src", "selectable", "why_not", "attribution",
                                                "refs", "referenced_by", "scope", "group")},
        "features[].uncertain_faces": "measured",
        "files[].bytes": "measured",
        "part.material": "echo",
        "part.density": "lookup",
        "part.mass": "lookup",
    },
    # cad.check 的 verify 声明指着 /verdict：认证（certify.ts verifyAjv）与发布门（mf21Ajv）用 strict Ajv 编译那一处子 schema，
    # 不认来源关键字。所以量出写在根上，verdict 不写、继承；回显的字段逐个覆盖（长文线程 2026-12-17 告知的写法）。
    "cad.check": {
        "": "measured",                               # verdict、checks 下 verdict、actual
        "covered": "echo", "plan_sha256": "echo",
        **{f"checks[].{k}": "echo" for k in ("line", "src", "kind", "expected", "tol", "reason", "note")},
        "checks[].actual": "measured",                # 2.10.1：原继承根上，改为本节点显式写，以便同节点写担保范围（判级不变）
    },
    "cad.export": {
        "": "echo",                                   # name、plan_sha256；files 下 path、format、role、media_type
        "files[].bytes": "measured",
        "files[].sha256": "measured",
    },
    "cad.compare": {
        "": "echo",                                   # param_diffs：before、after 原样取自两份入参
        "changed": "measured", "followed": "measured", "trimmed": "measured",
        "added": "measured", "removed": "measured", "part_changed": "measured",
    },
    "cad.assemble": {
        "": "echo",                                   # name、plan_sha256、mesh、constraints、instances、warnings、files、bom_table、triangles
        "measure": "measured",                        # 包围盒、体积、质心、零件数、实例数、件数
        "measure.mass_g": "lookup",
        "bom[].qty": "measured",                      # 按模型里摆了几处数出（给了 bom 也只核对、不照抄）
        "bom[].unit_mass_g": "lookup",
        "bom[].total_mass_g": "lookup",
        "interference": "measured",
        "constraint_counts": "measured",
        "checks": "measured",                         # 自己查的项加上入参 checks 的三个数
        "parts[].volume_mm3": "measured",
        "parts[].size": "measured",
        "parts[].mass_g": "lookup",
    },
}
# 派生随入参（07 第 4 步）：量出字段里含入参数据位置（x-mengos-data）的数时，指向那个入参；引擎按证件账判是否降为推断。
DERIVED_FROM = {"cad.assemble": {"checks": "/checks"}}


def _node(schema, path):
    node = schema
    for seg in path.split(".") if path else []:
        arr = seg.endswith("[]")
        node = node["properties"][seg[:-2] if arr else seg]
        if arr:
            node = node["items"]
    return node


# 2.10.1（17 TL-30h 担保范围声明；共同说明第 4 条）：量出、查表处显式写 x-mengos-warrants ["value"]（与缺省相同；
#   证据门只认写过担保范围的工具为新契约）。担保范围与来源声明写在同一节点（引擎在声明所在节点上读）；
#   回执根上不写（TL-30h 禁写），所以 cad.check 根上的量出与继承它的 verdict、checks 下 verdict 走缺省 value，verdict 两层不写；
#   按行分流的 features[] 不写（分流节点上的担保对每一种来源都生效，推断的行不该带 value；缺省已是量出 value、推断不担保）。
W = "x-mengos-warrants"
WARRANTS = {"measured": ["value"], "lookup": ["value"]}


def annotate(schema, table, derived):
    schema = copy.deepcopy(schema)
    for path, src in table.items():
        node = _node(schema, path)
        assert P not in node and "x-mengos-provenance-by" not in node, (path, "共用的 schema 片段已带声明")
        if isinstance(src, dict):          # 按行分流
            node.update(src)
        else:
            node[P] = src
            if path and src in WARRANTS:
                node[W] = WARRANTS[src]
    for path, ptr in derived.items():
        node = _node(schema, path)
        assert node.get(P) in ("measured", "lookup"), path
        node["x-mengos-derived-from"] = ptr
    return schema


assert set(PROVENANCE) == {u["tool_id"] for u in units}
for u in units:   # verify 指着的子 schema 不带来源关键字
    if "verify" in u:
        assert all(not k.startswith("verdict") for k in PROVENANCE[u["tool_id"]]), u["tool_id"]
for u in units:
    sig = u["signature"]
    sig["output_schema"] = annotate(sig["output_schema"], PROVENANCE[u["tool_id"]], DERIVED_FROM.get(u["tool_id"], {}))

(ROOT / "selection_cases.json").write_text(json.dumps(selection_out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

reg = {
    "family": "cad",
    "family_version": "2.10.2",
    "lock_hash": "",
    "note": "字段严格按 kernel-spec 17 章 TL-6；族名在顶层 family，由引擎下发到各件。cost 的 latency 与 timeout 单位为毫秒，price 为每次调用的平台计价单位。"
            "入参写法写在 signature.input_schema 的 description 里；选择金样（TL-12 ⑥）是认证材料，在 selection_cases.json。"
            "类型由本包的 mengos-package.json 声明、经安装器入册（TL-25），引擎不含这些名字；verdict 为平台类型。文件产出按 TL-9a。"
            "本包按安装包交付，仓库现行结构如需额外字段，报工具侧补入，施工方不改包内文件。",
    "units": units,
    "local_patch": LOCAL_PATCH,
}
(ROOT / "registration.json").write_text(json.dumps(reg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("ok")
