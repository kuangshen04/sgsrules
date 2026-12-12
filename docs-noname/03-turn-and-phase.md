# 三、回合与阶段

## 1. 回合的定义

无名杀没有独立的"回合对象"。**一个回合就是一个 `phase` 事件**：`player.phase()` 创建一个名为 `phase` 的事件，事件的 `player` 是回合角色，事件内容按固定步骤推进。

```js
// player.js:5766
phase(skill) {
	const next = game.createEvent("phase", false);
	next.player = this;
	next.setContent("phase");
	...
}
```

关键点：`phase` 事件以 `trigger = false` 创建，因此**引擎不会自动为它触发 `phaseBefore`/`phaseBegin`/`phaseEnd`/`phaseAfter`**；这些时机是 `phase` 的 content 自己在固定步骤上调用 `event.trigger(...)` 触发的（`content.ts:4664-4927`）。`phaseUse` 同理（`content.ts:5035`），也是手动触发。

回合的推进由一个外层循环事件 `phaseLoop` 负责（`content.ts:3837`），它逐个角色创建 `phase` 事件并等待其结束。

## 2. 一个回合的结算步骤

`phase` 的 content 是一个步骤数组，执行顺序如下（步骤号即数组下标，`content.ts:4664` 起）：

| 步 | 动作 | 触发的时机 |
| --- | --- | --- |
| 0 | 回合正式开始前的统一前置 | `phaseBefore` |
| 1 | `game.phaseNumber++`；初始化 `phaseList`；判定是否进入新的一轮；压入历史层 | `roundStart`（仅当判定为新一轮） |
| 2 | — | `phaseBeforeStart` |
| 3 | — | `phaseBeforeEnd` |
| 4 | 翻面检测：若角色背面朝上，翻回并**跳过整个回合** | `phaseCancelled`（通过 `cancel()`） |
| 5 | 更新"当前回合角色"、`player.phaseNumber++`、清空阶段弃牌记录 | — |
| 6 | — | `phaseBeginStart` |
| 7 | — | `phaseBegin` |
| 8 | 阶段循环入口：若 `num < phaseList.length` 则触发 `phaseChange`，否则跳到步 11 | `phaseChange` |
| 9 | 执行 `phaseList[num]` 对应的阶段事件 | 该阶段自己的时机（见 §3） |
| 10 | `num++` | — |
| 11 | 阶段循环出口：若还有阶段回到步 8；否则标记并触发 `phaseEnd` | `phaseEnd` |
| 12 | — | `phaseAfter` |
| 13 | 删除"当前回合角色" | — |

要点：

- **回合开始的时机顺序**是 `phaseBefore` → `phaseBeforeStart` → `phaseBeforeEnd` → （翻面检测）→ `phaseBeginStart` → `phaseBegin`。共五个回合级时机，其中 `phaseBefore` 在**轮数判定之前**，`phaseBegin` 在**阶段循环之前**。
- **回合结束的时机顺序**是 `phaseEnd` → `phaseAfter`，且 `phaseAfter` 之后才清除"当前回合角色"。
- 阶段循环中，每进入一个阶段前触发一次 `phaseChange`（`content.ts:4850`）。
- 步 4 的翻面检测早于"当前回合角色"的更新（步 5）：翻面跳过的回合里，`_status.currentPhase` 不会被设成该角色。

> 【疑点】`phase` 的步 1 里既判定"是否新一轮"，又在 `phaseLoop` 里于阶段开始之前判定一次并触发 `roundEnd`（`content.ts:3851-3868`）。两处判定逻辑重复但触发点不同：`roundEnd` 在新一轮的第一个 `phase` **之前**触发，`roundStart` 在第一个 `phase` 的步 1 触发。两者之间还隔着 `phaseBefore`。因此"上一轮结束"与"下一轮开始"之间允许技能插入，但 `roundStart` 触发时 `game.roundNumber` 已经加过。

## 3. 阶段

### 3.1 默认阶段列表

`phaseList` 缺省为：

```js
["phaseZhunbei", "phaseJudge", "phaseDraw", "phaseUse", "phaseDiscard", "phaseJieshu"]
```

（`content.ts:4673`）

即准备、判定、摸牌、出牌、弃牌、结束六个阶段。列表在**每个回合开始时**重新取缺省值（`event.phaseList ??= [...]`），所以对 `phaseList` 的修改只影响当前回合。

### 3.2 阶段字符串的语法

`phaseList` 的每一项是字符串，语法为：

```text
[skip]阶段名[-跳过原因]|[额外阶段原因]
```

- 前缀 `skip`：该阶段被跳过。例如 `skipphaseDraw`。
- `-` 之后是跳过原因（写入事件的 `_skipPhaseReason`）。
- `|` 之后是"额外阶段"的原因（写入事件的 `_extraPhaseReason`），用于把某个阶段标记为技能/牌造成的额外阶段。

解析代码：`content.ts:4863-4883`。

> 【疑点】`-` 与 `|` 两种分隔符同时参与语义，但解析顺序是"先按 `|` 切，再按 `-` 切"，因此阶段名本身不能含这两个字符；代码没有对格式做校验，写错会得到 `undefined` 阶段名并使该阶段静默失败。

### 3.3 各阶段的结算内容

#### 准备阶段（`phaseZhunbei`）

最简阶段：只有一条日志和一个时机。

```js
// content.ts:4928
async phaseZhunbei(event, trigger, player) {
	game.log(player, "进入了准备阶段");
	await event.trigger(event.name);
}
```

因为 `phaseZhunbei` 事件以 `trigger = true` 创建（`player.js:5780`），它在引擎层面的时机是：

`phaseZhunbeiBefore` → `phaseZhunbeiBegin` → **content 触发 `phaseZhunbei`** → `phaseZhunbeiEnd` → `phaseZhunbeiAfter`

#### 判定阶段（`phaseJudge`）

结算对象是**判定区里的每一张牌**，逐张处理（`content.ts:4932`）：

1. 取 `player.getCards("j")` 作为待处理列表。
2. 取队首牌 `event.card`。若该牌没有 `noEffect` 且仍在判定区：
   - 把牌置入处理区（`player.lose(card, "visible", ui.ordering)`）；
   - 触发 `phaseJudge`（此时可被【无懈可击】响应）；
   - 若该牌的 `lib.card[name].effect` 不存在 → 直接下一张；
   - 若不存在 `judge` 函数 → 标记 `nojudge = true`（不判定，直接生效）。
3. 否则（`cancelled` 为假且未 `nojudge`）执行判定：`player.judge(event.card)`，判定结果写入 `event.result`。
4. 处理判定结果：
   - 若该阶段事件被 `excluded` → 不生效；
   - 若被取消（`cancelled`）且不是 `direct` → 执行 `lib.card[name].cancel`；
   - 否则执行 `lib.card[name].effect`，并把判定结果作为 `_result` 传入。
5. 回到第 2 步处理下一张牌。

要点：

- **判定区牌的移动发生在判定之前**：牌先离开判定区进入处理区，再判定，再结算效果。因此"判定时牌已不在判定区"。
- **每张延时锦囊各触发一次 `phaseJudge`**，不是整个阶段触发一次。
- 判定阶段自身的引擎时机是 `phaseJudgeBefore` → `phaseJudgeBegin` → （content）→ `phaseJudgeEnd` → `phaseJudgeAfter`；`phaseJudge` 是 content 内部逐张触发的时机，与 `phaseJudgeBegin` 不是同一个东西。

#### 摸牌阶段（`phaseDraw`）

1. 触发 `phaseDrawBegin1`（可修改 `event.num`）。
2. 触发 `phaseDrawBegin2`（可修改 `event.num`；`num <= 0` 时不摸牌）。
3. 若 `game.modPhaseDraw` 存在则交给它；否则当 `num > 0` 时摸 `num` 张。
4. 触发 `phaseDrawEnd` → `phaseDrawAfter`（引擎自动）。

摸牌数：`player.phaseDraw()` 创建事件时设 `num = 2`（`player.js:5795`）。

```js
// player.js:5796
if ((get.config("first_less") || _status.connectMode || _status.first_less_forced) && game.phaseNumber == 1 && _status.first_less) {
	next.num--;
}
```

即：只有本局第一个回合（`game.phaseNumber == 1`）、且 `_status.first_less` 为真、且（配置开启"先手少摸牌"或处于联机）时，摸牌数才减 1。身份场不设置 `_status.first_less`（该标记由 1v1/象棋等模式设置），**因此身份场首回合不执行"先手少摸一张"**。

#### 出牌阶段（`phaseUse`）

`phaseUse` 事件以 `trigger = false` 创建（`player.js:5803`），自身没有引擎时机，全部由 content 手动触发：

1. **重置使用次数**：遍历 `player.stat.skill`，把 `enable` 含 `"phaseUse"` 的技能的发动计数清零；遍历 `player.stat.card`，把 `updateUsable === "phaseUse"` 的牌的使用计数清零（`content.ts:5036-5064`）。
2. 触发 `phaseUseBefore`。
3. 触发 `phaseUseBegin`。
4. 循环询问 `player.chooseToUse()`；只要玩家仍在使用牌（返回 `bool` 为真且阶段未被跳过），就回到选择用牌这一步继续（`content.ts:5084`）。
5. 触发 `phaseUseEnd`。
6. 触发 `phaseUseAfter`。

要点：

- **"出牌阶段限一次"的实现是"每次进入出牌阶段清零计数"**，不是"每回合只能一次"。因此若一个回合内被插入两个出牌阶段，计数会重置两次，可以各用一次。
- 出牌阶段结束后，`phase` 事件会清理 `player._noSkill`（`content.ts:4897`）；`phaseUse` 自身在选择用牌的步骤结束后会关闭无懈可击的临时界面（`content.ts:5088`）。前者影响"本阶段不能再发动技能"的实现。

#### 弃牌阶段（`phaseDiscard`）

1. 计算 `event.num = player.needsToDiscard()`；若 `<= 0` 直接结束（不触发 `phaseDiscard`，但 `phaseDiscardEnd`/`phaseDiscardAfter` 仍会因事件完成而触发）。
2. 触发 `phaseDiscard`。
3. 令玩家弃置 `num` 张手牌（`player.chooseToDiscard(num, true)`，强制）。
4. 引擎触发 `phaseDiscardEnd` → `phaseDiscardAfter`。

手牌上限的口径见 [01 总则](./01-terms.md) §5.3。

> 【疑点】步 1 在 `num <= 0` 时调用 `event.finish()` 并直接返回，此时 `phaseDiscard` 时机不触发；但事件的 `End`/`After` 仍触发。也就是说"弃牌阶段"这个时机在无需弃牌时**不存在**，而"弃牌阶段结束"这个时机**存在**。

#### 结束阶段（`phaseJieshu`）

与准备阶段同构：

```js
// content.ts:5126
async phaseJieshu(event, trigger, player) {
	game.log(player, "进入了结束阶段");
	await event.trigger(event.name);
}
```

时机为 `phaseJieshuBefore` → `phaseJieshuBegin` → `phaseJieshu` → `phaseJieshuEnd` → `phaseJieshuAfter`。

### 3.4 时机名对照

| 阶段 | 引擎自动时机（Before/Begin） | content 触发 | 引擎自动时机（End/After） |
| --- | --- | --- | --- |
| 准备 | `phaseZhunbeiBefore` / `phaseZhunbeiBegin` | `phaseZhunbei` | `phaseZhunbeiEnd` / `phaseZhunbeiAfter` |
| 判定 | `phaseJudgeBefore` / `phaseJudgeBegin` | `phaseJudge`（每张牌一次） | `phaseJudgeEnd` / `phaseJudgeAfter` |
| 摸牌 | `phaseDrawBefore` / `phaseDrawBegin` | `phaseDrawBegin1` / `phaseDrawBegin2` | `phaseDrawEnd` / `phaseDrawAfter` |
| 出牌 | 无 | `phaseUseBefore` / `phaseUseBegin` / `phaseUseEnd` / `phaseUseAfter` | 无 |
| 弃牌 | `phaseDiscardBefore` / `phaseDiscardBegin` | `phaseDiscard` | `phaseDiscardEnd` / `phaseDiscardAfter` |
| 结束 | `phaseJieshuBefore` / `phaseJieshuBegin` | `phaseJieshu` | `phaseJieshuEnd` / `phaseJieshuAfter` |

> 【疑点】摸牌阶段同时存在引擎的 `phaseDrawBegin` 与 content 的 `phaseDrawBegin1/Begin2`。三者按 `phaseDrawBegin` → `phaseDrawBegin1` → `phaseDrawBegin2` 顺序触发。只监听 `phaseDrawBegin` 的技能与监听 `phaseDrawBegin1` 的技能会在**不同的时点**修改摸牌数，两者看到的 `event.num` 可能不同。

## 4. 阶段的修改

### 4.1 跳过阶段

- `player.skip(name)` 把阶段名加入 `player.skipList`（`player.js:9939`）。
- 事件启动时 `checkSkipped()` 检查：若 `player.skipList` 含该事件名，或事件自身 `isSkipped` 为真，则把名字从 `skipList` 移除，若名字是阶段名则记入 `getHistory("skipped")`，调用 `finish()` 并触发 `XxxSkipped`（`gameEvent.ts:293`）。
- 因此"跳过某阶段"的可观察后果是：该阶段的 `Before/Begin/content/End/After` 全部不触发，只触发 `XxxSkipped`。

> 【疑点】`checkSkipped` 对**任何**事件名生效，不只是阶段。任何 `player.skip("gain")` 都会让下一次 `gain` 事件被跳过并触发 `gainSkipped`。这是通用机制，但没有任何地方限制它只能用于阶段。

### 4.2 插入额外阶段/额外回合

`player.insertPhase(skill, insert)` 创建一个新的 `phase` 事件（`player.js:5742`）：

- 优先挂在"当前 `phase` 的父事件的 `next` 链"上；找不到合适的父事件时退化为无父事件。
- `insert` 为真时把新回合插到 `evt.next` 的**最前面**，否则排在链尾。
- 新回合 `forceDie = true`、`includeOut = true`，`skill` 记录来源技能。

> 【疑点】`insertPhase` 不修改 `phaseList`，而是直接插入一个完整的 `phase` 事件。插入的位置取决于调用时的事件树结构（`getParent("phase")` 是否找得到、父事件是否有 `next`），因此"额外回合排在当前回合之后还是立即执行"由调用上下文决定，而非由参数决定。

### 4.3 跳过整个回合

翻面：`phase` 步 4 检测到 `isTurnedOver()` 时，调用 `player.turnOver()` 把角色翻回，`player.phaseSkipped = true`，并把所有角色的 `getHistory().isSkipped`/`getStat().isSkipped` 置真，然后 `event.cancel()`（`content.ts:4751`）。

`cancel()` 对 `phase` 事件的效果：

1. `untrigger()` 把 `_triggered` 置 5；
2. 因为 `phase` 是阶段名，记入 `getHistory("skipped")`；
3. 置 `_cancelled = true`，触发 `phaseCancelled`；
4. `finish()`。

于是该回合在步 4 就结束：`phaseBeforeStart`/`phaseBeforeEnd` 已经触发，`phaseBeginStart` 及之后全部不触发。**注意 `phaseBefore` 已经在步 0 触发过**，所以"回合被跳过"并不等于"回合开始前的时机不触发"。

### 4.4 离场与回归

- `player.out(skill)`：`outCount++`（或记录 `outSkills`），加上 `out` 类（`player.js:9872`）。若场上没有角色可行动则 `game.over()`。
- `player.in(skill)`：减少 `outCount` 或移除 `outSkills`；`outCount <= 0` 且无 `outSkills` 时移除 `out` 类（`player.js:9891`）。
- 每次进入新一轮时（`phase` 步 1），所有 `isOut()` 且 `outCount > 0` 的角色 `outCount--`；减到 0 且无 `outSkills` 时自动 `in()`（`content.ts:4699`）。

即：**`out(n)` 表示"离开 n 轮"，每轮开始减 1，减到 0 自动回归**。

## 5. 轮（round）

### 5.1 轮的判定

轮的边界不是"主公的回合"，而是**当前回合角色的座位号是否小于上一个回合角色的座位号**：

```js
// content.ts:4679
if (lib.onround.every(onRound => onRound(event, player))) {
	isRound = _status.roundSkipped;
	if (_status.isRoundFilter) {
		isRound = _status.isRoundFilter(event, player);
	} else if (_status.seatNumSettled) {
		const seatNum = player.getSeatNum();
		if (seatNum != 0) {
			if (get.itemtype(_status.lastPhasedPlayer) != "player" || seatNum < _status.lastPhasedPlayer.getSeatNum()) {
				isRound = true;
			}
			_status.lastPhasedPlayer = player;
		}
	} else if (player == _status.roundStart) {
		isRound = true;
	}
}
```

判定按优先级：

0. 初值是 `_status.roundSkipped`（"上一轮的首个回合被跳过"的补偿标记）。
1. `_status.isRoundFilter` 存在 → 完全由它决定（覆盖初值）。
2. 否则若座位号已确定（`_status.seatNumSettled`）→ 座位号**变小**即视为新一轮（**覆盖初值**）。
3. 否则 → 回到 `_status.roundStart` 即视为新一轮（覆盖初值）。

前置条件 `lib.onround.every(...)`：缺省实现是 `!event.skill`（`library/index.js:177`），即**由技能创建的额外回合不参与轮次判定**。

> 【疑点】`_status.roundSkipped` 只是初值，会被后两个分支覆盖。身份场的座位号在开局就已确定，因此第 2 条永远成立，`roundSkipped` 在身份场**不会产生任何效果**——"轮首被跳过时补偿一轮"的逻辑实际上不生效。

官方对照：官方轮数规则是"第一个回合轮数=1；否则若为**额定回合**且上个额定回合角色的座次数大于当前角色座次数，轮数+1"（官方 4.1）。无名杀用座位号回绕判定、用 `!event.skill` 排除额外回合，与官方一致；差异只在于 `roundSkipped` 这一补偿标记被座位分支覆盖。

### 5.2 新一轮发生时做什么

（`content.ts:4694-4739`）

1. `game.roundNumber++`，`game.updateRoundNumber()`。
2. 对所有 `isOut()` 且 `outCount > 0` 的角色执行 `outCount--`，归零则 `in()`。
3. 压入新的全局历史层。
4. 对每个角色压入新的行动历史层与统计层。
5. 给这些层打上 `isRound = true`。
6. 触发 `roundStart`。

> 【疑点】"轮"的推进依赖 `player.getSeatNum()` 的回绕，而座位号只在 `phaseLoop` 开头给"座位号为 0"的角色补号（`content.ts:3840`）。若某个角色中途被加入且座位号为 0，它不参与回绕，可能导致轮的判定延后或提前。身份场在开局固定座次，不会触发这个问题。

## 6. 回合的驱动：`phaseLoop`

`game.phaseLoop(player)` 创建一个 `phaseLoop` 事件，其 content（`content.ts:3837`）为：

1. 从 `player` 开始，沿 `next` 给所有座位号为 0 的角色依次补 1..N 的座位号。
2. 循环：
   - 若 `game.players` 仍包含当前角色：
     - 执行 `lib.onphase` 回调；
     - 创建 `event.player.phase()`；
     - 判定本轮是否结束（逻辑同 §5.1）；若结束且全局历史中存在 `isRound` 层，触发 `roundEnd`；
     - 把 `phase` 推回 `next` 链并 `await` 它；
   - 触发 `phaseOver`（每轮循环都触发，无论当前角色是否在场）；
   - 按 `dataset.position` 找下一个角色（`content.ts:3874`）：取位置号比当前大的第一个角色，没有则回到位置号最小的角色。
3. 循环没有显式终止条件：**游戏结束靠 `game.over()` 打断事件链**，而不是 `phaseLoop` 自己退出。

要点：

- `phaseOver` **每处理一个角色触发一次**，包括角色已离场（不创建 `phase`）的情况。
- 下一个回合角色按 `dataset.position`（开局布阵位置）排序，而不是按 `next` 环，因此死亡角色的 `next` 重连不会影响回合顺序。

## 7. 游戏开始与初始手牌

身份场的开局流程（`mode/identity.js:399-471`）在结算层面是：

1. 分配身份、选将、设置体力与技能。
2. 触发 `gameStart`。该时机的触发会顺带设置 `_status.gameStarted = true`（`gameEvent.ts:472`）。
3. 发初始手牌：`game.gameDraw(beginner, num)`。
4. 进入 `phaseLoop(beginner)`。

`gameDraw` 的结算（`content.ts:3689`）：

- 从 `beginner` 开始，沿 `next` 遍历一圈，给每个目标角色发 `num` 张牌。
- 发牌走 `player.directgain(cards)`，**不经过 `draw` 事件**，因此不会触发"摸牌时"类时机。
- 每个角色的初始手牌记录在 `player._start_cards`。
- 身份场：`beginner = _status.firstAct2 || game.zhong || game.zhu || _status.firstAct || game.me`，每人 4 张（`mode/identity.js:455`）。

> 【疑点】初始发牌用 `directgain` 而非 `draw`，因此"游戏开始时摸牌"不是一个可被技能响应的摸牌事件；而"第一回合的摸牌阶段"才是。两者在规则上不可互换。

## 8. 疑点与不自洽汇总（本章）

| 编号 | 事实 |
| --- | --- |
| T-1 | `roundEnd` 在 `phaseLoop` 中触发，`roundStart` 在 `phase` 步 1 触发；两者之间隔着 `phaseBefore`，但 `roundNumber` 在 `roundStart` 前就已增加。 |
| T-2 | 摸牌阶段同时有 `phaseDrawBegin`（引擎）与 `phaseDrawBegin1/2`（content），三者顺序触发但语义重叠。 |
| T-3 | 弃牌阶段在无需弃牌时 `phaseDiscard` 不触发，但 `phaseDiscardEnd/After` 触发。 |
| T-4 | `checkSkipped` 对一切事件名生效，`player.skip()` 的语义不限于阶段。 |
| T-5 | `insertPhase` 的插入位置由调用上下文决定，同样的参数可能得到"立即插入"或"排到队尾"两种结果。 |
| T-6 | `phaseLoop` 无终止条件，依赖 `game.over()` 打断事件链。 |
| T-7 | 初始手牌用 `directgain`，不触发摸牌时机。 |
