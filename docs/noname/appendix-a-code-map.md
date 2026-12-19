# 附录 A：源码对照

> 本附录只用于核对实现，不属于规则正文。规则语义以正文为准；正文与实现冲突时，以正文中的【矛盾】/【空白】说明为准。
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

## A.3 关键实现点索引

以下行号以锚点提交 `7aa5e00` 为准；路径仍相对 `apps/core/`。本表用于复核正文，不另行定义规则。

| 主题 | 实现点（函数/文件） | 核对要点 |
| --- | --- | --- |
| 事件生命周期 | `noname/library/element/gameEvent.ts:247–292`（`loop`）、`462–503`（`trigger`）、`650–713`（`untrigger/cancel/neutralize`） | 公共与牌名通知、忽略已结束事件、无效与取消的区别 |
| 技能排序 | `noname/library/element/gameEvent.ts:497–540,623–642`（`trigger`）、`noname/library/element/content.ts:4018–4068`（`arrangeTrigger`） | 普通组按座次结清；最先/最后组独立跨角色队列；同角色内才比优先级 |
| 回合与轮次 | `noname/library/element/content.ts:3845–3871`（`phaseLoop`）、`4664–4739`（`phase`） | 轮末在回合外；回合前置仍读旧轮；随后递增、离场计数、记录与轮首 |
| 使用牌与四个目标时机 | `noname/library/element/content.ts:10154–10244`（`_triggerTo`）、`10345–10368`（逐目标效果事件） | 各组独立记录已处理目标；每次重读父事件当前目标；以公共与牌名通知推进 |
| 无懈可击 | `card/standard.js:4226–4255`（`_wuxie`）、`3130–3140`、`noname/library/element/gameEvent.ts:692–712` | 普通锦囊听目标的公共开始，延时锦囊听阶段判定；有效无懈使普通目标事件 `neutralize` |
| 【借刀杀人】 | `card/standard.js:2972–3027`、`noname/library/element/player.js:7726–7742` | `singleCard` 仅保留一名结算目标；出杀对象经 `addedTarget` 传给效果 |
| 判定与判定阶段 | `noname/library/element/content.ts:4932–4981`（`phaseJudge`）、`noname/library/element/player.js:15796` | 新延时牌插首；阶段开始后正向取快照并 `shift`，移出后才询问无懈、判定 |
| 伤害与来源 | `noname/library/element/player.js:8905–9013`（`damage`、`filterStop`）、`noname/library/element/content.ts:12039–12163,12224–12228` | 进入触发和调度下一效果前复查；死亡来源清空；依次四个调整窗口与零伤害 |
| 连环 | `noname/library/skill.js:2022–2079`（`_lianhuan`、`_lianhuan4`）、`noname/library/element/content.ts:12156–12163,12323–12371` | 体力变化时解除横置并标记原始伤害；濒死之后按座次快照传播，目标轮到时复查 |
| 死亡与弃置 | `noname/library/element/content.ts:12535–12618,10903–10913`、`noname/library/element/player.js:8060–8095` | 死亡确认与胜负、死亡时点、离场、强制弃置、奖惩、死亡后；强制弃置仍走 `discard` |
| 身份场奖惩 | `mode/identity.js:3101–3149` | 反贼奖励；主公杀忠臣使用 `modedDiscard`，不等同死者离场的强制清理 |
| 技能发动与其他卡牌 | `content.createTrigger`、`game.createTrigger`；`lib.filter.targetEnabled*`、`targetInRange`、`cardUsable`；`content.chooseToUse`、`useCard`、`chooseToRespond`、`respond`、`lose`、`gain`、`draw`、`judge`、`recover`、`loseHp`、`dying`、`_save` | 属于原业务化取样的其余流程；本文档复核未扩大其覆盖范围 |

## A.4 实现层观察（与规则正文无关）

以下现象只影响维护，不改变业务规则；列出供排查时参考：

- **命名与缓存**：技能优先级会被计算并缓存，运行期修改 `priority` 等字段不会生效；全局技能靠"名字以下划线开头"的约定注册。
- **死字段/死技能**：部分卡牌字段（如 `nomod`、`lianheng`）与空技能（如 `huogon2`、`zhuque_skill2`）没有消费方。
- **未使用分支**：部分流程分支只读不写（如 `result.cancel`、`event.responded`、`result.expected`），实际不可达。
- **生命周期未闭合**：事件被置为"取消"后仍会执行剩余内容的一部分；个别时机未等待即继续。
- **区域判定**：处理区的牌在默认读取时被当作弃牌堆，只有显式区分时才作为处理区。
- **判定区/扩展区**：这些区域的牌被移走时按"失去"处理，与官方"失去"的范围不同。
- **牌堆与弃牌堆**：`lose`/`cardsGotoPile` 默认放牌堆底，放牌堆顶需要显式声明。
- **身份表**：标准身份表之外的配置不在本规则集范围。
- **联机分支**：部分流程在联机模式下走不同路径（本规则集不展开）。

> 这些属于实现细节；正文的规则描述不依赖它们。需要逐行核对时，按 A.2 的文件与 A.3 的实现点定位即可。
