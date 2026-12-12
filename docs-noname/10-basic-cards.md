# 十、基本牌

标包与军争的基本牌共四种牌名：【杀】【闪】【桃】【酒】。其中【酒】由军争提供，【杀】的属性版本（火【杀】、雷【杀】）也由军争提供。

| 牌名 | 类别 | 标包张数 | 军争张数 | 合计 |
| --- | --- | --- | --- | --- |
| 【杀】 | 基本 | 30 | 14（火 5、雷 9） | 44 |
| 【闪】 | 基本 | 15 | 9 | 24 |
| 【桃】 | 基本 | 8 | 4 | 12 |
| 【酒】 | 基本 | — | 5 | 5 |

（来源：`card/standard.js:4784`、`card/extra.js:1484` 的 `list` 段；标包牌堆共 108 张，军争共 53 张）

## 1. 【杀】

### 1.1 牌面与类别

- 牌面文字：`出牌阶段，对你攻击范围内的一名角色使用。其须使用一张【闪】，否则你对其造成1点伤害。`（`card/standard.js:4730`）
- 类别：`type: "basic"`，无子类（`card/standard.js:103`）。

### 1.2 使用条件

- `enable: true`：出牌阶段可用，也可以在技能要求"使用【杀】"时使用。
- 次数：`usable: 1`、`updateUsable: "phaseUse"`（`card/standard.js:105`）。
- 目标：`selectTarget: 1`（恰好一名），`filterTarget: player !== target`（不能指定自己）。
- 距离：`range(card, player, target) { return player.inRange(target); }`（`card/standard.js:108`），即目标必须在攻击范围内。

### 1.3 次数规则

- 上限只在**使用者自己的出牌阶段内**检查：`updateUsable === "phaseUse"` 时，只有"当前事件的父事件是 `phaseUse` 且该阶段属于本人"才真正比较次数，其余上下文一律视为可用（`library/index.js:11088`）。
- 计数按**牌名**：普通【杀】、火【杀】、雷【杀】、刺杀、以及【丈八蛇矛】转化的【杀】共用同一个 `sha` 计数。
- 【诸葛连弩】把上限改为 `Infinity`（统率三军/长坂坡为 `+3`）。
- `addCount: false` 的使用（如【青龙偃月刀】追加的【杀】）不写统计，不计次数。

说明：这与官方"出牌阶段限一次"一致——限制只作用于出牌阶段内的使用，回合外因效果使用【杀】不受该限制（官方 5、4.1）。

### 1.4 结算流程

【杀】的效果不在 `useCard` 事件里执行，而是在**每个目标一个**的名为 `sha` 的事件里执行（事件 `type = "card"`）。

1. **使用宣告**：`useCard` 事件的 `useCard0/1/2/useCard` 等时机。技能可在此改目标、加 `baseDamage`/`extraDamage`、写 `directHit`/`directHit2`。
   - 【酒】在 `useCard1` 把层数加进 `baseDamage`（军争提供）。
2. **`sha` 事件**：触发 `shaBefore` → `shaBegin`（【仁王盾】在 `shaBegin` 取消整个事件；【藤甲】在 `shaBefore` 取消无属性【杀】）。
3. **content**（`card/standard.js:134`）：
   1. 补默认值：`shanRequired = 1`、`baseDamage = 1`、`extraDamage = 0`。
   2. 循环要求目标**使用**一张【闪】，共 `shanRequired` 张。
      - `directHit`/`directHit2` 为真 → 不问【闪】。
      - `skipShan` 为真 → 直接视为已出【闪】（标包内无写入者，不可达）。
      - 否则 `target.chooseToUse(...)`，`type = "respondShan"`，只允许牌名 `shan` 且 `cardEnabled(..., "forceEnable")`。
   3. 判断"是否出了【闪】"：结果必须 `bool` 为真且 `result.result === "shaned"`。`"shaned"` 是【闪】自己的 content 写下的。
   4. 未出【闪】→ 触发 `shaHit` →（`unhurt` 为真则跳过）`target.damage(get.nature(event.card))` → 触发 `shaDamage`。
   5. 出了足量【闪】→ 触发 `shaMiss`；若 `shaMiss` 之后结果不再算"已出闪"且未 `unhurt`，仍然造成伤害（这是【贯石斧】的接口）。
   6. 稳定抵消 → `event.result = { bool: false }` → 触发 `shaUnhirt`（拼写如此）。

### 1.5 属性【杀】

- **属性不是牌名**：火【杀】/雷【杀】在实例化时把牌名改写成 `sha`，属性塞进第 4 项（`card.js:266`）。
- 属性决定 `damage` 事件的 `nature`，进而决定：是否传导（§见 [07](./07-damage-and-life.md) §2）、是否被【藤甲】加成、是否被【仁王盾】按颜色判定等。
- `stab`（刺杀）**不是伤害属性**：`player.damage` 会显式排除 `stab`（`player.js:8950`），刺杀造成普通伤害。
- 标包牌堆**没有任何属性【杀】**；火/雷【杀】由军争提供，冰【杀】由应变篇提供，刺杀由用间篇提供。
- 牌信息里的 `nature: ["thunder", "fire", "kami", "ice"]`（`card/standard.js:102`）在核心中没有读取者，是**声明性的**字段。

### 1.6 刺杀

刺杀（`stab`）是"用间篇"的牌，但规则写在标包的【杀】里：

- 目标若用手牌响应了【杀】且仍有手牌，须再弃一张手牌，否则此【杀】**依然造成伤害**（`card/standard.js:254`）。
- 该路径**不触发 `shaMiss`**：弃牌失败直接造成伤害，因此【青龙偃月刀】/【贯石斧】在这条路上没有响应时机；弃牌成功才触发 `shaMiss`。

### 1.7 与防具的交互

| 防具 | 交互 | 依据 |
| --- | --- | --- |
| 【仁王盾】 | 黑色【杀】在 `shaBegin` 直接取消整个 `sha` 事件（连【闪】都不问） | `card/standard.js:3488` |
| 【八卦阵】 | 需要【闪】时可判定，红色则视为使用【闪】 | `card/standard.js:4070` |
| 【藤甲】 | `shaBefore` 取消**无属性**【杀】；火属性伤害 +1 | `card/extra.js:1280` |
| 【白银狮子】 | 伤害 > 1 时压到 1 | `card/extra.js` |

【青釭剑】通过给目标加 `qinggang2`（提供 `unequip2` 标签）使防具失效；各防具需**自己**检查该标签才会失效。

### 1.8 疑点

- `event.unhurt`、`event.skipShan` 在核心中只读不写，标包内不可达。
- `sha` 事件名同时是时机前缀，因此存在 `shaBefore`/`shaBegin`/`shaEnd`/`shaAfter` 四个时机；标包内只有【仁王盾】用 `shaBegin`。
- 【杀】的 content 在伤害前调用 `get.damageEffect(...) < 0` 决定是否打 `sha_notshan` 标记，把 AI 判据写进了结算流程。
- 技能名拼写 `shaUnhirt`（不是 `shaUnhurt`），类型定义里也是这个拼写。

## 2. 【闪】

- 牌面文字：`抵消一张【杀】。`（`card/standard.js:4731`）
- 类别：`type: "basic"`，`notarget: true`，`nodelay: true`。
- 使用条件：**没有 `enable`**。因此它不能作为普通牌"使用"，只能以 `"forceEnable"` 的方式被要求使用（如【杀】要求使用【闪】）。
- 次数：没有 `usable`，不受次数限制。
- content（`card/standard.js:546`）：

  ```js
  async content(event, trigger, player) {
  	event.result = "shaned";
  	event.getParent().delayx = false;
  	await game.delay(0.5);
  }
  ```

  **唯一的规则效果是 `event.result = "shaned"`**；"是否抵消"由【杀】自己读取这个值判断。

- 疑点：牌面写"抵消一张【杀】"，但【闪】本身不做任何抵消动作；任何读 `result.result === "shaned"` 的牌都共享这套语义。

## 3. 【桃】

- 牌面文字：`①出牌阶段，对自己使用，目标角色回复1点体力。②当有角色处于濒死状态时，对该角色使用。目标角色回复1点体力。`（`card/standard.js:4732`）
- 类别：`type: "basic"`，`toself: true`。
- 使用条件：
  - 出牌阶段：`enable(card, player) { return player.isDamaged(); }`——**满血时不能使用**。
  - 濒死救助：`savable: true`，由 `_save` 流程用 `lib.filter.cardSavable` 过滤牌；`cardSavable` **不检查 `enable`**，所以满血角色仍可用【桃】救他人。
- 目标：`selectTarget: -1` + `filterTarget: target === player && target.isDamaged()`。
  - 出牌阶段只能对自己用（且必须已受伤）。
  - 濒死救助时目标由 `_save` 指定为濒死角色，**不经过 `filterTarget`**。
- 结算：`await event.target.recover()`，回复 1 点。

疑点：

- 牌面写"目标角色回复1点体力"，实现只允许对自己用；对他人只能在濒死流程。
- `selectTarget: -1` 与 `toself: true` 叠加后，实际目标恒为"自己（若已受伤）"。

说明：官方牌面是"对已受伤的**你**使用"（官方 5），实现与官方一致；无名杀自己的牌面文字写成"目标角色"，才产生了歧义。

## 4. 【酒】

### 4.1 牌面与类别

- 牌面文字：`①每回合限一次。出牌阶段，对你自己使用。本回合目标角色使用的下一张【杀】的伤害值基数+1。②当你处于濒死状态时，对你自己使用。目标角色回复1点体力。`（`card/extra.js:1445`）
- 类别：`type: "basic"`，`toself: true`。

### 4.2 使用条件

- 出牌阶段：`enable: () => true`，恒可使用（与体力、手牌无关）。
- 濒死救助：`savable(card, player, dying) { return dying === player || player.hasSkillTag("jiuOther", null, dying, true); }`。默认只能救自己；带 `jiuOther` 标签者可救他人（标包/军争内没有这种技能）。
- 目标：`selectTarget: -1`、`filterTarget` 只允许自己，但 `modTarget: true` 会在 `filterTarget` 为假时兜底放行——见疑点。

### 4.3 次数

- `usable: 1`，按 `stat.card.jiu` 计数，每回合开始清零 → 每回合限一次。
- **濒死使用不受该限制，且会返还次数**：`_save` 的 `chooseToUse` 只用 `cardSavable` 过滤，不走 `cardUsable`；【酒】的 content 在濒死分支把 `stat.card.jiu--`（`card/extra.js:92`）。因此同一回合可以"出牌阶段一次 + 濒死一次"。

### 4.4 结算

【酒】的 content 分两支（`card/extra.js:87`）：

**濒死分支**（`target.isDying()` 或父事件 `type === "dying"`）：

1. `target.recover()`（回复 1 点）；
2. 返还次数。

**非濒死分支**：

1. 取第一张实体牌作为"被赋予效果的牌"；
2. `target.storage.jiu += event.baseDamage`（默认 1）；
3. 给目标加上触发技 `jiu`。

`jiu` 技能（`card/extra.js:1062`）在**下一张【杀】的 `useCard1`** 时：

```js
if (!trigger.baseDamage) { trigger.baseDamage = 1; }
trigger.baseDamage += player.storage.jiu;
```

即把累加值一次性加到该【杀】的 `baseDamage` 上，然后立即 `removeSkill("jiu")` 并清空 storage。

兜底：`jiu2` 在 `useCardAfter` 与 `phaseAfter` 时移除 `jiu` 技能——若本回合没使用【杀】，酒的效果在本回合结束时失效。

### 4.5 交互

- **叠加**：`storage.jiu` 是累加器。多次获得酒效果（例如某些技能把牌当【酒】）会合并加到下一张【杀】上，不是分成多次。
- **属性【杀】**：酒只加 `baseDamage`，不改属性；酒 + 火【杀】= 2 点火焰伤害。
- **与加伤的先后**：酒在 `useCard1` 改 `baseDamage`；【古锭刀】在 `damageBegin1` +1；【藤甲】在 `damageBegin3` +1；【白银狮子】在 `damageBegin4` 把 `num` 压到 1（会吃掉前面所有加伤）。

### 4.6 疑点

- 牌面写"对你自己使用"，但 `modTarget: true` 使 `targetEnabled` 对任意角色为真，`filterTarget` 的自限被旁路；代码层面可以把【酒】指定给他人，效果会加在他人身上。
- "每回合限一次"与濒死分支不一致（濒死不受限且返还次数）。
- `lianheng: true` 是死字段，无消费点。

官方对照：官方【酒】明确"对**你**使用"（官方 5），因此"可以指定他人"是与官方的可观察偏差；"濒死使用不受每回合一次限制"则与官方"①②两种用法"一致。

## 5. 与【杀】相关的虚拟牌类型

标包文件开头有一批只有 `ai` 字段的"伪牌"：`damage`、`draw`、`losehp`、`recover`、`firedamage`、`thunderdamage`、`icedamage`、`respondShan`。

- 它们**不是牌**：没有 `type`、没有 `content`，不进入牌堆，不能使用。
- 只作为参数传给 AI 评估函数，例如 `get.effect(目标, { name: "damage" }, 来源, 立场)`。
- `respondShan` 这个名字在结算代码里还被用作**事件类型**（【杀】要求出【闪】时给 `chooseToUse` 打 `type: "respondShan"`），两者只是同名，不是同一件事。

## 6. 疑点与不自洽汇总（本章）

| 编号 | 事实 |
| --- | --- |
| B-1 | 【杀】的 `unhurt`/`skipShan` 只读不写，标包内不可达。 |
| B-2 | 【闪】不做抵消动作，只写 `"shaned"`；抵消语义在【杀】里。 |
| B-3 | 【桃】牌面允许对他人使用，实现只允许对自己（濒死流程例外）。 |
| B-4 | 属性【杀】的牌信息 `nature` 字段无人读取；属性来自牌实例。 |
| B-5 | `stab` 不作为伤害属性，改为弃牌要求，且该路径跳过 `shaMiss`。 |
| B-6 | 【杀】的 content 里混入了 AI 判据（`get.damageEffect`）。 |
| B-7 | 一批"伪牌"（`damage`/`draw`/…）没有 `type`，只能用于 AI 估值。 |
