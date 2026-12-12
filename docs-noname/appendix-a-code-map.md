# 附录 A：源码对照

> 本附录只用于核对实现，不属于规则正文。规则语义以正文为准；正文与实现冲突时，以 [13](../13-conflicts.md) 的矛盾条目为准。
>
> 路径相对 `apps/core/`；行号以提交 `7aa5e00` 为准。实现层细节（字段、缓存、死代码）集中在本附录末尾，正文不引用。

## A.1 规则模型

| 规则概念 | 实现位置 | 说明 |
| --- | --- | --- |
| 事件、生命周期、时机、事件树 | `noname/library/element/gameEvent.ts` | 事件的创建、状态机、触发收集与排序、插入/等待 |
| 标准事件流程 | `noname/library/element/content.ts` | 回合、使用、响应、移动、判定、伤害、濒死、死亡的流程实现 |
| 事件创建与全局流程 | `noname/game/index.js` | 创建事件、触发、修正查询、历史记录、胜负 |
| 条件与查询 | `noname/get/index.js`、`noname/get/is.js` | 距离、牌面信息、类型、标签、历史 |
| 牌与角色数据 | `noname/library/element/player.js`、`card.js`、`vcard.js` | 角色数值/区域/方法，实体牌与虚拟牌 |
| 技能与全局规则 | `noname/library/skill.js`、`noname/library/index.js` | 内置技能、全局技能、过滤器、配置 |

## A.2 分模块对照

| 正文模块 | 主要实现位置 | 关键点 |
| --- | --- | --- |
| 01 规则模型 | `gameEvent.ts`、`content.ts`（arrangeTrigger / createTrigger） | 生命周期状态机、触发排序、插入、取消 |
| 02 游戏对象 | `player.js`、`get/index.js`、`vcard.js` | 距离、牌面信息、区域、数值 |
| 03 回合与阶段 | `content.ts`（phase / phaseLoop）、`player.js`（phase*） | 阶段列表、翻面、轮次、先手、发牌 |
| 04 牌的移动 | `content.ts`（lose / gain / discard / draw）、`game/index.js`（loseAsync / cardsGoto*） | 失去/获得/弃置/置入、牌堆 |
| 05 使用与响应 | `content.ts`（chooseToUse / useCard / respond）、`library/index.js`（filter） | 使用流程、目标合法性、次数、无懈 |
| 06 判定 | `content.ts`（judge）、`library/index.js`（judge 函数表） | 判定流程、改判、判定牌去向 |
| 07 伤害与生死 | `content.ts`（damage / dying / die）、`skill.js`（_lianhuan） | 四段调整、护甲、传导、求桃、死亡 |
| 08 技能 | `gameEvent.ts`（trigger）、`content.ts`（createTrigger）、`library/skill.js` | 技能收集/排序/发动/限制/标签 |
| 09 身份场 | `mode/identity.js`、`game/config.json` | 身份分配、选将、胜负、奖惩、子模式 |
| 10 基本牌 | `card/standard.js`（sha / shan / tao）、`card/extra.js`（jiu） | 杀/闪/桃/酒 |
| 11 锦囊牌 | `card/standard.js`（wugu 起）、`card/extra.js`（huogong / tiesuo / bingliang） | 群体/单体/无懈/延时 |
| 12 装备牌 | `card/standard.js`（equip 段）、`card/extra.js`（equip 段） | 武器/防具/坐骑/宝物 |
| 13 矛盾 | —— | 由正文各章的【矛盾】汇总 |

## A.3 关键实现点索引

| 主题 | 实现点（函数/文件） |
| --- | --- |
| 事件生命周期 | `GameEvent.loop`、`GameEvent.trigger`、`GameEvent.finish/cancel/untrigger` |
| 技能排序 | `GameEvent.trigger`（doingList）、`content.arrangeTrigger`、`get.priority` |
| 技能发动 | `content.createTrigger`、`game.createTrigger` |
| 使用牌 | `content.chooseToUse`、`content.useCard`、`content.chooseToRespond`、`content.respond` |
| 目标合法性 | `lib.filter.targetEnabled*`、`lib.filter.targetInRange`、`lib.filter.cardUsable` |
| 无懈可击 | `card/standard.js` 的 `_wuxie`、`card/standard.js` 的 `wuxie` |
| 牌的移动 | `content.lose`、`content.gain`、`content.discard`、`content.draw` |
| 判定 | `content.judge`、`content.phaseJudge` |
| 伤害 | `content.damage`、`content.changeHp`、`content.recover`、`content.loseHp` |
| 濒死/死亡 | `content.dying`、`content._save`、`content.die` |
| 连环 | `skill.js` 的 `_lianhuan`、`_lianhuan4` |
| 身份场胜负 | `mode/identity.js` 的 `checkResult` |
| 身份场奖惩 | `mode/identity.js` 的 `dieAfter2` |
| 身份场选将 | `mode/identity.js` 的 `chooseCharacter` |
| 卡牌定义 | `card/standard.js`、`card/extra.js` 的 `card` / `skill` / `list` 段 |

## A.4 实现层观察（与规则正文无关）

以下现象只影响维护，不改变业务规则；列出供排查时参考：

- **命名与缓存**：技能优先级会被计算并缓存，运行期修改 `priority` 等字段不会生效；全局技能靠"名字以下划线开头"的约定注册。
- **死字段/死技能**：部分卡牌字段（如 `nomod`、`lianheng`）与空技能（如 `huogon2`、`zhuque_skill2`）没有消费方。
- **未使用分支**：部分流程分支只读不写（如 `result.cancel`、`event.responded`、`result.expected`），实际不可达。
- **生命周期未闭合**：事件被置为"取消"后仍会执行剩余内容的一部分；个别时机未等待即继续。
- **区域判定**：处理区的牌在默认读取时被当作弃牌堆，只有显式区分时才作为处理区。
- **判定区/扩展区**：这些区域的牌被移走时按"失去"处理，与官方"失去"的范围不同。
- **牌堆与弃牌堆**：`lose`/`cardsGotoPile` 默认放牌堆底，放牌堆顶需要显式声明。
- **身份表**：双内奸/平民的替换直接改写内存中的身份表，不还原。
- **联机分支**：部分流程在联机模式下走不同路径（本规则集不展开）。

> 这些属于实现细节；正文的规则描述不依赖它们。需要逐行核对时，按 A.2 的文件与 A.3 的实现点定位即可。
