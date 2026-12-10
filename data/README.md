# 三国杀武将 / 卡牌数据（JSON）

由 `tools/extract_sgs_json.py` 从仓库根目录的 `index.html`（TiddlyWiki 2.8.1 单文件，站点《三国杀游戏规则体系》v3.0.2 周年版）批量提取。

| 文件 | 内容 |
| --- | --- |
| `sgs_data.json` | 完整数据：`meta` + `heroes` + `cards` |
| `sgs_heroes.json` | 仅武将：`meta` + `heroes` |
| `sgs_cards.json` | 仅卡牌：`meta` + `cards` |

重新生成：

```bash
python tools/extract_sgs_json.py            # 读 index.html，写 data/
python tools/extract_sgs_json.py 源文件 输出目录
```

规模：武将 **192** 条（合计 362 个版本行）、卡牌 **48** 条（合计 173 个版本行）。

## meta

| 字段 | 说明 |
| --- | --- |
| `source` / `sourceBytes` | 源文件名与字节数 |
| `siteTitle` / `siteSubtitle` | 站点标题与副标题 |
| `generator` | 源文件生成器（TiddlyWiki 2.8.1） |
| `extractedAt` | 提取时间（本地时区带偏移） |
| `counts` | 条目数与版本行数 |
| `packCodeNames` | 卡牌所属包代码 → 包名 |
| `corrections` | 已对原文勘误的清单（`{title, field, from, to, reason}`），见文末 |
| `warnings` | 提取时发现的数据问题：勘误说明 + 未修正的原文矛盾，共 8 条 |

## heroes[]

| 字段 | 说明 |
| --- | --- |
| `title` | 条目标题，全局唯一（如 `虎牢关神吕布`、`SP关羽`） |
| `name` | 信息表「名称」列显示值（如 `吕布`、`关羽`），可能与 `title` 不同 |
| `nameEn` | 英文版名称（无则为 `null`） |
| `epithet` | 称号（如 `美髯公`） |
| `faction` / `factionCode` | 势力：魏/蜀/吴/群/神/西；代码 WEI/SHU/WU/QUN/LE/WEST |
| `gender` | `男` / `女` |
| `hp` | 主版本体力（国战双将的 1.5 等半值保留小数） |
| `hpByMode` | 仅含带 `G.`/`V.`/`D.` 编号前缀的模式：`{"国战":2.5,"3v3":4,"1v1":4}` |
| `skillNames` | 主版本信息表的技能名（按 `、` 切分，括号内的不切） |
| `skillNamesEn` | 英文版技能名 |
| `packs` | 由 tags 推出的扩展包（去掉「武将」后缀，如 `标准版`、`一将成名`） |
| `codes` | 去重后的编号列表 |
| `versions[]` | 信息表逐行（见下） |
| `skills[]` | 从中文技能描述解析出的技能对象（见下） |
| `skillText` | 每个模式段的纯文本原文，`{模式: 文本}`，无 `!!` 分节时键为 `默认` |
| `english` | 英文描述纯文本（`!!!` 子节以 `### 标题` 行保留） |
| `images[]` | `{label, path}`，来自 `{{img{...}}}` 块的插画路径 |
| `distinguishFrom` | 条目开头「◇本条目不是……」列出的同名条目 |
| `comment` | 作者吐槽（`{{tucao{|!吐槽|...|}}}`） |
| `alternates` | 旧版技能异文（技能段内 `{{tucao{...}}}`，现行文本已取 `{{normal{...}}}`） |
| `notes` | 技能段中位于首个技能之前的 ◆ 注记 |
| `tags` | 原始 tags |
| `raw` | 该条目的原始 wiki 文本（未清洗，便于比对） |

### versions[]（武将）

| 字段 | 说明 |
| --- | --- |
| `code` / `codePrefix` / `codeNumber` | 编号及其拆分，如 `G.SHU 002` → `G.SHU` + `002` |
| `faction` / `name` / `nameTarget` / `gender` / `hp` / `skills` | 对应表格七列 |
| `epithet` | 中文行的称号；英文行改用 `edition`（如 `(Standard)`、`(3v3)`） |
| `mode` | 由编号前缀推断：`G.`→国战、`V.`→3v3、`D.`→1v1，其余为 `null` |
| `lang` | `zh` / `en` |

### skills[]（武将）

| 字段 | 说明 |
| --- | --- |
| `name` | 技能名 |
| `types` | 技能类型（`锁定技`/`限定技`/`觉醒技`/`主公技`/`君主技`/`阵法技`/`副将技`/`主将技`/`转化技`…），无则 `[]` |
| `description` | 技能描述 |
| `notes` | 该技能后的 ◆ 注记 |
| `modes` | 该描述出现的模式（`标准`/`国战`/`3v3`/`1v1`…）；同一技能在不同模式措辞不同时会出现多条 |

> `🔓` 是原文标记，表示「标为锁定技、实为非锁定技」的技能，此类技能 `types` 为空、`description` 中保留该符号。

## cards[]

| 字段 | 说明 |
| --- | --- |
| `title` / `name` / `names` | 条目标题、主名称、出现的全部中文名称（如「杀」含 `火杀`、`雷杀`） |
| `nameEn` / `categoryEn` / `subtypeEn` | 英文名称、类别、子类 |
| `category` / `subtype` | 基本牌/锦囊牌/装备牌/标志牌；杀/桃/闪/酒、非延时/延时、武器/防具/坐骑/宝物 |
| `subtypeOriginal` | 仅在被勘误的条目上出现，记录原文的错误子类（如 `武器`） |
| `packs` / `packNames` | 中文行出现过的所属包代码与包名 |
| `packsEn` | 英文行出现过的所属包代码 |
| `countsByPack` | 中文行按包的张数（同一批牌的英文对照行不重复计入） |
| `countsByPackEn` | 英文行按包的张数 |
| `mainCount` | 主版本的「小计」 |
| `attackRange` | 武器的攻击范围（从描述中提取，无则 `null`） |
| `versions[]` | 信息表逐行（见下） |
| `descriptions` | `{模式: 纯文本描述}`，无 `!!` 分节时键为 `默认` |
| `english` | 英文描述纯文本 |
| `tags` / `raw` | 同武将 |

### versions[]（卡牌）

| 字段 | 说明 |
| --- | --- |
| `name` / `category` / `subtype` | 该行的名称/类别/子类（`~` 已按上一行继承） |
| `pack` / `packName` | 所属包代码与包名 |
| `count` | 原文「小计」 |
| `cards[]` | 花色明细：`{suit, ranks[], color}`，`ranks` 为 `A/2…10/J/Q/K` 列表 |
| `suitCount` | 由花色明细数出的张数 |
| `countMatchesSuits` | 小计与花色明细是否一致（`null` 表示标志牌无此数据） |
| `rawSuit` | 花色列原文（纯文本） |
| `lang` | `zh` / `en`（英文对照表行） |

## 已修正的原文勘误

`仁王盾`、`八卦阵`、`白银狮子`、`藤甲` 四张牌的条目里「子类」列误写作「武器」，但站内《游戏牌》图例把它们归在防具，英文行亦作 `Armor`。导出时已统一改为 `防具`：

- `subtype` = `防具`（四个版本行全部更正）
- `subtypeOriginal` = `武器`（保留原值，便于回溯）
- `meta.corrections` 列出这 4 条勘误，`meta.warnings` 中亦有对应说明

`raw` 字段仍是未经修改的原文，可直接比对。

## 未修正的原文数据矛盾

以下为源 wiki 自身的不一致，导出数据按原文保留（`meta.warnings` 中共 4 条）：

1. `过河拆桥` 的「标」「3v3」「S」行小计写作 5，但花色明细为 6 张（♠3/♠4/♠Q/♥Q/♣3/♣4）；《三国杀标准游戏牌分布表》亦作 6。
2. `无懈可击·国` 的「国标」行小计写作 3，但花色明细为 ♣K、♦Q 共 2 张；《三国杀国战游戏牌分布表》亦作 2。

`countMatchesSuits` 字段已把这两处标为 `false`，`cards[]` 按花色明细给出真实张数。

## 提取口径

- 文本经 HTML 反转义、去 TiddlyWiki 行内标记（`''粗体''`、`@@颜色;…@@`、`{{{等宽}}}`、`~转义`、`[[链接]]`）后输出纯文本；`raw` 保留原样。
- 表格中 `~` 单元格按上一行同列继承（TiddlyWiki 合并单元格写法）。
- `{{normal{...}}}` 取为现行文本，`{{tucao{...}}}` 另存 `alternates` / `comment`，因站点 CSS 中 `.tucao{display:none}`。
- 除上文列明的 4 处子类勘误外，不做任何改写、补全或纠错；原文缺项即 `null`/缺省。
