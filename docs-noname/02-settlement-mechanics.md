# 二、结算机制

本文件回答"结算怎么跑"：事件是什么、时机从哪来、技能按什么顺序插进来、什么情况下结算被打断。具体事件的结算细节分散在 [03](./03-turn-and-phase.md)–[07](./07-damage-and-life.md)。

## 1. 事件是结算的唯一单位

一次结算 = 一个 `GameEvent`。创建方式只有两种：

```js
game.createEvent(name, trigger, triggerEvent)   // 新建事件，挂到当前事件的 next 链
new lib.element.GameEvent(name, trigger, manager)
```

（`noname/game/index.js:5990`、`noname/library/element/gameEvent.ts:20`）

事件上的关键字段：

| 字段 | 含义 |
| --- | --- |
| `name` | 事件名。它决定"引擎会自动触发哪些时机"（见 §2） |
| `player` | 事件的主要角色。`trigger` 时作为默认起始角色，也是"角色死亡/离场则事件中止"的判断依据 |
| `source` / `target` / `targets` | 来源与目标 |
| `card` / `cards` | 虚拟牌与实体牌 |
| `num` | 通用数值（伤害值、摸牌数、目标数……由事件自己解释） |
| `skill` | 关联技能；有 `skill` 的事件通常是技能结算事件 |
| `content` | 事件的执行体。可以是 async 函数、函数数组、或 `lib.element.content` 里的字符串名 |
| `result` | 事件结果。子事件的 `result` 会回填给父事件 |
| `_triggered` | 触发状态机。`null` 表示"不是触发型事件"，0–5 的含义见 §2 |
| `parent` / `next` / `after` | 事件树关系与调度链（见 §7） |
| `finished` | 是否已结束 |
| `_trigger` / `triggername` | 因果链：本事件是被哪个事件、哪个时机触发的 |

> `content` 里的 `event` 参数就是事件本身；`trigger` 参数是触发它的原始事件（`_trigger`）；`player` 是 `event.player` 的快捷方式。技能 content 的三参数 `(event, trigger, player)` 即由此而来。

### 1.1 content 执行完会自动 `finish()`

数组式 content 的编译器（`ArrayCompiler`）在每一步执行后递增 `step`，当 `step >= content.length` 时**自动调用 `event.finish()`**（`GameEvent/compilers/ArrayCompiler.ts:29-33`）。单 async 函数会被包装成只含一个元素的数组，因此同样适用。

由此产生三个可观察的事实：

1. **content 不需要自己 `finish()`**：正常跑完最后一步，事件自动结束，随后引擎触发 `End`/`After`。
2. **`event.finish()` 只是提前结束**：提前调用会跳过剩余步骤，但仍会走 `_triggered === 2` 分支，因此 `End`/`After` 照常触发。
3. **`event._triggered = null` 是一种"静默结束"**：把状态置空后，事件循环既不走 `_triggered === 2` 的 `End`，也不走 `=== 3` 的 `After`，于是**该事件的 `End`/`After` 全部不触发**。代码用它来表示"这次啥也没发生"（例如回复量为 0 的 `recover`，`content.ts:12256`）。

## 2. 时机的命名规则（最重要的一节）

### 2.1 触发型事件自动产生四个时机

`new GameEvent(name, trigger)` 的 `trigger` 参数默认 `true`。此时 `_triggered = 0`，事件循环按固定顺序推进（`gameEvent.ts:247-292`）：

```text
NameBefore  →  NameBegin  →  content  →  NameEnd  →  NameAfter
```

每次推进都把 `_triggered` 加 1，并用 `await this.trigger(...)` 等待该时机的所有技能结算完。

若在 content 之前就 `finish()`，则 `Begin` 被替换为 `Omitted`，并且**不再触发 `End`/`After`**：

```text
NameBefore  →  NameOmitted  →  （after 链）→ 结束
```

（`gameEvent.ts:279-281`：`_triggered === 1` 且已 finished 时触发 `Omitted` 并把 `_triggered` 置 4；下一轮循环只会处理 `after` 链，随后退出。）

另外两种由中断产生的时机：

- `finish()` 之前若由 `cancel()` 中断 → 额外触发 `NameCancelled`（`gameEvent.ts:685`）。
- 事件启动前被 `player.skip(name)` 跳过 → 只触发 `NameSkipped`，`Before/Begin/content/End/After` 全部不触发（`gameEvent.ts:293-303`）。

因此，对任何一个触发型事件 `X`，可能存在这些时机名：

```text
XBefore, XBegin, X, XEnd, XAfter, XOmitted, XSkipped, XCancelled
```

**注意 `X` 本身不是引擎自动触发的**：它来自事件 content 内部的 `event.trigger(event.name)`（或 `trigger("X")`）。例如准备阶段的 `phaseZhunbei` 就是 content 自己触发的（`content.ts:4930`），而 `phaseZhunbeiBefore/Begin/End/After` 是引擎触发的。这两组时机的先后关系是：

```text
phaseZhunbeiBefore → phaseZhunbeiBegin → phaseZhunbei → phaseZhunbeiEnd → phaseZhunbeiAfter
```

### 2.2 `trigger = false` 的事件没有引擎时机

以 `false` 创建的事件（如 `phase`、`phaseUse`、`trigger`、`arrangeTrigger`、`useCardToTarget` 这类由 `_triggerTo` 建立的逐目标事件）`_triggered` 为 `null`，引擎不会触发任何 `XxxBefore/Begin/End/After`。它们的所有时机都由 content 手动 `trigger(...)`。

典型例子：

- `phase`（回合）：`phaseBefore`、`phaseBeforeStart`、`phaseBeforeEnd`、`phaseBeginStart`、`phaseBegin`、`phaseChange`、`phaseEnd`、`phaseAfter` 全是手动触发。
- `phaseUse`（出牌阶段）：`phaseUseBefore`、`phaseUseBegin`、`phaseUseEnd`、`phaseUseAfter` 全是手动触发。
- `trigger`（技能发动）：技能内容的事件名是**技能名**，而那个事件默认 `trigger = true`，因此每个技能结算本身又有一套 `技能名Before/Begin/End/After`。

> 【疑点】同一个语义位置经常同时存在"引擎后缀"与"内容手动触发"两套时机。例如摸牌阶段既有引擎的 `phaseDrawBegin`，又有内容的 `phaseDrawBegin1`、`phaseDrawBegin2`。二者都能改 `event.num`，但顺序固定为 `phaseDrawBegin` → `phaseDrawBegin1` → `phaseDrawBegin2`。监听哪一个会得到不同的结果。

### 2.3 牌类事件额外触发 `useCardTo*`

`type === "card"` 的事件在每次触发 `XxxBefore/Begin/End/After` 时，会**先**触发一组 `useCardTo` 前缀的时机（`gameEvent.ts:250-253`）：

```js
if (this.type == "card") {
	await this.trigger("useCardTo" + trigger);
}
await this.trigger(this.name + trigger);
```

即对于一张牌的效果事件（`type = "card"`，事件名为牌名，如 `sha`），时序是：

```text
useCardToBefore → shaBefore → useCardToBegin → shaBegin → content → useCardToEnd → shaEnd → useCardToAfter → shaAfter
```

这条规则只对 `type === "card"` 的事件生效。`useCard` 事件本身不是 `type = "card"`（它的 `type` 缺省），所以 `useCard` 没有 `useCardToBefore` 这一套；**牌效果事件**（`sha`、`nanman`、`wuxie` 等）才有。

### 2.4 手动触发

任何 content 都可以调用 `event.trigger("任意名字")` 触发一个时机。手动触发不受"事件名 + 后缀"的约束，名字由调用方决定。使用牌、判定、伤害等流程中的大量时机都是这样来的（见 §3 表）。

## 3. 时机总表（按业务分类）

下表只列"事件流程中实际会出现的时机名"，并给出触发位置。不是全部技能可选择的名字——任何字符串都能被 `trigger()` 触发，但只有出现在这里的名字才会在标准流程中自然发生。

> **口径说明**：`lib.hookmap` 不是静态全集，而是**运行期注册表**——初始为空，只在技能被获得时按 `trigger` 声明登记，且从不删除。因此"某个时机是否被触发"与"是否有技能监听它"是两件事：`event.trigger(name)` 在 `hookmap[name]` 不存在时直接返回 `null`（`gameEvent.ts:487`）。本表的口径是"**事件流程会调用的时机名**"，与 `hookmap` 的当前内容无关。

### 3.1 回合与阶段

| 时机 | 触发点 |
| --- | --- |
| `phaseBefore` | 回合步 0（`content.ts:4668`） |
| `phaseBeforeStart` | 回合步 2（`4743`） |
| `phaseBeforeEnd` | 回合步 3（`4747`） |
| `phaseBeginStart` | 回合步 6（`4837`） |
| `phaseBegin` | 回合步 7（`4842`） |
| `phaseChange` | 每进入一个阶段前（`4850`） |
| `phaseEnd` | 阶段循环结束（`4914`） |
| `phaseAfter` | 回合步 12（`4918`） |
| `phaseCancelled` | 翻面跳过回合（`4759` 的 `cancel()`） |
| `roundStart` | 判定为新一轮（`4738`） |
| `roundEnd` | 下一轮第一个回合**之前**（`3867`） |
| `phaseOver` | `phaseLoop` 每处理完一个角色（`3873`） |

各阶段自身的时机见 [03](./03-turn-and-phase.md) §3.4。

### 3.2 使用牌

| 时机 | 触发点 |
| --- | --- |
| `useCard0` | 使用牌进入处理区之后（`content.ts:10068`） |
| `useCard1` | 记录使用历史之后（`10109`） |
| `yingbian` | 应变结算（`10114`，标包/军争不启用应变） |
| `useCard2` | 应变之后（`10119`） |
| `useCard` | 目标结算之前（`10124`） |
| `useCardToBefore` / `useCardToBegin` / `useCardToEnd` / `useCardToAfter` | 牌效果事件（`type = "card"`）自带的逐目标时机，见 §2.3 |
| `useCardToPlayer` / `useCardToTarget` / `useCardToPlayered` / `useCardToTargeted` | 逐目标的四组前置时机（`10217`、`10221`、`10240`、`10244`）；由 `trigger = false` 的专用事件触发，**只有裸名，没有 Before/Begin/End/After 变体** |
| `useCardToExcluded` / `useCardToIgnored` | 目标被排除/被忽略（`10319`、`10334`） |
| `useCardEffectEnd` | 所有目标结算完毕（`10444`） |
| `respond` | 打出牌之后（`11155`） |

### 3.3 判定

| 时机 | 触发点 |
| --- | --- |
| `judge` | 判定牌亮出后、计算判定结果前（`content.ts:13039`）——**改判发生在这里** |
| `judgeFixing` | 判定结果已算出、判定牌尚未离场时（`13087`） |

### 3.4 伤害与生死

| 时机 | 触发点 |
| --- | --- |
| `damageBegin1` | 伤害结算第 1 步（`content.ts:12048`） |
| `damageBegin2` | 第 2 步（`12052`） |
| `damageBegin3` | 第 3 步（`12056`） |
| `damageBegin4` | 第 4 步之前（`12060`，**未 await**） |
| `damage` | 扣减体力之后（`12152`） |
| `damageZero` | 伤害值为 0 时的替代时机（`12149`） |
| `damageSource` | 伤害结算最后一步（`12226`） |
| `dying` | 进入濒死（`12410`） |
| `die` | 死亡流程第三步（`12544`） |

### 3.5 牌的移动

| 时机 | 触发点 |
| --- | --- |
| `gain` | 获得牌（`player.gain`） |
| `lose` | 失去牌（`player.lose`） |
| `draw` | 摸牌（`player.draw`） |
| `discard` | 弃置牌（`player.discard`） |
| `equip` | 装备（`player.equip`） |
| `addJudge` | 判定区牌的置入（`player.addJudge`）；移除判定区牌没有独立事件 |
| `loseToDiscardpile` | 置入弃牌堆（`player.loseToDiscardpile`） |
| `recast` / `recastingLose` / `recastingLost` / `recastingGain` / `recastingGained` | 重铸的五个时机（`content.ts:688-703`） |
| `washCard` | 洗牌（`content.ts:3130`） |
| `orderingDiscard` | 处理区清空（挂在目标事件的 `after` 上） |

这些事件都是触发型事件，因此同样拥有 `gainBefore/gainBegin/gainEnd/gainAfter` 之类的完整后缀。

### 3.6 游戏与技能框架

| 时机 | 触发点 |
| --- | --- |
| `gameStart` | 开局（`gameEvent.ts:472`） |
| `gameDrawEnd` | 初始发牌结束（`gameEvent.ts:469`） |
| `showCards` / `showCardsFixing` | 展示牌的两次可修改点（`content.ts:9184`、`9195`） |
| `triggerHidden` / `triggerInvisible` | 技能来自暗置/不可见技能（`content.ts:4092`、`4097`） |
| `triggerAfter` | 技能结算之后的钩子（`content.ts:4328`） |
| `changeHp` | 体力变化（`content.ts:12371`） |
| `eventNeutralized` | 事件被中和（`gameEvent.ts:698`） |
| `useSkill` | 主动技使用（`content.ts:10691`） |
| `executeDelayCardEffect` | 延时锦囊立即生效（不经判定阶段，`content.ts:566`） |
| `rewriteGainResult` / `rewriteDiscardResult` | 改写获得/弃置结果（`content.ts:9108`、`8878`） |
| `changeSkillsBefore/Begin/End/After` | 技能组的增减（`content.ts:421-460`） |

## 4. 技能触发的收集与排序

### 4.1 收集：从谁开始、按什么顺序

`event.trigger(name)` 的收集算法（`gameEvent.ts:462-648`）：

1. **起始角色**：按顺序取第一个"是角色"的值：`_status.currentPhase` → `event.source` → `event.player` → `game.me` → `game.players[0]`。
2. **遍历**：从起始角色开始沿 `nextSeat` 走一整圈（`do...while`），每个角色收集一次。
3. 对每个角色，按四个 role 收集技能：
   - `player`：`event.player` 是该角色；
   - `source`：`event.source` 是该角色；
   - `target`：`event.target` 是该角色；
   - `global`：不要求角色匹配。
4. 每个 role 从两张表里取：全局钩子 `lib.hook.globalskill[role + "_" + name]` 与角色钩子 `lib.hook[playerid + "_" + role + "_" + name]`。
5. 收集时按 `firstDo` / `lastDo` / 普通分入三个桶；同一桶内按 `get.priority()` 降序排序；`firstDo`/`lastDo` 桶在优先级相同时按座次排序。

收集结果是一个 `doingList`：

```text
[ firstDo 桶, 角色A 桶, 角色B 桶, ..., lastDo 桶 ]
```

### 4.2 排序权重

`get.priority(skill)`（`noname/get/index.js:621`）：

```text
priority = (skill.priority ?? 0) * 100
         + (silent ? 1 : 0)
         - (equipSkill ? 25 : 0)
         - (cardSkill ? 50 : 0)
         - (ruleSkill ? 75 : 0)
```

即：`priority` 字段是百位权重；`silent` 微调 +1；装备技能、卡牌技能、规则技能分别降权。结果缓存在 `info._priority`。

> 【疑点】`_priority` 被缓存，因此运行期修改 `priority`/`silent`/`cardSkill` 等字段不会生效，除非手动删除 `_priority`。代码没有提供清除接口。

> 官方对照：官方的同一时机优先级是"武将技能 > 装备技能 > 使用牌/牌效果 > 流程操作"（官方 1.结算原则）。无名杀的四档权重（0 / −25 / −50 / −75）与之一一对应，`priority` 字段则是在此基础上让具体技能再排高低。

### 4.3 逐个结算

`arrangeTrigger` 的 content（`content.ts:4018`）对 `doingList` 做双层循环：

- 外层按桶顺序取一个角色；
- 内层反复执行，直到该桶没有可用技能：
  1. `lib.filter.filterTrigger(...)` 过滤出当前仍可发动的技能；
  2. **"优先级剪枝"**：`event.doing.todoList.filter(i => i.priority <= usableSkills[0].priority)`；
  3. 选择要发动的技能：
     - `firstDo`/`lastDo` 桶：直接取第一个；
     - 普通桶：若同优先级里有 `silent` 或**没有翻译文本**的技能，直接选它；
     - 否则若只剩一个技能或所有候选同名（同一技能的多条 indexedData）→ 取第一个；
     - 否则弹出 `chooseControl` 让玩家选择。
  4. 把选中的条目从 `todoList` 移入 `doneList`，用 `game.createTrigger(...)` 创建并 `await` 该技能的结算事件；
  5. 若技能返回 `"cancelled"`，把该技能剩余的待触发条目全部移入 `doneList`（不再询问）。

要点：

- **同一时机的多个技能是串行结算的**：一个技能完整结算后，才轮到下一个。不存在"同时结算"。
- **先发先至**：先被选中/先结算的技能先生效，后结算的技能看到的是已经变化过的状态。
- `doneList` 保证同一个技能在同一时机只会被触发一次（`indexedData` 条目除外）。
- `filterStop` 可在任意时刻中止整个 `arrangeTrigger`（`content.ts:4023`）。

> 【疑点】步 2 的"剪枝"实际上是**空操作**：`todoList` 已按 `priority` 降序排列，`i.priority <= usableSkills[0].priority` 对全部条目都成立，因此这个 filter 不会剔除任何条目。真正的同优先级筛选发生在下一步的 `event.choice = usableSkills.filter(n => n.priority == usableSkills[0].priority)`。看起来像是"只保留最高优先级"的写法，实际没有起到这个作用。

### 4.4 技能可用性的过滤

`lib.filter.filterTrigger(event, player, triggerName, skill, indexedData)`（`library/index.js:10671`）依次检查：

1. 角色的 `hookTrigger` 是否阻断该技能；
2. 角色是否**实际拥有**该技能（含隐藏技能与全局技能）；
3. 技能是否声明了 `trigger`；
4. `trigger` 的 role 是否匹配、时机名是否匹配（含 `lib.relatedTrigger` 的动态时机展开）；
5. 技能自身的 `filter(event, player, triggerName, indexedData)`；
6. 事件是否把该角色列入 `_notrigger`；
7. `usable` 次数是否用尽；
8. `round` 限制：`round - (game.roundNumber - storage[skill + "_roundcount"]) > 0` 则不发动；
9. 是否被 `storage["temp_ban_" + skill]` 临时禁用。

## 5. 技能发动的决策流程

`game.createTrigger` 创建 `trigger` 事件后，其 content（`content.ts:4080`）按以下顺序决定"发不发动"：

| 技能字段 | 行为 |
| --- | --- |
| `forced: true` | **直接视为发动**，不询问、不执行 `cost` |
| `revealed`（事件标记） | 直接视为发动 |
| `direct: true` | 直接视为发动，标记 `_direct` |
| `cost` 是函数 | 创建 `${skill}_cost` 事件执行 `cost`，其结果决定是否发动 |
| 其他 | 创建 `chooseBool`，`ai` 取 `check(...)` 的结果 |

（`content.ts:4126-4231`）

发动后：

1. `result.control` 含 `cancel` → 视为取消；
2. 若取消：调用 `info.oncancel`，若 `indexedData === true` 则 `event.result = "cancelled"`，**不创建技能结算事件**；
3. 确定 `targets`（取 `result.targets`，否则按 `logTarget` 推算）；
4. 若 `usable !== undefined`，把 `player.getStat("triggerSkill")[skill]` 加 1；
5. 创建以**技能名**为事件名的结算事件，`content = info.content`，传入 `targets`/`cards`/`cost_data`，`await` 它。

> 【疑点】`forced: true` 的技能即使声明了 `cost` 也不会执行 `cost`（`content.ts:4126` 的分支直接给出 `{bool:true}`）。因此"锁定技 + cost"的组合会静默丢掉 cost。
>
> 【疑点】`usable` 的计数只在 `info.usable !== undefined` 时增加；而"出牌阶段限一次"这类主动技走的是另一套计数（`get.skillCount`）。同一个技能如果同时是触发技和主动技，两套计数互不相干。

## 6. 中断与取消

四种"让事件不再按原样跑完"的手段，语义不同：

| 手段 | 效果 | 是否触发额外时机 | 典型用途 |
| --- | --- | --- | --- |
| `event.finish()` | 标记 `finished`。**不打断正在执行的 content**，content 需自行检查 `event.finished` | 无 | 提前结束当前事件 |
| `event.cancel(all, player, notrigger)` | `untrigger()` + 记录跳过历史 + `_cancelled = true` + 触发 `XxxCancelled` + `finish()` | `XxxCancelled` | 跳过阶段/回合、取消一张牌 |
| `event.untrigger(all, player)` | 仅置 `_triggered = 5`（或把角色加入 `_notrigger`），不结束事件 | 无 | 阻止后续时机 |
| `event.neutralize()` | 标记 `_neutralized`，触发 `eventNeutralized`，之后 `untrigger` 并 `finish` | `eventNeutralized` | 【无懈可击】抵消 |

（`gameEvent.ts:673-713`）

重要细节：

- **`finish()` 不会中断 content**。如果 content 里是 `await` 的串行逻辑，后续语句仍会执行，除非显式 `if (event.finished) return;`。数组式 content 会在每步之间检查 `finished` 并退出。
- **角色死亡会让事件自动 `finish()`**：`ContentCompilerBase.isPrevented` 在每步执行前检查 `player.isDead() && !event.forceDie`，死亡则触发 `_oncancel` 并 `finish()`；离场（`isOut()`）同理，除 `event.includeOut` 为真；`removed`（被移出游戏）同样会 `finish()`（`ContentCompilerBase.ts:31-58`）。
- 因此大多数结算事件会显式设置 `forceDie = true`（如 `damage`、`die`、`useCard`），让结算在角色死亡后仍能跑完。

> 【疑点】被 `isPrevented` 中止时只调用了 `finish()`，`_triggered` 仍是 2——因此 `End`/`After` 两个时机**照常触发**。"事件被中止"不等于"后续时机全部不触发"。

> 【疑点】`untrigger()` 单独使用时不结束事件，`_triggered` 变成 5 后事件循环的 `if (_triggered === 0/1) ... else content` 分支会**执行 content**。也就是说 `untrigger()` 的真实含义是"不再触发 Before/Begin 类时机"，而不是"停止结算"。只有 `cancel()`/`finish()` 才会结束。

## 7. 插入结算与事件树

### 7.1 next 与 after

| 链 | 何时执行 | 添加方式 |
| --- | --- | --- |
| `next` | 父事件每次 `waitNext()` 时取队首执行 | `game.createEvent` 默认挂载、`event.insert` |
| `after` | 父事件所有时机（`_triggered === 4`）完成后转入 `next` 执行 | `event.insertAfter` |

`waitNext()` 是父事件等待子事件的唯一方式（`gameEvent.ts:306`）：取 `next[0]`、`await start()`、合并 `result`、移出队列。

> 【疑点】`insert`/`insertAfter` 创建的只是"非触发型事件"，但它们被 push 到 `next`/`after` 的**队尾**。因此"插入"不改变已有子事件的顺序，只追加在当前队列末尾；想要插到最前需要直接操作 `event.next.unshift(...)`（`insertPhase` 就是这么做的）。

### 7.2 未 await 的 trigger 会延后

`event.trigger(name)` 返回一个 `arrangeTrigger` 事件并把它 push 到 `event.next`。若 content 没有 `await` 它，它不会立即执行，而是要等当前 content 返回后的 `waitNext()` 才被执行。

这解释了两类现象：

- 有些触发在代码里写成 `event.trigger("damageBegin4")`（无 await，`content.ts:12060`），实际仍在下一步之前执行——因为数组式 content 每步之间都会 `waitNext()`。
- 若在 async content 中漏写 `await`，触发会延迟到整个 content 结束，此时读到的状态已经变了。

### 7.3 树的形状

```text
game（根）
└─ phase（回合）
   ├─ phaseZhunbei（阶段）
   ├─ phaseJudge
   │   └─ judge（判定牌）
   ├─ phaseUse
   │   └─ chooseToUse
   │       └─ useCard
   │           ├─ useCardToPlayer（逐目标）
   │           ├─ useCardToTarget
   │           ├─ sha（牌效果）
   │           │   └─ damage
   │           │       └─ dying
   │           │           └─ _save
   │           └─ ...
   └─ ...
```

父事件通过 `await`/`waitNext()` 等待子事件，因此**子事件完整跑完后父事件才继续**（深度优先）。`getParent(level)` 沿 `parent` 链向上查找，是技能判断"我处在一个什么结算里"的主要手段。

## 8. `mod` 系统

`mod` 是持续性规则修改，不产生事件，只在被查询时改返回值。`game.checkMod(...)` 的实现（`noname/game/index.js:8976`）：

1. 收集施动者（最后一个参数）的全部技能，过滤出有 `mod` 的；
2. 按 `get.priority()` **升序**排序；
3. 依次调用 `mod[查询名](...参数)`；
4. 若返回值不是 `undefined` 且最后一个参数不是对象，则用它替换最后一个参数；
5. 最终返回最后一个参数。

也就是：**多个 `mod` 叠加时，低优先级先执行，高优先级看到的是已修改的值**。

常用查询名：

| 查询名 | 语义 |
| --- | --- |
| `maxHandcardBase` / `maxHandcard` / `maxHandcardFinal` | 手牌上限三段修正 |
| `cardUsable` | 牌的使用次数上限 |
| `cardUsableTarget` | 对某个目标是否可突破次数限制 |
| `cardEnabled` / `cardEnabled2` | 牌能否使用（`2` 对实体牌先查） |
| `targetEnabled` / `playerEnabled` | 目标/使用者侧的目标合法性 |
| `targetInRange` | 距离限制的修正（布尔或数值增减） |
| `attackRangeBase` / `attackRange` / `attackRangeFinal` | 攻击范围三段修正 |
| `globalFrom` / `globalTo` / `attackFrom` / `attackTo` | 距离修正 |
| `selectTarget` | 目标数范围修正（原地修改数组） |
| `judge` | 判定结果修正（原地修改 result 对象） |
| `ignoredHandcard` | 该牌是否不计入手牌上限 |
| `canBeDiscarded` / `canBeGained` / `cardDiscardable` | 弃置/获得的合法性 |
| `canBeReplaced` | 装备能否被替换 |

> 【疑点】`mod` 的返回值语义不统一：有的查询用 `false` 表示禁止、`"unchanged"` 表示未修改（如 `targetEnabled`），有的查询用 `undefined` 表示未修改、数值表示替换（如 `cardUsable`）。同一份 `mod` 写错返回类型不会报错，只会静默失效或误判。

## 9. 历史与"本回合/本阶段/本轮"

- 每个 `phase` 事件开始时压入一层 `player.actionHistory` 与 `game.globalHistory`（`content.ts:4710-4735`）。因此"当前层"= 本回合（若没有额外回合）或本阶段（`getHistory` 的实际粒度取决于调用点，见下）。
- `player.getHistory(key)` 默认取当前层；`game.getGlobalHistory(key)` 同理。
- 轮次由层上的 `isRound` 标记表示；"本回合"通常由 `isMe` 标记表示（`content.ts:4763`）。
- `lib.onround` 的缺省实现 `!event.skill` 保证"技能造出来的额外回合"不推进轮次。

具体到"本回合限一次"的实现，常见写法是读 `player.getStat().skill[...]` 或 `player.getHistory(...)`；没有统一 API，因此**不同技能的"本回合"口径可能不同**（见 [08 技能](./08-skill.md) §6）。

## 10. 可观察的结算顺序原则

1. **深度优先**：一个事件完整结算（含其所有时机与子事件）后，父事件才继续。
2. **时机内串行**：同一时机的多个技能按 `priority` 降序逐个完整结算，先结算者先生效。
3. **桶优先**：`firstDo` 桶最先、`lastDo` 桶最后，与优先级无关。
4. **座次**：不同角色的技能按从"起始角色"开始的座次顺序排列；`firstDo`/`lastDo` 桶内的同优先级按座次。
5. **使用时机的层级**：`useCard0/1/2` → 逐目标的 `useCardToPlayer` → `useCardToTarget` → `useCardToPlayered` → `useCardToTargeted` → 牌效果（`牌名`）→ `useCardEffectEnd`。
6. **伤害的层级**：`damageBegin1` → `2` → `3` → `4`（不 await）→ 扣体力 → `damage` → 濒死/死亡 → `damageSource`。
7. **死亡与奖惩**：`die` 的 content 顺序是"移出角色表 → 体力归零 → `dieAfter`（身份与胜负判定）→ 触发 `die` → 弃置所有牌 → `dieAfter2`（击杀奖惩）"（`content.ts:12456-12619`）。

## 11. 疑点与不自洽汇总（本章）

| 编号 | 事实 |
| --- | --- |
| E-1 | 同一语义位置常同时存在引擎后缀与手动触发两套时机（如 `phaseDrawBegin` 与 `phaseDrawBegin1/2`）。 |
| E-2 | `damageBegin4` 未 `await`，依赖 `waitNext` 兜底；在数组式 content 中仍在下一步前执行，但这属于隐式依赖。 |
| E-3 | `untrigger()` 不结束事件，`_triggered = 5` 后仍会执行 content。 |
| E-4 | `forced: true` 的技能不会执行 `cost`。 |
| E-5 | `get.priority()` 的 `_priority` 缓存没有失效接口。 |
| E-6 | `insert`/`insertAfter` 追加到队尾，与"插入"的字面语义不符。 |
| E-7 | `mod` 的返回值约定在不同查询间不一致（`false`/`"unchanged"`/`undefined` 混用）。 |
| E-8 | 技能结算事件以技能名为事件名，因此每个技能都隐式拥有 `技能名Before` 等四个时机；这些时机没有文档，但可以被技能监听。 |
