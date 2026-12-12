# 一、总则与术语

本文件定义全文使用的对象与术语。所有定义以代码行为为准，术语名沿用无名杀代码里的叫法，并在必要时给出对应的代码标识。

## 1. 结算状态由什么构成

一次结算改变的状态只有五类，本文之后所有规则都落在这五类上：

| 类别 | 内容 | 代码载体 |
| --- | --- | --- |
| 角色状态 | 体力、体力上限、护甲、生死、离场、翻面、横置、技能、标记 | `Player` 实例字段与方法 |
| 牌的状态 | 牌在哪个区域、牌面信息、附着其上的标记 | 实体牌（`Card`）与虚拟牌（`VCard`） |
| 历史记录 | 本阶段/本回合/本轮/本局用过的牌、发动过的技能、造成的伤害、移动过的牌 | `player.actionHistory`、`game.getGlobalHistory()` |
| 计数 | 使用次数、发动次数、摸牌数、伤害累计 | `player.stat`、`player.getHistory()` 的派生统计 |
| 流程位置 | 当前事件、当前回合角色、当前阶段、轮数 | `_status.event`、`_status.currentPhase`、`game.phaseNumber`、`game.roundNumber` |

> 不存在独立的"规则状态机"：所有规则都体现为对以上五类的读写。理解这一点后，"某技能为什么这时能发"就等价于"该时机上，以上五类处于什么值"。

## 2. 角色

### 2.1 标识与顺序

- 每个角色有唯一标识 `playerid`（字符串）。
- 座位用 `seatNum` 记录，未设置时为 `0`（`noname/library/element/player.js:2429`）。`_status.seatNumSettled` 表示本局座位号已确定。
- 座次关系有三套：
  - `next` / `previous`：**当前存活角色的环**。角色死亡时会把 `previous.next` 与 `next.previous` 直接相连，因此死亡角色不在环上（`content.ts:12509`）。
  - `nextSeat`：**包含死亡角色在内的固定座次环**，用于"按座次顺序"遍历（`gameEvent.ts:630`）。
  - `game.players` / `game.dead`：在场角色表与死亡角色表。死亡的角色从 `game.players` 移除、加入 `game.dead`（`content.ts:12511`）。

> 结算顺序里出现的"按座次"，默认指 `sortBySeat`/`nextSeat` 这一套；它会把死亡角色算进遍历，但不一定算进距离。距离的计算见 §5.2。

### 2.2 体力与护甲

- `hp`：体力值；`maxHp`：体力上限。
- 读取体力有两个口径：`getHp()` 返回 `max(0, hp)`，`getHp(true)` 返回原始值（`player.js:3271`）。**绝大多数规则读的是钳到 0 的值**，因此"体力为负"只在少数直接读 `player.hp` 的地方可见。
- `getDamagedHp()` = `maxHp - getHp()`（`player.js:3282`），即"已损失的体力"。
- `hujia`：护甲，独立于体力的伤害吸收值，默认 `0`。护甲不是官方概念；本规则集范围内没有任何标包/军争牌会给予护甲，但它参与伤害结算（见 [07 伤害](./07-damage-and-life.md) §2.4）。
- `storage.nohp` 为真时，角色被视为"无体力"：`isDamaged()` 恒假、`isHealthy()` 恒真（`player.js:13072`）。这是给无体力条的特殊角色用的，身份场不会出现。

### 2.3 生死与离场

四个状态彼此独立，不要混用：

| 状态 | 判定 | 含义 |
| --- | --- | --- |
| 存活 | `isAlive()` = 没有 `dead` 类 | 濒死角色**仍然存活** |
| 死亡 | `isDead()` = 有 `dead` 类 | 已进入死亡结算并移出 `game.players` |
| 濒死 | `isDying()` = 在 `_status.dying` 中且 `hp <= 0` 且存活 | 正在求桃 |
| 离开游戏 | `isOut()` = 有 `out` 类 | 角色牌仍在，但不参与流程 |
| 在场 | `isIn()` = 非死亡、非离场、非 `removed` | 可以正常行动 |

（依据：`player.js:13056`、`13059`、`13069`、`13277`、`13289`）

`removed` 是"角色被移出游戏"的标记，与 `out` 不同：`out` 是"离开游戏但仍算角色"，`removed` 是彻底移除，`isIn()` 两者都排除。

### 2.4 状态标记

- **翻面**：`isTurnedOver()`，有 `turnedover` 类。翻面角色在自己的回合开始时被翻回，并跳过该回合（见 [03 回合](./03-turn-and-phase.md) §5）。
- **横置**：`isLinked()`，有 `linked` 或 `linked2` 类。横置是属性伤害传导的状态（见 [07 伤害](./07-damage-and-life.md) §5）。
- **势力**：`group`，取值 `wei/shu/wu/qun/jin/shen`，另有若干扩展包势力（`library/index.js:13392`）。势力不影响标包/军争的任何结算，只影响身份场的选将展示与"势力"相关技能。

### 2.5 技能、标记、历史

- 技能集合分四层：`skills`（常驻）、`additionalSkills`（附加）、`hiddenSkills`（暗置）、`tempSkills`（临时，带过期条件）。实际可用技能是四层合并后再 `game.expandSkills()` 展开 `group`/`subSkill` 的结果。
- `player.storage`：技能私有存储。以 `temp_ban_` 开头的键是"临时禁用某技能"的约定（`library/index.js:10753`）。
- `player.marks` / `addMark` / `markSkill`：显示用的标记，**不参与规则**；真正影响规则的是 `storage` 与 `gaintag`。
- `player.getHistory(key)`：当前阶段的行动历史（`useCard`、`respond`、`damage`、`sourceDamage`、`gain`、`lose`、`skipped`、`custom` 等）。每个 `phase` 事件开始时压入一层新记录（`content.ts:4718`），因此"本阶段"= 当前层。
- `player.getStat()`：统计层，与历史同步分层；"本回合"通常读它或读 `isRound/isMe/isSkipped` 标记。
- `game.getGlobalHistory(key)`：全局历史，每次 `phase` 事件压入新层（`content.ts:4710`）。

> 判断"本回合/本阶段/本轮/本局"时，代码并不使用统一的计时器，而是读上述分层历史的层数与层上的标记（`isRound`、`isMe`、`isSkipped`）。具体口径见 [08 技能](./08-skill.md) §6。

## 3. 牌

### 3.1 实体牌与虚拟牌

无名杀里"牌"有三个不同层次，混用是理解错规则的头号原因：

| 层次 | 标识 | 说明 |
| --- | --- | --- |
| 实体牌 | `Card`（有 `cardid`，在某个 DOM 区域里） | 牌堆、手牌、装备区、判定区里的那张实物 |
| 虚拟牌 | `VCard`（`{ name, suit, number, nature, cards, ... }`） | 结算时"被当作"的那张牌；`cards` 指向它的实体子牌 |
| 卡牌信息 | `lib.card[name]` | 牌名对应的行为定义（能否使用、目标、效果内容） |

- `get.autoViewAs(card, cards)` 把"实体牌 + 子牌集合"包装成虚拟牌；`viewAs` 为真的虚拟牌在结算中以虚拟牌的面目出现，但**子牌仍是实体牌**。
- 一张虚拟牌可以没有子牌（`cards` 为空），此时是"纯虚拟牌"，例如技能直接视为使用一张【杀】。
- 反过来，多张实体牌可以合成一张虚拟牌（【丈八蛇矛】两张手牌当【杀】），此时虚拟牌的牌面信息（花色、点数、属性）由 `get.autoViewAs` 按规则合成，而不是取某一张子牌。

依据：`noname/get/index.js:1142`（`autoViewAs`）、`noname/library/element/vcard.js`、`typings/Card.d.ts:53`。

### 3.2 牌面信息

| 字段 | 取值 | 读取函数 |
| --- | --- | --- |
| 牌名 | 如 `sha`、`shan`、`wuxie` | `get.name(card)` |
| 花色 | `spade`/`club`/`heart`/`diamond` | `get.suit(card)` |
| 点数 | 1–13（A=1，J=11，Q=12，K=13） | `get.number(card)` |
| 颜色 | `red`/`black` | `get.color(card)` |
| 类别 | `basic`/`trick`/`delay`/`equip` | `get.type(card)` |
| 子类别 | 装备位 `equip1`–`equip6` | `get.subtype(card)` |
| 属性 | `fire`/`thunder`/`ice`/`stab`/`poison`/`kami`，可用 `\|` 连接多个 | `get.nature(card)`、`get.natureList(card)` |

（依据：`noname/get/index.js:3359`、`3436`、`3502`、`3466`、`3394`、`3540`）

装备位含义：`equip1` 武器、`equip2` 防具、`equip3` 防御马、`equip4` 进攻马、`equip5` 宝物、`equip6` 特殊装备（`typings/Card.d.ts:252`）。

> "颜色"不等于"花色"：颜色由花色决定（♥♦ 红，♠♣ 黑），但 `get.color` 会经过 `mod` 修正，因此存在"红桃但视为黑色"的情况。

### 3.3 卡牌信息（`lib.card[name]`）

一张牌的行为由这些字段决定（只列与结算相关的）：

| 字段 | 作用 |
| --- | --- |
| `type` / `subtype` | 类别与装备位 |
| `enable` | 这张牌能否被使用（`false`/`true`/函数） |
| `filterTarget` | 目标合法性 |
| `selectTarget` | 目标数范围 |
| `range` / `outrange` | 距离限制（见 §5.2） |
| `usable` / `updateUsable` | 使用次数限制与重置时点 |
| `notarget` | 无目标牌（如【无懈可击】） |
| `multitarget` | 多目标同时结算 |
| `singleCard` | "单卡多目标"（如【借刀杀人】） |
| `content` | 效果结算的 content |
| `contentBefore` / `contentAfter` | 效果前/后的额外结算 |
| `judge` / `judge2` | 判定结果换算 |
| `wuxieable` | 能否被【无懈可击】响应 |
| `distance` | 装备提供的距离/攻击范围修正 |

完整的类型说明见 `typings/Card.d.ts`；本文在 [05](./05-use-and-respond.md)、[11](./11-trick-cards.md)、[12](./12-equip-cards.md) 中按需展开。

### 3.4 判定函数

延时锦囊与需要判定的牌在 `lib.card[name]` 上提供 `judge(card)`：输入判定牌，返回一个数值，判定流程用它决定结果（`get.judge`，`noname/get/index.js:3658`）。例如【乐不思蜀】的 `judge` 在 ♥ 时返回 1，否则返回 0（`card/standard.js:3163`）。

`judge` 与 `judge2` 的区别见 [06 判定](./06-judge.md) §4。

## 4. 区域

### 4.1 角色区域

`get.position(card)` 返回单字符区域码：

| 码 | 区域 | 说明 |
| --- | --- | --- |
| `h` | 手牌 | 角色手牌 |
| `e` | 装备区 | 已装备的牌 |
| `j` | 判定区 | 延时锦囊 |
| `x` | 扩展区 | 置于武将牌上/旁的牌（如标记牌） |
| `s` | 特殊区 | 两种用途：`ui.special`（结算中临时存放），以及手牌区里带 `glows` 类的牌（如【木牛流马】下的辎牌） |

（依据：`noname/get/index.js:3905`、`player.js:5274`）

### 4.2 公共区域

| 码 | 区域 | 说明 |
| --- | --- | --- |
| `c` | 牌堆 | `ui.cardPile`，摸牌来源 |
| `d` | 弃牌堆 | `ui.discardPile` |
| `o` | 处理区 | `ui.ordering`；使用/打出的牌在结算期间停留于此，结算结束后才进入弃牌堆 |

（依据：`noname/get/index.js:3932`、`game/index.js:1486`）

### 4.3 所有权

- `get.owner(card)` 按牌的当前位置推断拥有者：在 `h/e/j/x/s` 中归该角色，在 `c/d/o` 中无主（返回 `false`）。
- 判定区的牌有一个特例：`get.owner(card, "judge")` 用于"判定区牌的归属"，即判定区所属角色（`content.ts:11251`）。
- "你的牌"在规则上等价于"位于你 `h/e/j/x/s` 区域中的牌"；`player.getCards(position, filter)` 按这个口径取牌。

> 【顺手牵羊】"获得其区域里的一张牌"取的是 `h/e/j` 三区（见 [11 锦囊](./11-trick-cards.md)），而"你的牌"在牌面文字里通常只指 `h/e`。两者不要混为一谈。

## 5. 数值

### 5.1 体力相关

- 体力变化只有四种入口：`damage`（伤害，见 07）、`recover`（回复）、`loseHp`（失去体力）、`changeHp`（直接改，内部使用）。
- 回复会被钳制：`recover` 的 `num` 先被压到 `maxHp - hp`（`content.ts:12232`）。
- 体力上限变化：`loseMaxHp` / `gainMaxHp`。体力上限降到 0 或以下时角色直接死亡（`content.ts:12309`）。
- `changeHp` 会把 `hp` 钳到不超过 `maxHp`，但不钳下界，因此 `hp` 可以是负数（`content.ts:12342`）。

### 5.2 距离与攻击范围

距离有四种口径，口径不同结果可能不同：

| 口径 | 含义 | 是否含装备修正 |
| --- | --- | --- |
| `global`（默认） | 座位距离，取顺/逆时针较小值 | 含（`globalFrom`/`globalTo`） |
| `attack` | 攻击距离：`global` 再加 `attackFrom`/`attackTo` | 含 |
| `pure` / `raw` | 纯座位距离，含顺逆时针取小与横置等状态，不含任何修正 | 不含 |
| `absolute` | 顺座次单向计数，不取小 | 不含 |

计数规则（`noname/get/index.js:3665`）：

1. 自己到自己距离为 `0`；不在场上的角色距离为 `Infinity`。
2. 从 `from` 沿 `nextSeat` 数到 `to`，每经过一个**存活、未离场、无 `undist` 技能、非特殊小角色**的座位，距离 +1，起点为 1。
3. 设 `length` 为参与计算的座位数，取 `n = min(n, length - n)`；若有 `left_hand`/`right_hand` 技能标签则只按对应方向数。
4. 叠加 `globalFrom`/`globalTo` 修正（技能 `mod` 与装备 `distance` 都走这里）。
5. 最终 `Math.max(1, n)`：**距离最小为 1**。

攻击范围（`player.getAttackRange()`，`player.js:12670`）：

- 基础为 `getEquipRange()`：所有武器中 `1 - distance.attackFrom` 的最大值，无武器时为 `1`。
- 再依次经过 `attackRangeBase`、`attackRange`、`attackRangeFinal` 三个 `mod` 修正。

【杀】的距离合法性就是"攻击距离 ≤ 攻击范围"，见 [05](./05-use-and-respond.md) §3.4。

### 5.3 手牌上限

`getHandcardLimit()`：以 `max(hp, 0)` 为基数，依次经过 `maxHandcardBase`、`maxHandcard`、`maxHandcardFinal` 三个 `mod`，最后再取 `max(0, ...)`（`player.js:12782`）。

弃牌阶段实际要弃的张数是 `needsToDiscard()`：手牌数（可排除不计入手牌上限的牌）减去手牌上限，下限 0（`player.js:13650`）。

### 5.4 使用次数

使用次数由统计计数器提供：`player.countUsed(card)` 读 `player.getStat("card")[牌名]`（`player.js:5070`）。该计数在 `useCard` 事件步 0 自增（`content.ts:9979`），并在出牌阶段开始时对 `updateUsable: "phaseUse"` 的牌清零。

- 牌自身的次数上限来自 `lib.card[name].usable`，经 `cardUsable` 这个 `mod` 修正后比较。
- `updateUsable: "phaseUse"` 的牌在出牌阶段开始时把统计清零（`content.ts:5061`）。
- 技能的次数（`usable`）另行统计，见 [08 技能](./08-skill.md) §5。

### 5.5 伤害值

伤害事件上有四个数值：

| 字段 | 含义 |
| --- | --- |
| `num` | 本次实际伤害值；`damageBegin1/2/3` 修改的就是它 |
| `baseDamage` | 基础伤害值，来自 `lib.card[name].baseDamage`，缺省 `1`（`content.ts:9968`） |
| `extraDamage` | 额外伤害值（由技能/装备累加） |
| `original_num` | 修正前的值（部分事件使用） |

## 6. 属性与花色

### 6.1 花色与点数

- 花色：`spade` ♠、`club` ♣、`heart` ♥、`diamond` ♦。
- 点数：1–13，显示时 A、2、…、10、J、Q、K。
- 判定牌的花色点数用 `get.suit` / `get.number` 读取；判定结果可能被 `mod`（如【八卦阵】的改判）改写。

### 6.2 属性（nature）

- 取值：`fire`、`thunder`、`ice`、`stab`、`poison`、`kami`；多属性用 `|` 连接（`lib.natureSeparator`，`library/index.js:13444`）。
- `get.natureList(card)` 返回属性数组；无属性返回空数组。
- 标包与军争只使用 `fire`、`thunder` 两种属性；`ice` 等属性来自其它卡包（标包里有 `icedamage` 这个虚拟牌类型的定义，但没有对应的实体牌）。
- 属性伤害的传导、加成、免疫见 [07 伤害](./07-damage-and-life.md) §5。

## 7. 身份与势力

- **势力**（`group`）：`wei` 魏、`shu` 蜀、`wu` 吴、`qun` 群、`jin` 晋、`shen` 神。势力不参与标包/军争的结算。
- **身份**（`identity`）：身份场专有，标准子模式为 `zhu` 主公、`zhong` 忠臣、`nei` 内奸、`fan` 反贼；子模式另有 `mingzhong` 明忠、`commoner` 平民等。身份影响胜负与奖惩，见 [09 身份场](./09-identity-mode.md)。
- **友方判定**：`isFriendOf` / `isEnemyOf` 由模式给出（身份场按身份关系计算），属于 AI 与部分技能的判定依据，不改变基础结算。

## 8. 动作术语

以下术语在本文中固定使用，含义由无名杀的实现决定：

| 术语 | 含义 | 实现 |
| --- | --- | --- |
| 使用（use） | 声明使用一张牌/技能，选目标，进入处理区，逐个目标结算效果 | `useCard` 事件 + 卡牌 `content` |
| 打出（respond） | 在响应窗口把一张牌放进处理区，不选目标、不结算效果 | `respond` 事件 |
| 响应 | 在"需要打出/使用"的窗口里作出回应；响应成功即视为"打出/使用了对应牌" | `chooseToRespond` / `chooseToUse` |
| 获得（gain） | 牌进入角色手牌；实现为"先从原拥有者手中失去（进入特殊区），再放入手牌" | `player.gain` |
| 失去（lose） | 牌离开角色的某个区域；获得、弃置、置入、交给都会先走失去 | `player.lose` |
| 弃置（discard） | 把角色区域中的牌置入弃牌堆，属于"失去"的一种，会触发"弃置时" | `player.discard` |
| 置入（put/move） | 把牌放入指定区域；不经过"获得"时不会触发获得时点 | `cardsGotoPile`、`lose(..., position)` |
| 交给（give） | 一名角色把牌交给另一名角色；实现为"目标获得这些牌，并记录给予者"，若给予者是原拥有者则先触发失去 | `player.give` → `target.gain` |
| 摸牌（draw） | 从牌堆顶取牌进入手牌 | `player.draw` |
| 展示（reveal） | 把牌暂时公开；需要"亮出"时先移入处理区，事件结束后按记录放回原区域（或按事件指定去向处理） | `showCards` 事件 + `show_map` |
| 观看（view） | 只让指定角色看到牌，不公开 | `choosePlayerCard` 等 |
| 判定（judge） | 从牌堆顶翻出一张判定牌，按 `judge` 函数得出结果，再决定后续 | `judge` 事件 |
| 视为（viewAs） | 把一组牌当作另一张牌使用/打出 | 虚拟牌 |
| 抵消（neutralize） | 使一个已发生的事件不再产生效果（【无懈可击】的核心动作） | `event.neutralize()` |
| 无效（invalid） | 使一张牌/一个效果对某目标不产生影响（如【藤甲】对【南蛮入侵】） | `mod`/`filter` 或 `excluded` |
| 防止（prevent） | 在伤害产生前把伤害值改为 0 或取消该伤害（【白银狮子】的减伤在伤害值上做） | `damageBegin` 系列时机 |
| 跳过（skip） | 跳过阶段/回合 | `player.skip()` / `phaseList` |

> "抵消"与"无效"不同：抵消是**事件级**的（该事件不再执行），无效是**目标级**的（事件对其他目标照常执行）。无懈可击在无名杀里操作的是事件对象，因此它更接近"抵消"；具体到多目标牌，两者的边界见 [11 锦囊](./11-trick-cards.md) 的【无懈可击】一节。

## 9. 本文不定义的术语

- "回合内/回合外""你的回合"：见 [03 回合](./03-turn-and-phase.md)。
- "体力流失""失去体力"：见 [07 伤害](./07-damage-and-life.md) §3。
- "距离 1 以内""攻击范围内"：见 §5.2 与 [05](./05-use-and-respond.md) §3.4。
- "判定区""延时锦囊"：见 [06 判定](./06-judge.md)。
- "明置/暗置"：只影响信息可见性，不影响标包/军争的任何结算；不展开。
