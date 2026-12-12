# 五、使用、目标与响应

本文件描述"打出一张牌"这一动作的完整链路：**选择**（选牌、选目标、校验）→ **使用事件**（进入处理区、逐目标结算）→ **落定**（进入弃牌堆、记账）。

## 1. 两个阶段：选择和执行

无名杀把"使用一张牌"拆成两个事件：

| 阶段 | 事件 | 职责 |
| --- | --- | --- |
| 选择 | `chooseToUse` / `chooseToRespond` | 产出 `result`：选了哪些实体牌、当作什么牌、目标是谁、用了什么技能 |
| 执行 | `useCard` / `respond` | 真正搬运牌、逐目标结算效果、写历史 |

- `chooseToUse` 本身**不做任何牌面结算**，它只负责询问与校验。
- `chooseToUse` 结束后，若 `result.bool` 为真，则调用 `player.useCard(result.used, result.cards, result.targets, result.skill)` 创建使用事件（`player.js:7604`）。
- 若结果里只有技能、没有牌（`!result.card && result.skill`），改走 `player.useSkill`（`player.js:7618`）。
- `chooseToRespond` 的成功结果走 `player.respond(...)` 创建打出事件（`content.ts:5713`）。

> 【疑点】`chooseToUse` 里存在 `if (result.cancel) event.goto(0)` 的分支（`content.ts:5430`），但核心代码中没有任何地方给 `result.cancel` 赋值；取消按钮写入的是 `{ confirm: "cancel", bool: false }`（`ui/click/index.js:3193`）。该分支不可达。

## 2. 使用事件（`useCard`）

### 2.1 时机

`useCard` 是以默认参数创建的事件，因此引擎会触发 `useCardBefore`、`useCardBegin`、`useCardEnd`、`useCardAfter`；同时 content 内部还手动触发一批时机（`content.ts:9757-10486`）：

| 步 | 动作 | 时机 |
| --- | --- | --- |
| 0 | 初始化、写历史、牌离开原区域进入处理区 | `useCard0` |
| 1 | 生成日志 | `useCard1` |
| 2 | 应变 | `yingbian` |
| 3 | — | `useCard2` |
| 4 | — | `useCard` |
| 5 | 目标排序、构造逐目标触发工具 | — |
| 6 | 逐目标 | `useCardToPlayer` |
| 7 | 逐目标 | `useCardToTarget` |
| 8 | 延迟 | — |
| 9 | 逐目标 | `useCardToPlayered` |
| 10 | 逐目标 | `useCardToTargeted` |
| 11 | 轮次计数、`contentBefore` | — |
| 12 | 创建"牌对该目标"的牌事件并执行 | 见 §2.2 |
| 13 | 非多目标则推进到下一个目标 | — |
| 14 | `contentAfter` | — |
| 15 | 若未达效果轮数则回到 11；否则 | `useCardEffectEnd` |
| 16 | 写 `event.result` | — |

要点：

- **使用牌的事件本身没有 `useCardTo` 前缀的时机**。`useCardToBefore/Begin/End/After` 是"牌效果事件"（`type = "card"`）才有的（见 §2.2）。
- 步 12 之前，牌已经离开原区域进入处理区（步 0），但目标尚未被告知"你被指定为目标"；`useCardToPlayer` 等四个时机就是逐目标的前置通知。
- `useCard` 步 0 会设置 `forceDie = true`（除非牌信息 `noForceDie`），因此**使用者中途死亡不会中断已开始的用牌结算**（`content.ts:9766`）。

### 2.2 牌效果事件

步 12 为每个目标创建一个名为**牌名**的事件（如 `sha`、`nanman`、`wuxie`），`type = "card"`，`target` 是该目标，`targets` 是完整目标表（`content.ts:10345`）。

由于 `type = "card"`，它的自动时机在名字前多一层 `useCardTo` 前缀（`gameEvent.ts:250`）：

```text
useCardToBefore → <牌名>Before → useCardToBegin → <牌名>Begin → content
→ useCardToEnd → <牌名>End → useCardToAfter → <牌名>After
```

因此：

- 监听 `useCardToBegin` 的技能，会在**该目标的效果内容执行前**被询问；【无懈可击】正是挂在这里（见 §7）。
- 监听 `<牌名>Begin`（如 `shaBegin`）的技能，看到的是"这张牌对这个目标即将生效"。
- 被排除的目标不会创建牌事件，而是创建空事件 `useCardToExcluded`；被 `ignoreTarget` 忽略的目标创建 `useCardToIgnored`（`content.ts:10318-10344`）。

### 2.3 多目标：逐个还是同时

由 `lib.card[name].multitarget` 决定：

- **没有 `multitarget`（标包/军争的全部牌）**：逐个目标结算。步 13 在 `num < targets.length - 1` 时 `num++` 并回到步 12，因此**每个目标各有一个独立的牌事件**，前一个目标完整结算（含濒死、死亡）后，才开始下一个。
- **`multitarget: true`**：所有目标共用一个牌事件，牌的效果内容一次处理全部目标。
- `effectCount`（缺省 1）表示"整张牌的效果轮数"：步 15 在 `effectedCount < effectCount` 时回到步 11，把全部目标再结算一轮。

> 官方对照：官方"使用结算"也是逐个目标循环（对当前目标使用结算开始时 → 生效前 → 生效时 → 生效后），一张牌同一时间只结算一个目标（官方 2.4、1.结算原则）。无名杀的逐目标结构与之一致；`multitarget` 是无名杀额外的"一次结算全部目标"机制，标包/军争不使用。

标包与军争中**没有任何牌设置 `multitarget: true`**——包括【南蛮入侵】【万箭齐发】【桃园结义】【五谷丰登】这些"群体牌"，它们都是逐个目标结算的。

### 2.4 结算顺序

- 非多目标且目标多于 1 时，`targets` 按座次排序，起点为 `_status.currentPhase`（当前回合角色），没有则用使用者（`content.ts:10137`）。
- 牌信息 `fixedSeat` 为真时不排序。
- 牌信息 `reverseOrder` 只在 1v1 模式且目标多于 1 时生效（询问使用者选择顺/逆时针），**其它模式下该字段无效**。标包的【南蛮入侵】【万箭齐发】声明了 `reverseOrder: true`，但在身份场不起作用。

### 2.5 目标中途失效

轮到某目标时，若该目标已死亡（且牌信息无 `deadTarget`）、已离场（且无 `includeOut`）、或已 `removed`，则该目标**不创建牌事件**，直接推进到下一个（`content.ts:10309`）。

若目标被加入 `event.excluded`，创建空事件 `useCardToExcluded`（效果不执行，但"被指定为目标"的时机仍触发）。若 `info.ignoreTarget(card, player, target)` 为真，创建 `useCardToIgnored`。

## 3. 合法性

### 3.1 只在校验选择阶段

`player.useCard` / `player.useSkill` **不校验** `filterCard`、`filterTarget`、距离、目标数。合法性完全由调用方（`chooseToUse` 的筛选参数、`chooseUseTarget`、各技能的 `filterCard`/`filterTarget`）保证。

因此：直接调用 `player.useCard(...)` 可以产生"非法"的使用。引擎不拦。

### 3.2 牌能否使用

`lib.filter.cardEnabled(card, player, event)`（`library/index.js:10948`）：

1. 若 `card` 是实体牌，先查 `cardEnabled2` mod；有结果即返回。
2. `event === "forceEnable"` 时跳过牌自身的 `enable`，只看 `cardEnabled` mod，缺省 `true`。
3. 否则取 `lib.card[card.name].enable`：不存在 → `false`；布尔 → 直接返回；函数 → 以 `(card, player, event)` 调用。

要点：

- **没有 `enable` 的牌（【闪】【无懈可击】等）不能作为普通牌"使用"**，只能以 `"forceEnable"` 的方式被要求使用（如【杀】要求使用【闪】）。
- 【桃】的 `enable` 是 `player.isDamaged()`，即未受伤时不能使用。
- `"forceEnable"` 是"响应式使用"的唯一入口。

### 3.3 使用次数

`lib.filter.cardUsable(card, player, event)`（`library/index.js:11075`）：

1. 事件是 `chooseToUse_button` 时改用父事件；
2. 若 `player !== event.player` → 直接 `true`（不限制别人）；
3. 若 `info.updateUsable === "phaseUse"`：只有"当前事件的父事件是 `phaseUse` 且该阶段属于本人"时才真正检查，其余情况 → `true`；
4. 取 `info.usable`（可为函数）→ 经 `cardUsable` mod 修正；
5. 不是数字 → 不限次数；
6. 判定 `player.countUsed(card) < num`；
7. 即使已达上限，只要场上有角色满足 `cardUsableTarget` mod，仍返回 `true`（用于"突破次数上限额外指定目标"）。

`countUsed` 读 `player.getStat("card")[牌名]`（`player.js:5070`），该计数在 `useCard` 步 0 按**虚拟牌名**自增（`content.ts:9979`），且受 `addCount !== false` 控制。

重置时点：

- 每个角色回合开始时，**所有角色**的 `stat` 与 `actionHistory` 都会压入新的一层（`content.ts:4718`）。因此"使用次数"的统计窗口是"当前回合开始至今"，与是谁的回合无关。
- 出牌阶段开始时，`updateUsable: "phaseUse"` 的牌名计数被置 0（`content.ts:5061`）。

> 说明：`updateUsable: "phaseUse"` 的实际效果是"在非本人出牌阶段的上下文里**跳过次数检查**"。这与官方"【杀】出牌阶段限一次"一致——限制本来就只作用于出牌阶段内的使用（官方 5、4.1），所以这不是偏差；它的副作用是"计数记在当前回合那一层"，只影响回合外的统计口径。
>
> 【疑点】`content.ts:5056` 在遍历 `stat.card` 时声明了一个从不使用的 `const bool = false;`，是死代码。

### 3.4 目标合法性

有四个层层叠加的函数，区别在于检查哪些东西：

| 函数 | 检查内容 |
| --- | --- |
| `targetEnabledx` | `deadTarget`/`includeOut`/`removed` → 若处于 `chooseToUse` 的默认筛牌框架则要求 `cardEnabled` && `cardUsable` → `addCount_extra` 时要求 `cardUsable2` 或 `cardUsableTarget` → `singleCard` 追加目标用 `filterAddedTarget` → 最后 `targetEnabled` |
| `targetEnabled` | `deadTarget`/`includeOut`/`removed` → `playerEnabled` mod → `targetEnabled` mod → `info.filterTarget` |
| `targetEnabled2` | `targetEnabled` 通过即真；否则在 mod 未否决的前提下看 `info.modTarget` |
| `targetEnabled3` | 只看 `info.filterTarget` 与 `info.modTarget`，完全跳过 mod |

（`library/index.js:11240-11384`）

默认的牌目标筛选是：

```js
lib.filter.filterTarget = targetEnabledx(card, player, target) && targetInRange(card, player, target)
```

（`library/index.js:11463`）

玩家侧的判定（`player.canUse`，`player.js:10789`）顺序是：`info.multicheck` → `cardEnabled` → （`includecard` 时）`cardUsable` → （`distance !== false` 时）`targetInRange` → `targetEnabledx` 或 `targetEnabled`。

### 3.5 距离

`lib.filter.targetInRange(card, player, target)`（`library/index.js:11393`）：

1. 牌信息既无 `range` 也无 `outrange` → 恒真（该牌不受距离限制）；
2. `targetInRange` mod：布尔直接决定，数字作为额外距离；
3. `range` 是函数 → 直接调用，返回其布尔值；
4. 使用者或目标有 `undist` 技能 → `false`；
5. `range` 是对象时：
   - `range.attack`：要求 `attackDistance - attackRange < range.attack`；
   - 其它键：要求 `get.distance(..., 键名) <= range[键]`；
6. `outrange` 用相反的不等式。

【杀】不使用 `range` 对象，而是：

```js
range(card, player, target) { return player.inRange(target); }
```

（`card/standard.js:108`）

`player.inRange(to)` 的判定是"攻击距离 `m <= 攻击范围"`（`player.js:3151`、`3254`），其中 `m` 由座位距离叠加 `globalFrom/globalTo/attackFrom/attackTo` 与装备的 `distance` 得到。它支持 `inRange`/`inRangeOf` 两个 mod，这是 `get.distance` 没有的。

> 【疑点】引擎里有两套并行的距离实现：`get.distance`（`get/index.js:3665`）与 `player.inRange`（`player.js:3151`）。两者对 `attackTo` 的处理不同：`inRange` 会叠加装备的 `attackTo`，`get.distance` 的那段代码引用了一个尚未声明的变量 `m`（`get/index.js:3755`），实际不会生效。标包/军争没有牌使用 `attackTo`，所以暂不可观察。

### 3.6 目标数

`lib.filter.selectTarget(card, player)`（`library/index.js:11536`）：

- 未定义 `selectTarget`：没有 `filterTarget` → `[0, 0]`；有 `filterTarget` → `[1, 1]`。
- 数字 → `[n, n]`；`select` 类型 → 原样；函数 → 调用后若是数字转 `[n, n]`。
- 结果会被 `selectTarget` mod 就地修改。
- 牌带 `singleCard` 且有 `filterAddedTarget` → 上下限各翻倍。

`range[1] <= -1`（如 `selectTarget: -1`）在 `chooseUseTarget` 中被解释为"目标不由玩家挑选，直接把默认目标表里所有通过筛选的角色作为全部目标"（`content.ts:2648`）。标包的群体牌就是这样实现的。

### 3.7 "确定"的成立条件

`game.check` / `game.Check`（`noname/game/check.js`）：

- 选牌数上下限来自 `get.select(event.selectCard)`，目标数来自 `get.select(event.selectTarget)`。
- 当上下限不等或下限大于 1 时关闭自动确定。
- `cardRequired`/`targetRequired` 为真时，选中数必须大于 0；否则选中数小于下限即不成立——但当 `event.forced` 为真且没有任何可选项时允许确定。
- 牌的"可选"判定固定包含 `lib.filter.cardRespondable`（非 `chooseToRespond` 时恒真）。
- 目标的"可选"判定包含"离场且未要求 `includeOut` 则不可选"与 `event.filterTarget`。

## 4. 虚拟牌与转化

### 4.1 两种构造方式

- **直接使用实体牌**：`result.card = get.autoViewAs(result.cards[0])`，即把第一张实体牌包成 `isCard` 为真的 `VCard`（`ui/click/index.js:3148`）。
- **技能转化**：选中带 `viewAs` 的技能后，`result.card` 由 `viewAs` 生成；`viewAs` 是函数时以所选实体牌为参数调用，返回字符串则视为 `{ name }`；缺 `suit`/`number` 且只选了一张实体牌时用该牌补齐（`ui/click/index.js:3109-3141`）。

`player.useCard` 内部再执行一次 `next.card = get.autoViewAs(next.card, next.cards)`，把本次使用的实体牌列表绑定到虚拟牌（`player.js:7729`）。

### 4.2 牌面信息取哪个

| 信息 | 取值规则 |
| --- | --- |
| 牌名 | 虚拟牌的 `name`；`get.name(card, player)` 只在"指定了玩家或该牌位于手牌区"时才套 `cardname` mod |
| 花色 | 虚拟牌有 `suit` 用它；否则若组成牌恰好 1 张，取该张；多于 1 张返回 `"none"` |
| 点数 | 虚拟牌有 `number` 用它；否则若组成牌恰好 1 张，取该张；否则 `null` |
| 属性 | 虚拟牌的 `nature`；多属性用 `\|` 连接 |

（`get/index.js:3421`、`3436`、`3502`、`3540`）

> 【疑点】多张实体牌转化出的虚拟牌，若 `viewAs` 没有显式给出花色/点数，则 `get.suit` 返回 `"none"`、`get.number` 返回 `null`。这意味着"两张手牌当【杀】"这类转化在某些判定（如颜色/点数比较）中没有确定的牌面。
>
> 【疑点】`VCard` 构造函数把 `cards` 默认成空数组，导致"纯虚拟牌"再被 `get.autoViewAs(vcard, 实体牌)` 包装时不会从实体牌反推牌面（`vcard.js:77`）。

### 4.3 转化框架（`backup`）

`chooseToUse`/`chooseToRespond` 中选中带 `chooseButton` 或 `precontent` 的技能时，事件会把当前的筛选字段备份到 `_backup`，再用技能的 `filterButton`/`selectButton`/`filterTarget`/`selectTarget`/`filterCard`/`selectCard`/`position` 覆盖，然后 `goto(0)` 重新开始选择。这就是"先选技能、再选转化材料"的实现（`gameEvent.ts:763`、`content.ts:5385`）。

`backup` 同时装上 `filterOk`：最终虚拟牌必须仍能通过备份下来的原 `filterCard`，否则不能确定。

## 5. 响应

### 5.1 两种响应：使用 vs 打出

| 响应方式 | 事件 | 记账 | 典型例子 |
| --- | --- | --- | --- |
| 使用响应 | `useCard` | 写 `stat.card` 与 `useCard` 历史 | 【杀】要求目标**使用**【闪】 |
| 打出响应 | `respond` | 只写 `actionHistory.respond`，不写 `stat.card` | 【万箭齐发】要求目标**打出**【闪】 |

（`card/standard.js:165`、`1707`，`content.ts:10984`）

因此：

- **同一张【闪】，对【杀】是"使用"，对【万箭齐发】是"打出"**：前者消耗【闪】的使用次数（虽然【闪】的 `usable` 未定义，实际不限制），后者完全不计次数；两者写入不同的历史。
- 打出不触发 `stat.card`，因此"本回合使用过几张【闪】"这类统计不包含打出的【闪】。

### 5.2 响应的默认约束

- `chooseToRespond` 的默认 `filterCard` 是 `lib.filter.all`（不看牌名、不看 `enable`、不看次数），牌名约束必须由调用方给出（`player.js:5933`）。
- `position` 被无条件写成 `"hs"`：打出牌只能来自手牌区或装备区，传入其它 `position` 会被覆盖（`player.js:5968`）。
- `ai` 缺省为 `get.unuseful2`。
- 结果转成 `respond` 事件时，若上层是 `type === "card"` 的事件，会设 `respondTo = [上层事件的 player, 上层事件的 card]`（`content.ts:5713`）。

### 5.3 响应失败

"响应失败"在引擎层只是一个 `result.bool` 为假的返回值，`respond` 事件根本不会被创建。失败后果由发起方牌自己实现：

- 【杀】：未使用【闪】→ 触发 `shaHit` → 造成伤害；
- 【决斗】：未打出【杀】→ 该方受到伤害；
- 【南蛮入侵】【万箭齐发】：未打出对应牌 → 受到伤害。

玩家"取消选择"与"没有可响应的牌"在引擎层不可区分（都是 `bool: false`）。

### 5.4 "有没有牌可响应"的判定

`lib.respondMap` 登记了"什么牌需要什么响应牌"：`sha → [shan]`、`wanjian → [shan]`、`juedou → [sha]`、`nanman → [sha]`、`jiedao → [sha]`、`trick → [wuxie]` 等（`library/index.js:889`）。`get.canRespond(card)` 查这个表。

`player.hasSha("respond")` / `hasShan("respond")`：手牌或装备区有同名牌 → 真；有【虎符】→ 真；【鱼肠剑】对【杀】也认；否则查 `respondSha`/`respondShan` 技能标签与可用牌（`player.js:13916`）。

## 6. 抵消：【无懈可击】

### 6.1 询问时机

无懈由常驻全局技能 `_wuxie` 发起，触发时机是 `player: ["useCardToBegin", "phaseJudge"]`，`priority: 5`、`forced`、`forceDie`（`card/standard.js:4226`）。

- 对普通锦囊：挂在"牌对某目标的牌事件"的 `useCardToBegin` 上，因此**逐目标询问**；`multitarget` 牌一次覆盖全部目标，只问一次。
- 对判定区的延时锦囊：挂在判定阶段的 `phaseJudge` 时机上，在判定发生前询问。

### 6.2 什么牌能被无懈

满足以下任一即**不**询问：

- 牌自身 `storage.nowuxie` 为真；
- 牌信息 `wuxieable === false`；
- 非判定场景下：`useCard` 事件带 `nowuxie`、使用者有 `playernowuxie` 标签、或（牌不是锦囊且 `wuxieable` 不为真）。

因此：

- 【杀】【闪】【桃】、装备牌都不能被无懈；
- **延时锦囊的"使用"不能被无懈**，因为 `get.type` 对延时锦囊返回 `"delay"` 而非 `"trick"`；只有它之后在判定阶段被触发时可以无懈（见 §6.5）。

### 6.3 询问谁、按什么顺序

- 候选者 = 场上"无懈相关 mod 未否决"且 `hasWuxie()` 为真的角色（`card/standard.js:4463`）。
- 名单按座次排序，起点为 `_status.currentPhase`。
- 逐个询问 `chooseToUse`，`filterCard` 只允许牌名为【无懈可击】且 `cardEnabled(..., "forceEnable")`。
- 有人在名单中给出 `bool` 为真的结果 → 记录并跳出询问；名单空 → 结束。
- 非联机时这个 `chooseToUse` 带 `nouse = true`，只选不用；真正的使用由 `_wuxie` 后续步骤执行。

### 6.4 无效的是什么

无懈的 content 取 `event.getParent(2)._trigger`，即被无懈的**牌效果事件**，对其调用 `neutralize()`（`card/standard.js:3131`）：

- `neutralize()` 把事件标记为 `_neutralized`，触发 `eventNeutralized`，然后 `untrigger()` + `finish()`。
- `untrigger()` 把 `_triggered` 置 5，因此该牌效果事件**跳过 content**，且因为 `_triggered` 不是 2/3，`End`/`After` 系列时机也不会触发；但 `useCardToBefore`、`<牌名>Before`、`useCardToBegin`、`<牌名>Begin` 已经触发过了。
- 被无懈的是"这张牌对这个目标的一次结算"，不是整张牌，也不是牌本身。多目标牌的其他目标照常结算。

> 官方对照：官方【无懈可击】是"每当锦囊牌对其一个目标生效前……抵消此牌"，即逐目标抵消（官方 5）；无名杀按"牌效果事件 = 牌×目标"来 `neutralize`，与之一致。官方多层无懈同样通过"对无懈本身使用无懈"实现，无名杀用事件嵌套自然得到同样的效果。

### 6.5 判定区的无懈

判定一个延时锦囊时：

1. 牌先被移入处理区；
2. 触发 `phaseJudge`（此时可被无懈）；
3. 若无懈命中：`untrigger("currentOnly")` + 显式 `cancelled = true`（`card/standard.js:3133`）；
4. 判定阶段看到 `cancelled` 为真 → 不执行 `player.judge`，若该牌有 `cancel` 则执行它，否则什么都不做。

`untrigger("currentOnly")` 不把 `_triggered` 置 5，因此 `phaseJudge` 事件继续按自己的步骤走，只是跳过了判定。

### 6.6 多层无懈

【无懈可击】本身是锦囊，其"对目标结算"的牌事件同样会触发 `useCardToBegin`，因此可以被再无懈，层数没有上限。

- 后使用的无懈使命中的那个牌事件 `finish()`；如果命中的是前一张【无懈可击】的牌事件，则前一张无懈不会执行 content，也就不会去 `neutralize` 它原本要抵消的牌——于是原牌恢复生效。
- 代码里维护了一个 `state`（1/-1），沿父链以 5 层为步长回溯 `_wuxie` 事件并逐层取反（`card/standard.js:4287`）。

> 【疑点】`state` 只用于提示文本与 AI 权重，不参与 `neutralize` 的实际判定。也就是说"当前是奇数层还是偶数层"只影响显示和 AI，不影响结算本身；实际生效与否完全由事件嵌套自然决定。

### 6.7 国战"对势力使用"

仅国战模式、牌带 `guo` 标签、非判定、非无懈、且目标数大于 1 时，会在使用前询问"对单体/对势力"。选"对势力"时除了 `neutralize()`，还会把"被无懈牌的目标的所有友方"加入原 `useCard` 事件的 `excluded`，这些角色改走 `useCardToExcluded`（`card/standard.js:3125`）。

身份场不涉及此分支。

## 7. 使用之后

### 7.1 出牌 → 处理区 → 弃牌堆

1. `useCard` 步 0：`event.cards` 从各自拥有者的区域移入 `ui.ordering`（处理区）；无主的牌走 `game.cardsGotoOrdering`（`content.ts:10027-10067`）。
2. `lose` 到 `ui.ordering` 时，会在**所属事件**的 `after` 队列挂一个 `orderingDiscard` 事件，并登记 `orderingCards`（`content.ts:11908`）。
3. 使用事件（`useCard`）完全结束后，`orderingDiscard` 把"仍在处理区"的牌置入弃牌堆。
4. `event.noOrdering` 为真时不登记，牌留在处理区。

因此：**牌在使用结算全程停在处理区**，技能可以在结算中途把牌从处理区移走（"抢牌"），被移走的牌不会被 `orderingDiscard` 误弃。

### 7.2 记录

| 记录 | 写入点 | 受什么控制 |
| --- | --- | --- |
| `player.actionHistory[末层].useCard` | `useCard` 步 0 | 总是写 |
| `game.getGlobalHistory().useCard` | `useCard` 步 0 | 总是写 |
| `player.stat[末层].card[牌名]` | `useCard` 步 0 | `addCount !== false` |
| `player.stat[末层].skill[技能]` | `useCard` 步 0 | `event.skill` 且 `addSkillCount !== false` |
| `player.actionHistory[末层].respond` | `respond` content | 总是写 |

（`content.ts:9977-10000`、`10984`）

`addCount: false` 的典型用途是【借刀杀人】要求目标"使用"【杀】：这次使用不消耗使用次数。

> 【疑点】`addCount: false` 只跳过 `stat.card`，**仍然写两处 `useCard` 历史**。因此"本回合使用过【杀】"（读历史）与"本回合还能使用几张【杀】"（读 stat）会因为同一个动作给出不同结论。

## 8. 疑点与不自洽汇总（本章）

| 编号 | 事实 |
| --- | --- |
| U-1 | `result.cancel` 分支不可达（无赋值点）。 |
| U-2 | 【闪】对【杀】是"使用"、对【万箭齐发】是"打出"，两者历史与统计不同。 |
| U-3 | `chooseToRespond` 的 `position` 参数被无条件覆盖为 `"hs"`。 |
| U-4 | `updateUsable: "phaseUse"` 的真实语义是"非本人出牌阶段跳过次数检查"（与官方"出牌阶段限一次"一致，不是偏差）。 |
| U-5 | 所有群体牌都是逐目标结算，没有 `multitarget` 牌。 |
| U-6 | `reverseOrder` 只在 1v1 生效，身份场无效但牌信息仍声明了它。 |
| U-7 | 两套距离实现（`get.distance` / `player.inRange`）行为不完全一致。 |
| U-8 | 多张牌转化的虚拟牌可能没有花色/点数（`"none"` / `null`）。 |
| U-9 | 无懈的 `state` 不参与结算，只影响提示与 AI。 |
| U-10 | `addCount: false` 只跳过 `stat.card`，仍写 `useCard` 历史。 |
| U-11 | 延时锦囊的"使用"不可被无懈，只有其"判定"可被无懈。 |
