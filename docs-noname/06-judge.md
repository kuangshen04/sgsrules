# 六、判定

## 1. 判定是什么

判定 = **从牌堆顶翻出一张牌，按该牌的"判定函数"算出一个数值，用数值的正负决定一个布尔结果**。它不是一种牌，而是一类事件（`judge`），可以被任何效果调用。

判定的结果是一个 `result` 对象：

```text
{ card, name, number, suit, color, judge, bool, node }
```

其中 `judge` 是判定函数算出的数值，`bool` 是它的符号映射：`> 0 → true`、`< 0 → false`、`== 0 → null`（`content.ts:13057`）。

## 2. 判定事件

`player.judge(params)` 创建 `judge` 事件（`player.js:9797`）：

| 参数 | 含义 |
| --- | --- |
| `card` | 被判定/被结算的牌（延时锦囊或技能名）；用于取默认判定函数 |
| `judge` | 判定函数，缺省取 `get.judge(card)`；再缺省为 `() => 0` |
| `judge2` | 仅用于判定动画，不参与结果 |
| `directresult` | 直接指定判定牌（跳过翻牌） |
| `fixedResult` | 覆盖 result 的部分字段 |
| `position` | 判定牌的最终去向，缺省弃牌堆 |
| `clearArena` | 是否清空展示区（表现层） |

`get.judge(card)` 读 `lib.card[card.viewAs || card.name].judge`，没有则返回 `() => 0`（`get/index.js:3658`）。

## 3. 判定步骤

`judge` 的 content 是两步（`content.ts:12977`）：

| 步 | 动作 | 时机 |
| --- | --- | --- |
| 0 | 取判定牌：`directresult` 优先，否则牌堆顶（有 `getTopCards` 时用专属牌堆）；把牌移入处理区；`player.judging.unshift(card)`；记录日志 | `judge` |
| 1 | 计算 `result`（牌面 + `fixedResult` 覆盖 + `judge(result)` + `bool` 映射）；`player.judging.shift()`；`game.checkMod(..., "judge", ...)`；`judge2` 动画；触发 `judgeFixing`；执行 callback 或把判定牌放入 `position` | `judgeFixing` |
| 结束 | 事件正常结束后由引擎触发 | `judgeEnd`（判定牌此时通常仍在处理区，可由【天妒】等获得） |

要点：

- **`judge` 时机在结果计算之前**，是改判的唯一入口。此时判定牌已经进入 `player.judging` 且已被移入处理区。
- **`judgeFixing` 时机在结果计算之后、判定牌离场之前**。此时判定牌已从 `player.judging` 弹出（`content.ts:13065`），但仍留在处理区。
- `player.judging` 是一个**栈**（数组），可嵌套（一次判定中再触发判定）。

> 官方对照：官方判定有五个时机——判定时、成为判定牌后、判定结果确定前、确定后❶、确定后❷（官方 2.11）。无名杀把它们压缩成三个：`judge` ≈ 判定结果确定前（改判），`judgeFixing` ≈ 确定后❶，`judgeEnd` ≈ 确定后❷（如【天妒】获得判定牌）。"判定时/成为判定牌后"没有独立时机。

## 4. 判定结果

### 4.1 判定函数

判定函数接收 `result`（含 `card`、`name`、`number`、`suit`、`color`），返回一个数值。约定：

- 返回正数 → 判定"成功"（`bool = true`）；
- 返回负数 → 判定"失败"（`bool = false`）；
- 返回 0 → `bool = null`（既非成功也非失败）。

具体数值没有统一含义，各牌自己定义。例如【八卦阵】红色返回 `1.5`、黑色返回 `-0.5`（只看符号）。

### 4.2 `checkMod("judge")`

结果算出后调用 `game.checkMod(player, event.result, "judge", player)`（`content.ts:13066`）。因为最后一个参数是对象，`checkMod` 会把它原地修改，所以 `mod.judge` 可以直接改 `result` 的任意字段。

> 【疑点】`bool` 在 `checkMod` **之前**就已根据 `judge` 数值算好。因此 `mod.judge` 若修改 `result.judge` 的数值，不会同步修改 `result.bool`；若修改 `bool` 本身则可以。同一份 `result` 上 `judge` 与 `bool` 可能不自洽。

### 4.3 `judge2`

`judge2(result)` 的返回值若是布尔，会传给 `player.tryJudgeAnimate(...)`（`content.ts:13067`）。它**只影响判定动画**，不影响 `bool` 或后续结算。

> 【疑点】标包的【乐不思蜀】【闪电】【兵粮寸断】都写了 `judge2(result) { return result.bool === false }`，看起来像"判定成功与否"，实际只是"是否播放失败动画"。真正的成败只看 `result.bool`。

## 5. 改判

改判发生在 `judge` 时机（结果计算之前）。有两种方式：

1. **替换判定牌**：操作 `player.judging[0]`（弹栈前它是当前判定牌）。
2. **直接指定结果**：写 `event.fixedResult`（会被 `fixedResult` 覆盖进 `result`）。

因为 `judge` 时机在结果计算之前，任何改判技能都必须在这个时机内完成，否则结果已经定死。

> 【疑点】`fixedResult` 的字段覆盖发生在 `judge(result)` **之前**（`content.ts:13052`），所以它可以改变传给判定函数的输入；但它不能直接改变 `bool`（`bool` 在函数返回后才算）。

## 6. 判定牌的去向

- 判定牌在步 0 被移入处理区（`owner.lose` 或 `cardsGotoOrdering`）。
- 结果确定后，若判定牌**无主**且 `event.position` 不是弃牌堆，则直接 `appendChild` 到 `position`；否则留在处理区。
- 留在处理区的牌由父事件的 `orderingDiscard` 在事件结束时统一进弃牌堆。
- `judge` 的 `position` 默认是弃牌堆（`player.js:9828`）。

因此：**判定牌默认先进处理区，事件结束后再进弃牌堆**；技能可以在 `judgeFixing` 之后、`orderingDiscard` 之前把判定牌拿走。

## 7. 延时锦囊的判定

延时锦囊的判定发生在**判定阶段**（`phaseJudge`），流程见 [03 回合](./03-turn-and-phase.md) §3.3。与普通判定的区别：

1. 牌先从判定区移入处理区（`lose(card, "visible", ui.ordering)`）；
2. 触发 `phaseJudge` 时机（此时可被【无懈可击】响应）；
3. 若无懈命中 → `cancelled = true`，跳过判定，执行 `lib.card[name].cancel`（若有）；
4. 否则执行 `player.judge(card)`（`type: "phase"`）；
5. 按结果执行 `lib.card[name].effect`；
6. 判定阶段事件结束时，判定牌与延时锦囊本体都由 `orderingDiscard` 进弃牌堆。

### 7.1 三张延时锦囊的判定函数

| 牌 | 判定函数 | 判定结果处理 | 依据 |
| --- | --- | --- | --- |
| 【乐不思蜀】 | ♥ → `1`；否则 `-2` | `bool === false` → `player.skip("phaseUse")` | `card/standard.js:3163` |
| 【闪电】 | ♠2–9 → `-5`；否则 `1` | `bool === false` → 对自己造成 3 点雷电伤害（无来源）；否则 `addJudgeNext(card)`（移到下家判定区） | `card/standard.js:3245` |
| 【兵粮寸断】 | ♣ → `1`；否则 `-2` | `bool === false` → `player.skip("phaseDraw")`（长坂坡模式下改为加临时技能） | `card/extra.js:514` |

要点：

- 三者的判定函数都用"正数=不触发坏效果、负数=触发坏效果"的写法；`judge2` 都返回 `bool === false`，只用于动画。
- 【闪电】的"移到下家"是在 `effect` 里调用 `addJudgeNext`，不是判定阶段自动完成的；若被无懈命中，走的是 `cancel`，同样 `addJudgeNext`。
- 【兵粮寸断】有 `range: { global: 1 }`，即只能对距离 1 以内的角色使用。

> 【疑点】三张牌的判定函数返回的具体数值（`-2`、`-5`、`1`、`1.5`、`-0.5`）在规则上没有意义，只有符号有意义；不同牌返回不同的绝对值，容易让人误以为有"强度"差异。

## 8. 疑点与不自洽汇总（本章）

| 编号 | 事实 |
| --- | --- |
| J-1 | `mod.judge` 可以改 `result.judge` 但不改 `result.bool`，两者可能不自洽。 |
| J-2 | `judge2` 只影响动画，却被三张延时锦囊写成"是否失败"的形状。 |
| J-3 | 判定函数的绝对值无意义，只有符号有意义。 |
| J-4 | `judgeFixing` 触发时判定牌已被弹出 `player.judging`，但仍在处理区。 |
| J-5 | 判定牌默认先进处理区再进弃牌堆，中间可被技能拿走。 |
