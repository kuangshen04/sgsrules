# 七、伤害、体力与生死

## 1. 伤害事件

### 1.1 入口与参数

伤害由 `player.damage(...)` 创建，事件名 `damage`，`trigger = true`（`player.js:8905`）。参数可以从位置参数或对象传入：

| 参数 | 含义 | 缺省 |
| --- | --- | --- |
| `num` | 伤害值 | `(event.baseDamage \|\| 1) + (event.extraDamage \|\| 0)`，即父事件的基数 + 额外值，最终缺省 1 |
| `nature` | 属性 | 无（普通伤害） |
| `source` | 来源 | 父事件的 `customSource` 或 `player`；若来源已死亡则不给来源 |
| `card` / `cards` | 关联的牌 | 继承父事件 |
| `unreal` | 视为伤害（不实际扣血） | 否 |
| `notrigger` | 不触发伤害时机 | 否 |
| `nohujia` | 无视护甲 | 否 |
| `nodying` | 不进入濒死 | 否 |

（`player.js:8913-8975`）

伤害事件上还有：

- `original_num`：初始伤害值，用于在 `filterStop` 里比对是否被修改过（`player.js:8975`）。
- `change_history`：伤害值的每次修改量，用于累计校验（`player.js:8976`）。
- `hasNature(n)`：判断本次伤害是否含某属性；`n === "linked"` 时判断是否属于可传导属性（`player.js:8977`）。

### 1.2 结算步骤

`damage` 的 content 是数组（`content.ts:12039`），顺序如下：

| 步 | 动作 | 时机 |
| --- | --- | --- |
| 0 | 若 `unreal` 直接跳到第 4 步；否则执行 hook `checkDamage1` | — |
| 0 | 触发伤害时机 1 | `damageBegin1` |
| 1 | hook `checkDamage2`，触发时机 2 | `damageBegin2` |
| 2 | hook `checkDamage3`，触发时机 3 | `damageBegin3` |
| 3 | hook `checkDamage4`，触发时机 4 | `damageBegin4`（**未 await**） |
| 4 | 记录统计与历史；若 `unreal` 则跳过扣血；否则 `player.changeHp(-num)`（含护甲结算）；数值为 0 时改走 `damageZero`，否则触发 `damage` | `damageZero` / `damage` |
| 5 | 若 `hp <= 0` 且存活且未 `nodying` → 进入濒死 | — |
| 6 | 触发来源时机 | `damageSource` |

之后引擎自动触发 `damageEnd`、`damageAfter`（因为 `damage` 是触发型事件）。

要点：

- **四个 `damageBegin` 时机的分工在代码里没有约定**，四个都只是"可修改伤害值的时机"。惯例是：`damageBegin1` 改数值、`damageBegin2` 改属性/来源、`damageBegin3` 防止/转移、`damageBegin4` 做最后确认。这是社区惯例，不是引擎强制。
- **`damage` 时机触发时体力已经扣完**：`changeHp` 事件先进入 `next` 队列，`await event.trigger("damage")` 会先等父事件的 `waitNext()` 把 `changeHp` 跑完，再触发 `damage`。因此监听 `damage` 的技能看到的是"已经掉过血"的角色。`damageEnd`/`damageAfter` 更晚，在濒死与死亡结算之后。
- **`damageBegin4` 之后的修改仍然有效**：由于它没有 `await`，其触发被排到 `next` 链，数组式 content 在下一步执行前会 `waitNext()`，所以时序上仍在扣血之前。
- 若在任一 `damageBegin` 中把 `num` 改为 0 或更小，下一次时机触发前 `filterStop` 会拦截：触发 `damageZero`、`finish()`，**不再扣血、不再进入濒死、不再触发 `damageSource`**（`player.js:8994-9013`）。
- 若 `num` 在扣血时为 0（例如进入第 4 步时就是 0），content 内部改走 `damageZero` 并把 `_triggered` 置空（`content.ts:12148-12151`）——**因此这次伤害不会触发 `damageEnd`/`damageAfter`**。

> 【疑点】`num == 0` 有两条通往 `damageZero` 的路径：content 内的显式分支（第 4 步）与 `filterStop` 的拦截。实际走哪条取决于该时机是否有技能注册（`trigger()` 在没有 hook 时会先返回，`filterStop` 不被调用）。

官方对照：官方伤害有七个结算内时机——造成伤害时❶❷、受到伤害时❶❷❸、造成伤害后、受到伤害后（官方 2.12）。无名杀把它们压缩为四段 `damageBegin` 加 `damage`/`damageSource`：

| 官方 | 无名杀 |
| --- | --- |
| 造成伤害时❶ | `damageBegin1` |
| 造成伤害时❷ | `damageBegin2` |
| 受到伤害时❶ | （无独立时机） |
| 受到伤害时❷ | `damageBegin3` |
| 受到伤害时❸ | `damageBegin4` |
| 造成伤害后 / 受到伤害后 | `damage`（按 role 区分来源/目标；无名杀不再分两段） |

因此"四段 `damageBegin` 的具体分工"不是任意惯例，而是官方七个时机的压缩映射；但无名杀没有"受到伤害时❶"，四段与官方并非一一对应。

### 1.3 伤害值的来源与叠加

伤害值有三层来源：

1. **基数**：`player.damage(num)` 显式给出，或从父事件的 `baseDamage`/`extraDamage` 推导。
2. **牌的基数**：`lib.card[name].baseDamage`，缺省 1（`content.ts:9968`）。
3. **修正**：所有 `damageBegin1/2/3` 时机中的 `event.num += n`。

没有任何"伤害加一"的统一入口；每个加伤技能/装备都直接改 `event.num`。因此**加伤的先后顺序会影响"是否被防止"的判断**（因为防止通常把 `num` 直接置 0）。

### 1.4 护甲

`hujia` 是独立于体力的吸收值。判定发生在 `changeHp` 内（`content.ts:12331`）：

```js
if (num < 0 && player.hujia > 0 && event.getParent().name == "damage" && !player.hasSkillTag("nohujia") && !event.getParent().nohujia) {
	event.hujia = Math.min(-num, player.hujia);
	event.getParent().hujia = event.hujia;
	event.num += event.hujia;
	player.changeHujia(-event.hujia).type = "damage";
}
```

即：只有当**父事件是 `damage`**、伤害为负、且没有 `nohujia` 时，护甲才吸收，吸收量 = `min(伤害值, 护甲)`，随后伤害值减少同样的量。

要点：

- 护甲吸收**发生在 `damage` 时机之后**（`damage` 触发时 `num` 还是完整伤害值，`changeHp` 才扣护甲）。因此监听 `damage` 的技能看到的是未扣护甲的数值。
- 护甲只吸收伤害，不吸收"失去体力"（`loseHp` 走 `changeHp` 但父事件不是 `damage`）。
- 本规则集范围内（标包 + 军争）没有任何牌给予护甲，默认值为 0，本节只为说明引擎行为。

### 1.5 伤害来源

- `event.source` 默认取 `event.customSource || event.player`（父事件的）。
- `source` 已死亡时，`damage` 的 `filterStop` 会 `delete this.source`（`player.js:8995`），因此**死后不再算作伤害来源**。
- `damageSource` 时机的 `event.source` 可能是 `undefined`。

### 1.6 视为伤害（`unreal`）

`unreal = true` 时：

- 事件仍记录日志（"视为受到了 X 点伤害"）、仍计入 `player.stat.damaged` 与来源的 `stat.damage`；
- **不扣体力、不进入濒死**；
- 跳过 `damageBegin1-4`，但仍触发 `damage`（若数值非 0）与 `damageSource`。

（`content.ts:12043-12146`）

> 【疑点】`unreal` 的伤害在 `damage` 时机触发前就把 `_triggered` 置为 2 并直接跳到第 4 步（`player.js:8990`），因此它没有 `damageBefore`/`damageBegin` 两个引擎时机；但它仍然有 `damageEnd`/`damageAfter`。同一事件的两端时机不对称。

### 1.7 伤害的边界情况

| 情况 | 行为 | 依据 |
| --- | --- | --- |
| 伤害值被改成负数 | `changeHp(-num)` 会**回复体力**；随后 `filterStop` 以 `damageZero` 收尾 | `player.js:8994` |
| 对已死亡/已离场角色调用 `damage()` | 引擎的 `damageBefore`/`damageBegin` 仍触发，但 content 从第 0 步起被 `isPrevented` 中止：`damageBegin1-4`、`damage`、`damageSource` 都不触发（`forceDie`/`includeOut` 要到第 0 步才设置） | `ContentCompilerBase.ts:36` 与 `content.ts:12040` |
| `baseDamage` 为 0 | 因 `(baseDamage \|\| 1)` 的写法，仍取 1 | `player.js:8972` |
| 护甲完全吸收 | 体力不变，但 `changeHp` 仍触发 → 横置仍会被解除，属性伤害仍会传导 | `content.ts:12331`、`skill.js:2063` |
| 毒属性伤害 | `delete _triggered`，四个引擎时机（`damageBefore`/`damageBegin`/`damageEnd`/`damageAfter`）全部不触发 | `player.js:8988` |

## 2. 属性伤害与铁索传导

### 2.1 可传导属性

`lib.linked = ["fire", "thunder", "kami", "ice"]`（`library/index.js:13442`）。`hasNature("linked")` 表示本次伤害含其中任一属性。

### 2.2 传导的实现

传导由两个内置全局技能完成（技能名以下划线开头，会被自动注册为全局技能，见 [08 技能](./08-skill.md) §1.2）：

**`_lianhuan4`**（`library/skill.js:2063`）

- 触发：`changeHp`；
- 条件：父事件是 `damage`、该伤害可传导、角色处于横置；
- 效果：`player.link()`（**取消横置**）；若该伤害的父事件不是 `_lianhuan`/`_lianhuan2`，则给伤害事件打上 `lianhuanable = true`。

**`_lianhuan`**（`library/skill.js:2022`）

- 触发：`damageAfter`；
- 条件：`event.lianhuanable === true`；
- 效果：取所有**其他**横置角色，按当前回合角色的座次排序，逐个以原伤害的 `num`/`nature`/`cards`/`card`/`source` 对其造成伤害。

### 2.3 传导的可观察规则

1. **伤害判定先于传导**：目标先正常扣血、进入濒死（甚至死亡），伤害事件结束后才传导。
2. **横置状态在受伤时立即解除**：`_lianhuan4` 在 `changeHp` 时就把受伤者重置，因此传导列表中不会再包含它。
3. **一次传导覆盖所有横置角色**，不是只传给相邻角色。
4. **传导伤害不再继续传导**：传导产生的伤害的父事件是 `_lianhuan`，`notLink()` 为假，不会打 `lianhuanable`，因此只传导一层。
5. **传导伤害带属性和来源**：被传导者受到的是同属性、同来源的伤害，可以再次触发属性加成（如【藤甲】火伤 +1）、护甲、濒死等。
6. **传导顺序**：按"当前回合角色"起算的座次顺序依次结算，前一个目标濒死会插入结算，后一个目标随后继续。

> 【疑点】`GameEvent#notLink()` 会检查父事件名是否为 `_lianhuan` **或 `_lianhuan2`**（`gameEvent.ts:1059`），但代码中不存在 `_lianhuan2` 这个技能。`_lianhuan2` 是历史残留，当前永远不会出现。
>
> 【疑点】传导伤害的 `num` 取的是原伤害事件**结算后的** `num`（`trigger.num`），而不是 `original_num`。若原伤害在 `damageBegin` 中被加伤/减伤，传导会复制最终值；若原伤害被护甲吸收，传导复制的仍是未扣护甲的数值。

## 3. 体力变化

体力只有四个入口，全部最终落到 `player.hp`：

| 入口 | 事件 | 是否会被护甲吸收 | 是否触发濒死 |
| --- | --- | --- | --- |
| 伤害 | `damage` | 是 | 是 |
| 回复 | `recover` | 否 | 否 |
| 失去体力 | `loseHp` | 否 | 是 |
| 直接改体力 | `changeHp` | 仅当父事件是 `damage` | 否（`changeHp` 不检查） |

### 3.1 回复

`recover`（`content.ts:12230`）：

1. `num` 先被压到 `maxHp - hp`（不得超过上限）；
2. 若 `num > 0`：记录日志、`player.changeHp(num, false)`；
3. 若 `num <= 0`：把 `_triggered` 置空（不触发后续时机）。

此外 `player.recover` 设置了 `filterStop`（`player.js:9071`）：若 `num <= 0` 或角色已满血，则在事件开始时直接 `finish()`，**不触发任何时机**。

> 【疑点】"回复 0 点体力"与"满血时回复"是两种不同的短路：前者由 content 处理（`_triggered = null`，但 `recoverBefore/Begin/End/After` 已经触发），后者由 `filterStop` 处理（一个时机都不触发）。两者可观察行为不同。

### 3.2 失去体力

`loseHp`（`content.ts:12259`）：

1. `num <= 0` → `_triggered = null`，直接返回；
2. `player.changeHp(-num)`；
3. 若 `hp <= 0` 且未 `nodying` → `player.dying(event)`。

"失去体力"与"受到伤害"的区别：

- 不经过 `damage` 事件，因此不触发任何 `damageBegin`/`damage` 时机，也不吃护甲；
- 没有来源（`source` 为空）；
- 不触发 `damageSource`，因此"造成过伤害"的历史不会记录；
- 但仍然会触发 `changeHp` 时机，因此**以 `changeHp` 为触发器的技能对两者都会响应**。

### 3.3 体力上限

- `loseMaxHp(num)`：`maxHp -= num`；若结果 `<= 0` → 立即 `player.die(event)`（`content.ts:12290`）。`hp` 会被 `update()` 钳到新上限。
- `gainMaxHp(num)`：`maxHp += num`，`hp` 不变（`content.ts:12313`）。
- 两者都记录 `originalHp`/`originalMaxHp`/`changedMaxHp`/`changedHp`。

### 3.4 `changeHp`

`changeHp(num, popup)`（`content.ts:12323`）：

1. 护甲结算（见 §1.4）；
2. `hp += num`；`NaN` 视为 0；`hp > maxHp` 钳到 `maxHp`（**不钳下界**）；
3. `update()`；
4. 计算 `changedHp = getHp() - max(0, originalHp)`；
5. 若角色在 `_status.dying` 中且 `hp > 0`：从濒死列表移除，并 `finish()` 掉 `_save` 与 `dying` 事件（**这是"被救回"的实现**）；
6. 触发 `changeHp`。

> 【疑点】`changeHp` 是唯一不检查濒死的体力入口：直接把 `hp` 改到 0 以下不会自动进入濒死。所有需要濒死的入口（`damage`、`loseHp`）都自己调用了 `player.dying()`。

## 4. 濒死

### 4.1 进入条件

`player.dying(reason)`（`player.js:9360`）在以下任一情况直接返回、不创建事件：

- `player.nodying` 为真；
- `hp > 0`；
- 已经在 `_status.dying` 中。

否则创建 `dying` 事件，`source` 取 `reason.source`。

### 4.2 濒死事件

`dying` 的 content（`content.ts:12399`）：

| 步 | 动作 | 时机 |
| --- | --- | --- |
| 0 | 若已濒死或 `hp > 0` → 结束；否则把角色插入 `_status.dying` 队首 | `dying` |
| 1 | 若 `hp > 0` 或 `nodying` → 移出濒死列表并结束；否则进入求桃 | — |
| 2 | 若 `hp <= 0` 且未 `nodying` 且未 `player.nodying` → `player.die()` | — |

### 4.3 求桃（`_save`）

步 1 创建 `_save` 事件，其 content 定义在 `content.ts:14`：

1. **起始角色**：按顺序取第一个是角色的值：`_status.currentPhase` → `event.source` → `event.player`（濒死者）→ `game.me` → `game.players[0]`；再从该角色起按座次找到第一个未离场角色。
2. **循环**：从起始角色开始，按座次逐个角色询问是否使用可救牌：
   - 可救条件：`player.canSave(dying)` 且 `player.isIn()`；
   - 可选牌：`lib.filter.cardSavable(card, player, dying)`（【桃】/【酒】等 `savable` 的牌）；
   - 注意：`filterTarget` 读的是 `_status.event.dying`，而不是循环里的 `dying` 变量；
   - 每名角色询问一次，未出牌则轮到下家，转完一圈（`acted` 集合）仍无人救 → 退出循环。
3. 每次有人出牌后，若濒死者 `hp > 0` → `trigger.untrigger()` 并退出；否则**同一名角色可继续被询问**（循环不推进）。

要点：

- **求桃不是从濒死者开始，而是从"当前回合角色"开始**（若当前回合角色不存在，才退到来源/濒死者）。这一点**与官方一致**：官方的多角色结算原则规定"从当前回合角色起逆时针依次响应"（官方 1.结算原则、2.18）。
- **每名角色每圈只被询问一次**（`acted` 集合）；若其出的牌没有救回，同一名角色会继续被询问（循环不推进）。
- 救回是通过 `changeHp` 检测 `_status.dying` 并 `finish()` 掉 `dying`/`_save` 实现的，而不是 `_save` 自己判断。

> 官方对照：官方濒死是"每名角色在**第一次**轮到其响应时才能发动相关技能"，【桃】/【酒】则可以在后续轮次继续使用（官方 2.18）。无名杀用"每圈每名角色只询问一次"近似了"第一次响应"，但两者的可观察差别在于：官方明确限制的是**技能**的发动次数，无名杀限制的是**询问**次数。

### 4.4 濒死的插入结算

濒死是**同步插入**的：`damage` 步 5 直接 `await player.dying(...)`，因此在濒死结算完成之前，伤害事件不会继续（`damageSource` 不会触发）。同理，一次伤害杀死一名角色时，死亡结算完整跑完后伤害事件才继续。

## 5. 死亡

### 5.1 死亡事件

`die` 的 content（`content.ts:12456`）：

| 步 | 动作 |
| --- | --- |
| 0 | 若死亡者是"轮首角色"则把 `_status.roundStart` 顺延；记录击杀统计；把角色从 `game.players` 移入 `game.dead`；重连 `next`/`previous`；`hp` 归零 |
| 1 | `player.dieAfter(source)`（模式钩子：亮身份、判胜负） |
| 2 | hook `checkDie`，触发 `die` |
| 3 | 移除标记、临时技能；把武将牌放回武将牌堆；**弃置该角色的所有牌**（`hejsx` 全区域） |
| 4 | `player.dieAfter2(source)`（模式钩子：击杀奖惩） |
| 5+ | 界面与按钮处理（不属于结算） |

### 5.2 死亡的可观察后果

- 死亡角色从 `game.players` 移除、进入 `game.dead`，其 `next`/`previous` 被跳过（座次环重连）。
- 死亡角色的**所有牌**（手牌、装备、判定区、扩展区、特殊区）被弃置。
- 死亡角色的临时技能被移除；标记被清理。
- 死亡后仍可能被某些效果指定为目标，条件是 `lib.card[name].deadTarget` 为真（如【桃园结义】不涉及死亡目标，但部分技能可以）；默认 `targetEnabled` 拒绝死亡角色（`library/index.js:11283`）。
- 死亡角色的 `die` 事件 `forceDie = true`，因此死亡结算本身不会被"角色已死亡"中断。

### 5.3 击杀归属

- `event.source` 是击杀者；`source.stat[].kill` 加 1。
- 击杀来源来自造成伤害/失去体力的 `reason.source`，因此**失去体力导致的死亡也有击杀者**（如果 `loseHp` 事件带了 source）。
- 无来源的死亡只记录"阵亡"。

> 【疑点】`die` 步 3 弃置所有牌发生在 `die` 时机**之后**。因此监听 `die` 的技能仍能读取死亡角色的手牌/装备；监听 `dieAfter`（即步 1）的技能同理。**没有任何时机是"牌已弃置"之后**——`dieAfter2` 在弃牌之后，但它是模式钩子，不属于通用时机。

## 6. 击杀奖惩

通用的死亡流程只负责"谁杀了谁"，奖惩由模式钩子 `dieAfter2` 实现。身份场的具体奖惩（杀死反贼摸三张、主公杀忠臣弃所有牌等）见 [09 身份场](./09-identity-mode.md) §5。

## 7. 历史与统计

| 记录 | 写入点 |
| --- | --- |
| `player.stat[].damaged` | 每次伤害结算时累加 `num`（`content.ts:12103`） |
| `source.stat[].damage` | 每次伤害结算时累加 `num`（`content.ts:12110`） |
| `player.getHistory("damage")` | 每次伤害结算时 push 伤害事件（`content.ts:12116`） |
| `source.getHistory("sourceDamage")` | 每次伤害结算时 push 伤害事件（`content.ts:12109`） |
| `player.stat[].gain` | 每次获得牌累加张数 |
| `game.getGlobalHistory("changeHp")` | 每次 `changeHp` push 事件（`content.ts:12329`） |

> 【疑点】"造成过伤害"与"受到过伤害"都以**伤害值**记录，且记录的是扣护甲之前的 `num`。因此护甲吸收的伤害在历史里仍算"造成过伤害"。

## 8. 疑点与不自洽汇总（本章）

| 编号 | 事实 |
| --- | --- |
| D-1 | 四个 `damageBegin` 时机没有语义区分，纯靠惯例分工。 |
| D-2 | `damageBegin4` 未 `await`，依赖 `waitNext` 兜底。 |
| D-3 | 伤害在 `damage` 时机时数值尚未扣护甲，`damage` 与 `changeHp` 看到的数值不同。 |
| D-4 | `unreal` 伤害跳过了 `damageBegin1-4` 与 `damageBefore/Begin`，但保留 `damageEnd/After`。 |
| D-5 | "回复 0 点"与"满血回复"的短路位置不同，时机触发情况不同。 |
| D-6 | `_lianhuan2` 被 `notLink()` 引用但不存在。 |
| D-7 | 传导伤害复制的是原伤害结算后的 `num`（含加伤、不含护甲吸收）。 |
| D-8 | 濒死求桃从"当前回合角色"开始，而不是从濒死者开始。 |
| D-9 | 死亡弃牌发生在 `die` 时机之后，没有"弃牌后"的通用时机。 |
| D-10 | `changeHp` 不检查濒死，把体力直接改到 0 以下不会触发濒死。 |
| D-11 | 伤害值为负时会回复体力，随后以 `damageZero` 收尾。 |
| D-12 | 对已死亡/已离场角色调用 `damage()` 完全不结算（`forceDie` 设置得太晚）。 |
| D-13 | `recover` 的默认回复量复用了伤害的 `baseDamage \|\| 1` 公式。 |
| D-14 | `_save` 的 `filterTarget` 读 `_status.event.dying` 而非闭包变量。 |
| D-15 | 护甲完全吸收时体力不变，但 `changeHp` 仍触发 → 仍会解除横置并传导属性伤害。 |
