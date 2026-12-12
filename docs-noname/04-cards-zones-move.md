# 四、牌区与牌的移动

本文件描述"牌在哪里、怎么移动、移动触发什么"。使用牌与判定的具体流程见 [05](./05-use-and-respond.md) 与 [06](./06-judge.md)。

## 1. 区域

### 1.1 区域由 DOM 决定

牌没有独立的"区域"字段。一张牌在哪个区域，完全由它在 DOM 树中的父节点决定；`get.position(card)` 反查父节点的 `id`/`class`（`noname/get/index.js:3905`）。

这意味着：

- **移动牌 = 换父节点**。所有 `lose`/`gain` 最终都落到 `card.goto(position)` 或 `position.insertBefore/appendChild`。
- `get.position` 读的是"此刻"的 DOM，因此结算中途移动牌会立即改变所有后续读取。

### 1.2 区域清单

| 码 | 区域 | DOM 容器 | 说明 |
| --- | --- | --- | --- |
| `h` | 手牌区 | `player.node.handcards1/2`（无 `glows`） | |
| `s` | 特殊手牌 | 手牌区且带 `glows` 类 | 如【木牛流马】下的辎牌 |
| `e` | 装备区 | `player.node.equips` | |
| `j` | 判定区 | `player.node.judges` | 延时锦囊 |
| `x` | 扩展区 | `player.node.expansions` | 置于武将牌上的牌 |
| `c` | 牌堆 | `ui.cardPile` | |
| `d` | 弃牌堆 | `ui.discardPile` | |
| `s` | 移出游戏 | `ui.special` | **与上面的 `s` 同码不同容器** |
| `o` | 处理区 | `ui.ordering` | 只有 `get.position(card, true)` 才返回 `o` |

> 【疑点】`s` 同时表示"手牌区里的 `glows` 牌"和"`ui.special`（移出游戏）"。`player.getCards("s")` 只遍历手牌区的 `glows` 牌，看不到 `ui.special` 里的牌。因此"位置为 `s`"的牌不一定能被 `getCards("s")` 取出。

### 1.3 处理区的特殊口径

`get.position(card)` 不传第二参时，处理区的牌被判为 **`d`（弃牌堆）**；只有传 `true` 才是 `o`（`get/index.js:3970`）。

后果：

- `card.hasPosition()`（判 `h/e/j/s/x`）对处理区的牌为假；
- `card.isInPile()`（判 `c/d`）对处理区的牌为**真**；
- 需要精确区分的地方都显式传 `true`，例如 `filterInD()` 默认 `pos = "o"`。

> 【疑点】`hasPosition()` 与 `isInPile()` 对同一张处理区牌给出互相矛盾的归类（一个说"不在任何角色区域"，一个说"在弃牌堆里"）。

### 1.4 `destiny`：子牌的"归宿"

虚拟装备/虚拟判定牌的**实体子牌**被搬到 `ui.special`，同时设置 `card.destiny = player.node.equips`（或 `judges`）。此时 `get.position` 优先用 `destiny` 判定区域，于是子牌读作 `e`/`j` 而不是 `s`（`get/index.js:3919`、`player.js:15873`）。

- `card.fix()` 会删掉 `destiny`，之后同一张子牌退化为父节点 `ui.special`，读作 `s`。
- `card.goto()` 设的 `timeout` 在定时器触发后不会被清空，因此只要没人 `fix()`，`destiny` 会一直被采用。

> 【疑点】`goto` 后 500ms 内牌带 `removing` 类：`getCards`/`get.owner` 会跳过它，但 `get.position` 仍按 `destiny` 给出目标区域。这段时间里"位置已有答案"与"算不算某角色区域"不同步。

## 2. 牌主

### 2.1 `get.owner`

牌主 = `game.players + game.dead` 中第一个满足"其手牌/装备/判定/扩展节点是这张牌的父节点"的角色（`get/index.js:4622`）。

- 牌在牌堆/弃牌堆/处理区/移出游戏时**没有牌主**（返回 `undefined`）。
- "原主"不是持久属性，只作为事件参数出现。
- 特例：正在作为判定牌的牌（`player.judging[0]`）会被判给进行判定的角色；`get.owner(card, "judge")` 跳过该特例。

> 【疑点】`get.owner` 从不返回 `false`（只返回 Player 或 `undefined`），但多处代码用 `owner === false` 做分支（如 `content.ts:10035`），该分支恒不可达。

### 2.2 "你的牌"

`player.getCards("hejsx")` 是"你区域内的牌"的完整集合。区域字符按字符串逐字遍历，`h`/`s` 共享一次遍历。

- `countCards` 数的是**实体牌节点**，不数虚拟牌；要数虚拟牌用 `countVCards`。
- 判定区的牌在按牌名匹配时优先用 `card.viewAs` 而不是 `card.name`（`player.js:5279`）。

> 【疑点】`player.getVCards("h")` 恒为空：`vcardsMap.handcards` 只被初始化为 `[]`，核心中从未写入。因此 `countVCards("h")` 恒为 0。

### 2.3 占位牌

装备区里的占位节点有三类：`removing`（正在移动）、`feichu`（被废除的装备栏）、`emptyequip`（空栏）。

- `player.getCards("e")` 用逐个 `classList.contains` 排除这三类。
- `get.owner` 排除它们的写法是 `card.classListContains("removing", "feichu", "emptyequip")`，而 `classListContains` 的实现只检查**第一个参数**（`card.js:940`）。

> 【疑点】因此 `feichu`/`emptyequip` 占位牌会被 `get.owner` 判成"属于该角色"，却被 `getCards("e")` 排除。同一张占位牌在"算不算这个角色的牌"上给出相反答案。

## 3. 移动事件总览

### 3.1 事件与时机

| 事件 | 含义 | 是否触发 `discard` |
| --- | --- | --- |
| `draw` | 摸牌 | 否 |
| `gain` | 获得 | 否 |
| `lose` | 失去 | 否（除非 `type == "discard"`） |
| `discard` | 弃置 | 是 |
| `loseToDiscardpile` | 置入弃牌堆 | 否 |
| `recast` | 重铸 | 否 |
| `equip` | 装备 | 否 |
| `addJudge` | 置入判定区 | 否 |
| `addToExpansion` | 置于武将牌上 | 否 |
| `cardsDiscard` | 直接进弃牌堆（无失去、无弃置） | 否 |

每个事件各自触发 `<name>Before/Begin/End/After`。

- **发牌完成前不触发**：`_status.gameDrawed` 为假时，`lose`/`gain`/`loseAsync`/`equip`/`addJudge`/`addToExpansion` 六类事件不触发任何时机（`gameEvent.ts:466`）。
- 会写入 `game.getGlobalHistory().cardMove` 的只有 `lose`、`cardsDiscard`、`cardsGotoOrdering`、`cardsGotoSpecial`、`cardsGotoPile`；`gain` 只写 `player.getHistory("gain")`。

### 3.2 "失去"不等于"触发失去时"

只有显式创建 `lose` 事件并执行到其内容，才会触发 `loseBefore/loseBegin/loseAfter` 并写入 `player.getHistory("lose")`。

以下路径**不产生 lose 事件**，因此不触发任何"失去时"：

- `game.cardsDiscard` / `cardsGotoOrdering` / `cardsGotoSpecial` / `cardsGotoPile`
- `card.discard()` / `card.goto()` / `card.remove()` / `card.delete()`
- `player.directgain` / `directgains` / `$addToExpansion` / `$equip`

## 4. 失去（`lose`）

### 4.1 入口过滤

`player.lose(...)` 只接受该玩家 `hejsx` 区域内的牌：

- 创建事件时就把不属于该玩家的牌剔除；剔除后为空则移除事件并直接 `resolve`（不产生任何时机）。
- `position` 默认是**弃牌堆**。
- `forceDie = true` 是固定属性（角色死亡后仍继续结算）。

（`player.js:8806-8854`）

### 4.2 步骤

`lose` 的 content 是 6 步：

| 步 | 作用 |
| --- | --- |
| 0 | 仅在父事件是 `discard`/`loseToDiscardpile` 时准备弃牌表现（与结算无关），否则直接返回 |
| 1 | 真正的搬运 + 写历史 + 判定区/牌堆的附带处理 |
| 2 | 逐张处理装备区虚拟牌的 `onLose`（用 `redo` 单张推进） |
| 3 | 执行 `info.onLose` |
| 4 | 公共区（仁库）的 `to*` 处理 |
| 5 | 弃牌表现延迟（与结算无关） |

> 【疑点】步 0 与步 5 的准入条件写法不一致：步 0 是 `(父事件名 != discard || type != discard) && (父事件名 != loseToDiscardpile || type != loseToDiscardpile)`，步 5 是四个 `&&`。当"父事件名"与"type"只有一个匹配时，两步判断相反。

### 4.3 会被剔除的牌

步 1 会再过滤一次"事后仍在 `hejsx` 里的牌"。这与创建期的过滤重复，但过滤时点不同（创建时 vs 执行时）。

### 4.4 去向

| `event.position` | 结果 |
| --- | --- |
| 牌堆且 `insert_card` | 反转 `event.cards` 后逐张插到**牌堆顶** |
| 牌堆 | `appendChild` → **牌堆底** |
| 其它容器 | `card.goto(position)` |
| 空 | `card.remove()` → 无区域 |

（`content.ts:11854-11868`）

此外：

- 进入弃牌堆的牌加入 `_status.discarded`，离开的移除。
- 若牌会被销毁（`_destroy`/`destroyed`/`lib.card[name].destroy`），则不搬运。

> 【疑点】`_status.discarded` 在全仓库只有写入/移除/洗牌时清空，没有任何读取点，因此不构成任何合法性判断——它只是"本回合弃牌堆里有哪些牌"的记号。

### 4.5 虚拟牌解体

若失去的是装备区/判定区的**转化牌节点**，事件会把该节点的 `card[cardSymbol]`（VCard）解体成实体子牌，最终 `event.cards` 变成实体子牌，假节点被 `remove()`（`content.ts:11748`、`11901`）。

- `event.vcard_map` 记录"实体子牌 → 它构成的 VCard"。
- `event.hs/es/js/ss/xs` 是实体牌按来源区域的分组。

### 4.6 装备牌的 `onLose`

只有装备区虚拟牌会走 `onLose`；判定区虚拟牌只做 `removeVirtualJudge`。

> 【疑点】对同时具备 `clearLose: true` 与 `onLose` 的装备（如【木牛流马】），`removeVirtualEquip` 与 lose 步 2/3 会**各创建一次** `lose_<牌名>` 事件，同一 `onLose` 被创建两次。核心不去重，是否正确取决于具体牌自身是否有幂等保护。

## 5. 获得（`gain`）

### 5.1 步骤

| 步 | 作用 |
| --- | --- |
| 0 | 按牌主分组，逐个牌主创建 `lose(..., ui.special, type="gain")` |
| 1 | 过滤被销毁/实际未失去的牌，写 `getHistory("gain")` |
| 2 | 累加 `player.getStat().gain` |
| 3 | 公共区 `from*` 处理 |
| 4 | 清标记、插入手牌 |

### 5.2 分组条件

```js
const owner = get.owner(i, "judge");
if (owner && (owner != player || get.position(i) != "h")) { ... }
```

（`content.ts:11251`）

即：**自己手牌区的牌不会被再次失去**；自己装备区/判定区/扩展区的牌会被失去——这就是"获得自己装备区的牌"的实现方式。

### 5.3 与失去的配对

- `gain` 的失去是**按牌主分组**产生的多个 `lose` 事件，它们被塞进 `gain` 的 `next` 队列，在步 0 结束后、步 1 开始前逐个执行完。
- 步 1 检查"原主是否仍持有该牌"：仍持有则从本次获得里剔除，否则把原主登记为该牌的知情者。

> 【疑点】这段检查只看"原主此刻是否还持有这张牌"，不区分"失去被挡下"与"失去后又被技能放回原主手里"。两种情况都会把该牌从本次获得中剔除，且都不执行 `addKnower`，因此"获得失败"与"获得后又被抢回"在事件层面无法区分。

### 5.4 失败条件

`cards` 不是"全为 Card 的数组"时，步 0 直接 `event.finish()` 并打印警告——整个 `gain` 事件什么都不做（`content.ts:11280`）。

## 6. 弃置 / 置入 / 交给 / 重铸 / 销毁

### 6.1 弃置（`discard`）

内容 = 写日志 → `player.lose(cards, position, "visible")` → 把该 lose 的 `type` 改为 `"discard"` → 传递 `discarder` → 等 lose 完成 → 触发 `discard` 时机（`content.ts:10903`）。

- `discarder` 与牌主不同时置 `notBySelf`；`discarder` 只作为记录。
- `discardPlayerCard`（"弃置目标的牌"）最终调用的是**目标自己**的 `target.discard(event.cards)`，只把发起者写进 `discarder`。
- "能否被弃置"由 `cardDiscardable`（牌主自己）与 `canBeDiscarded`（第三方）决定，两者都先查 mod，无 mod 时一律 `true`。

### 6.2 置入弃牌堆（`loseToDiscardpile`）

内容 = 日志 → `player.lose(cards, position)` → 传 `insert_index`/`insert_card` → 非 `blank` 时置 `visible = true` → 把 lose 的 `type` 改为 `"loseToDiscardpile"` → 触发时机。

**不触发 `discard`**。这是"置入弃牌堆"与"弃置"在规则上的唯一区别，也是很多"被弃置时"技能不响应的原因。

### 6.3 重铸（`recast`）

默认重铸 = `loseToDiscardpile(cards)` + `draw(cards.length)`，两者都 `log = false`（`player.js:1641`）。

`recast` 内容本身不搬牌，只按顺序触发 `recastingLose` → `recastingLost` → `recast` → `recastingGain` → `recastingGained`。

因此**重铸不是弃置**：不触发 `discard`，只触发 `loseToDiscardpile` 与 `recast`。

### 6.4 交给

"交给"落在**接收方**的 `gain`，并把发起者记为 `giver`：

```js
event.done = target.gain(event.cards, player);
event.done.giver = player;
```

（`content.ts:5897`）

对失去方而言 `type == "gain"`，不是 `"discard"`，因此不触发任何"被弃置"。

### 6.5 直接移动（不产生 `lose`）

| 接口 | 行为 |
| --- | --- |
| `game.cardsDiscard(cards)` | 直接进弃牌堆，无失去、无弃置 |
| `game.cardsGotoOrdering(cards)` | 直接进处理区，并在目标事件上登记 `orderingDiscard` |
| `game.cardsGotoSpecial(cards)` | 直接进 `ui.special` |
| `game.cardsGotoPile(...)` | 直接进牌堆；`triggeronly` 时同步搬牌 |
| `directgain` / `directgains` | 直接插进手牌节点，不产生 `gain` 事件 |

### 6.6 销毁

`card.selfDestroy(event)` 幂等（`_selfDestroyed`）：`fix()` + `delete()`（500ms 后真正移除）+ 写日志 + 调 `info.onDestroy`（`card.js:117`）。

`willBeDestroyed(目标区域, 玩家, 事件)` 的取值优先级：函数 → 技能名（有该技能则不销毁）→ 字符串（与目标区域名相等则销毁）→ 布尔值。

> 【疑点】`willBeDestroyed` 的目标区域参数在不同调用点使用两套命名：`lose` 传 DOM id（`"discardPile"`/`"cardPile"`/`"ordering"`/`"special"`），其它调用点传符号名（`"handcard"`/`"expansion"`/`"equip"`/`"judge"`/`"renku"`）。字符串比较因此可能对不上。

## 7. 批量移动与"同时"

- `player.lose([c1, c2])` 是**一个**事件，所有牌在步 1 内依次处理，`loseBefore/Begin/After` 各只触发一次。
- `player.discard([c1, c2])` 同理只产生一个 `discard` 事件与一个 `lose` 事件。
- `player.gain([c1, c2])` 是**一个** `gain` 事件，但按牌主拆成多个 `lose` 事件。
- "逐张处理"的实现是 `event.redo()`，不是为每张牌单独建事件。

`game.loseAsync(arg)` 专门表示"一次同时失去"：事件固定 `forceDie = true`，自带 `getd/getl/getg`，实际搬牌由调用方在 content 里自行创建子事件。

`getlx === false` 表示"本次失去不对外提供 `getl` 明细"；`relatedEvent` 用来把"这批牌该在哪个事件结束时进弃牌堆"外提到指定事件。

> 【疑点】`getl` 接口在不同事件上有三种返回形态：`lose.getl` 命中时返回**事件自身**、`gain.getl` / `loseAsync.getl` 返回 `{ hs, es, ... }` 结构、`getd` 返回数组。调用方必须自己区分。

## 8. 装备区

### 8.1 装备流程

`player.equip(card)` 只接受实体牌，或"`cards` 恰好全为实体牌"的转化牌；否则事件被移除。内容执行顺序（`content.ts:1018-1242`）：

1. 再次校验；
2. 按牌主分组 `owner.lose(..., ui.special, type="equip")`；
3. 逐张检查会被销毁 / 仍留在 `h/e/j/x` 的牌，命中则整批中止并 `cardsDiscard` 剩余；
4. 装配虚拟牌、`info.prepareEquip`；
5. 选替换对象并让旧装备失去；
6. `addVirtualEquip`、`info.onEquip`；
7. 把 `event.card` 从实体牌改成 VCard。

`equip` 事件固定 `visible = true`。

### 8.2 装备替换

- `player.canEquip` 检查每个装备栏的可用数；`replace` 为假时先扣掉"可被替换的已有装备"。
- `countEquipableSlot` = `max(0, 该栏启用数 - 该栏中不可被替换的装备数)`；`canBeReplaced` 无 mod 时恒真。
- 被顶掉的牌通过 `player.lose(result.cards, "visible").set("type", "equip").set("getlx", false)` 离开装备区，`position` 未指定 → **弃牌堆**。
- 替换产生的失去**不是弃置**（`type == "equip"`，`swapEquip = true`）。

### 8.3 装备区虚拟牌

- 实体装备：牌节点本身进 `node.equips`，VCard 挂在 `card[cardSymbol]` 上。
- 转化装备：新建假节点放进 `node.equips`，设 `isViewAsCard = true`、`viewAs = 牌名`、`cards = 实体子牌`；子牌被 `goto(ui.special)` 且 `destiny = node.equips`。
- 假节点的 `destroyed` 被改写成函数：只有目标区域是 `"equip"` 时才允许销毁（离开装备区时假节点不销毁）。
- `vcardsMap.equips` 存 VCard（假节点），按 `get.equipNum` 排序。

### 8.4 装备技能

装备进场后 `addVirtualEquip` 会调 `addEquipTrigger(card)`，把该装备给的技能注册为触发器；失去时 `removeVirtualEquip` 撤销。

**装备技能是"随装备存在而存在"的技能**，不是角色永久技能；因此装备被弃置/替换/获得后，技能立即消失。这解释了为什么装备区的牌一离开，其效果就停止。

## 9. 判定区

判定区牌的放置与判定流程见 [06 判定](./06-judge.md)。本节只记与移动有关的点：

- `canAddJudge`：判定区被废除 → 否；`lib.card[牌名]` 不存在 → 否；同名且 `!allowDuplicate` → 否；角色 `isOut()` → 否。
- 贴判定后 VCard 推进 `vcardsMap.judges`，假节点插到 `node.judges.firstChild`（**后贴的在最前**）。
- 判定阶段开始后，牌先被移入处理区，再由 `orderingDiscard` 在阶段结束时进弃牌堆。

## 10. 牌堆 / 弃牌堆 / 洗牌 / 摸牌

### 10.1 初始化

开局把 `lib.card.list` 随机排序（`ordered` 为真或 `_status.brawl.orderedPile` 时不排），然后按序 `appendChild` 进 `ui.cardPile`。因此 **`lib.card.list[0]` 位于牌堆顶**（第一个被摸）。

被禁的牌（`bannedcards`）不进入牌堆，除非条目带 `_replaced`。

### 10.2 顶与底

- 牌堆顶 = `ui.cardPile.firstChild`；牌堆底 = `ui.cardPile.lastChild`。
- `get.cards(num)` 从顶部依次取，返回顺序即摸牌顺序；`putBack` 为真时按原顺序插回顶部。
- `get.bottomCards(num)` 从底部取。
- 默认 `lose(cards, ui.cardPile)` 与 `cardsGotoPile(cards)` 都放**牌堆底**；要放顶必须显式 `insert_card` / `"insert"` / `insert_index`。

### 10.3 摸牌

`player.draw(params)`：

- 无参时 `num = 1`；`num <= 0` 时不建事件。
- `source` 缺省取当前事件的 `player`。
- `nodelay` 等价于 `animate = false` + `$draw = true`。
- `"bottom"` 走牌堆底；`drawDeck` 走角色专属牌堆。
- 最终落到 `player.gain`：`visible` 时用 `"gain2"`，否则 `"draw"`。
- `result = { bool: true, cards }`，`cards` 是本次摸到的实体牌。

### 10.4 洗牌与耗尽

`game.washCard()`：牌堆与弃牌堆都空则返回 `false`；否则把牌堆现有牌与弃牌堆牌（跳过 `vanish`）合并、随机排序、再放回牌堆。洗牌会触发 `washCard` 时机。

`get.cards`/`get.bottomCards` 每次取牌前检查牌堆：空则先洗牌；洗完仍空则 `game.over("平局")` 并返回 `[]`。**判定取牌也是 `get.cards()[0]`**，因此"判定时牌堆耗尽"等同摸牌耗尽。

## 11. 虚拟牌与子牌

- `VCard` 是纯数据对象（不继承 DOM）。由实体牌构造时记录 `name/suit/color/number/nature`、`isCard = true`、`cardid`、`storage`（深拷贝）、`skills`，`cards` 为实体数组。
- `get.position(vcard)` 返回其 `cards[0]` 的位置——**虚拟牌的位置就是第一张实体牌的位置**。
- `get.itemtype` 判定"vcard"用 `instanceof VCard || (对象 && name in lib.card)`：任何带合法牌名的普通对象都会被当作虚拟牌。
- `get.autoViewAs(card, cards, owner)` 就是 `new VCard(...)`；单参且已是 VCard 时原样返回，避免无限嵌套（但不阻止多层转化）。

装备/判定区的假节点把 VCard 挂在自己身上（`card[cardSymbol] = VCard`）。**要拿"这张装备到底是什么"必须读 `card[card.cardSymbol]`**，直接读 `card.name` 可能拿到假名。

## 12. 可见性

- 事件级 `visible` 只控制"这张牌是否对所有人公开"以及动画，不改变区域归属。
- `discard` 固定以 `"visible"` 失去（弃置的牌公开）；`loseToDiscardpile` 除 `blank` 外也公开；`equip` 固定公开；`addJudge` 由 `blankCard` 决定。
- 明置手牌 = `gaintag` 中存在以 `visible_` 开头的标记（`eternal_visible_` 也算）。
- `card.isKnownBy(player)`：装备区/判定区的牌 → 必知情；有牌主且（是自己 / 有 `viewHandcard` 标签 / 牌主被自己操控）→ 知情；明置牌 → 知情；再看 `_knowers`。

**可见性在标包/军争中不改变任何结算合法性**，只影响选择界面显示与 AI。唯一例外是"目标手牌全暗且强制选 1 张"时，`gainPlayerCard`/`discardPlayerCard` 直接随机取牌而不是展示给玩家选（`content.ts:8952`）。

## 13. 疑点与不自洽汇总（本章）

| 编号 | 事实 |
| --- | --- |
| M-1 | `s` 同码不同容器（`ui.special` 与 `glows` 手牌），`getCards("s")` 看不到 `ui.special`。 |
| M-2 | 处理区默认读作 `d`，导致 `isInPile()` 为真而 `hasPosition()` 为假。 |
| M-3 | `classListContains` 只检查第一个参数，`feichu`/`emptyequip` 占位牌被 `get.owner` 判成"有主"。 |
| M-4 | `get.owner` 从不返回 `false`，但多处用 `owner === false` 做分支。 |
| M-5 | `lose` 的步 0 与步 5 门槛写法不等价。 |
| M-6 | `clearLose` + `onLose` 的装备会创建两次 `lose_<牌名>` 事件。 |
| M-7 | `getl` 在不同事件上返回三种不同形态。 |
| M-8 | `willBeDestroyed` 的区域参数混用 DOM id 与符号名。 |
| M-9 | `_status.discarded` 只写不读。 |
| M-10 | `getVCards("h")` 恒为空。 |
| M-11 | 获得失败与获得后被抢回不可区分。 |
