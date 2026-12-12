# 八、技能

本文件只覆盖"技能如何参与结算"的通用机制。具体的武将技能不在本文范围；标包/军争里以技能形式实现的牌效果（【八卦阵】【仁王盾】【诸葛连弩】等）见 [10](./10-basic-cards.md) 与 [12](./12-equip-cards.md)。

## 1. 技能的表示

一个技能就是 `lib.skill[技能名]` 上的一个对象。它在结算中扮演四种角色之一（可以同时是多种）：

| 角色 | 关键字段 | 什么时候执行 |
| --- | --- | --- |
| 触发技 | `trigger`、`filter`、`cost`、`content` | 某个时机被触发时 |
| 主动技 | `enable`、`filterCard`、`selectCard`、`filterTarget`、`selectTarget`、`content` | 玩家在出牌阶段/响应窗口选择发动时 |
| 视为技 | `viewAs`、`viewAsFilter`、`filterCard`、`position` | 玩家选择"把某些牌当作另一张牌"时 |
| 规则修改 | `mod` | 被 `game.checkMod` 查询时 |

## 2. 技能的获得与展开

### 2.1 四个技能层

角色的技能集合由四层合并：

| 层 | 字段 | 说明 |
| --- | --- | --- |
| 常驻 | `player.skills` | `addSkill` 写入 |
| 附加 | `player.additionalSkills` | 按来源分组，`addAdditionalSkill` 写入 |
| 隐藏 | `player.hiddenSkills` | 暗置技能，部分规则下不可见 |
| 临时 | `player.tempSkills` | 带过期条件，`addTempSkill` 写入 |

实际可用技能 = 四层合并后 `game.expandSkills()` 的结果（再并上 `lib.skill.global`）。

### 2.2 `group` 与 `subSkill` 的展开

`game.expandSkills(skills, subSkill)`（`game/index.js:10140`）：

- 对每个技能，若 `info.group` 存在，把 `group` 里的技能名加入列表（且必须已存在于 `lib.skill`）；
- `subSkill` 为真时，把 `subSkill` 展开成 `${技能名}_${子技能名}`。

因此"技能 A 拥有技能 B"是通过 `group` 实现的；`subSkill` 只是命名约定，展开后是独立技能。

> 【疑点】`expandSkills` 只展开一层就会返回（`addArray` 不递归）。因此"A group B，B group C"时 C 不会被展开，除非另有代码再调用一次。

### 2.3 全局技能：名字以下划线开头

`game.finishSkill` 的最后一步：

```js
if (skillId[0] === "_") {
	game.addGlobalSkill(skillId);
}
```

（`game/index.js:8834`）

即：**任何以 `_` 开头的技能都会被自动注册为全局技能**，对所有角色生效。标包/军争中属于这一类的是：

- `_wuxie`（无懈可击的响应框架）
- `_lianhuan` / `_lianhuan4`（铁索传导）
- `icesha_skill`（不是下划线开头，由【杀】的 `global` 字段注册，是另一种全局技能来源）

`game.addGlobalSkill` 会把技能名加入 `lib.skill.global`，并按 `trigger` 注册到 `lib.hook`。

### 2.4 装备技能

装备牌通过 `skills: [...]` 声明它提供的技能。装备进场时 `addEquipTrigger` 授予，离场时撤销；只有当其它装备也不再提供同一技能时才真正移除。

因此装备技能"随装备存在而存在"，不需要 `equipSkill: true` 之类的判定。

### 2.5 技能初始化钩子

- `init(player, skill)`：获得技能时（`addSkill` 中）调用一次。
- `init2(player, skill)`：同样在获得时调用，用于更晚的初始化。
- `onremove(player, skill)`：失去技能时调用。
- `mark`/`marktext`/`intro`：显示用标记，不参与规则。

## 3. 技能的失去

`removeSkill(skill)` 从 `player.skills` 移除并调用 `onremove`，同时撤销触发器。若该技能来自装备，装备离场时也会走同一路径。

> 【疑点】`removeSkill` 只处理 `player.skills` 一层；从 `additionalSkills`/`hiddenSkills`/`tempSkills` 中移除需要用各自的接口。一个技能同时存在于多层时，"移除"是否彻底取决于调用方选对了接口。

## 4. 触发技

### 4.1 声明

```js
trigger: { player: "damageEnd" }           // event.player 是自己
trigger: { source: "damageSource" }        // event.source 是自己
trigger: { target: "useCardToTarget" }     // event.target 是自己
trigger: { global: "phaseJieshuBegin" }    // 全局
```

值可以是字符串或字符串数组。`lib.relatedTrigger` 允许动态时机（如 `phaseAny` 展开为所有阶段名）。

### 4.2 发动判定顺序

1. `lib.filter.filterTrigger`（见 [02](./02-settlement-mechanics.md) §4.4）判断"能不能被收集"；
2. `arrangeTrigger` 按 `priority` 排序并逐个询问；
3. `createTrigger` 决定"发不发动"：
   - `forced` → 直接发动（**不执行 `cost`**）；
   - `direct` → 直接发动；
   - `cost` 是函数 → 执行 `${skill}_cost` 事件，用其结果决定；
   - 否则 → `chooseBool`，AI 取 `check(...)`。

### 4.3 `cost` 与 `content`

- `cost` 的返回值写入 `event.result`；`result.bool` 决定是否发动。
- 发动后创建以**技能名**为事件名的事件，`content = info.content`，并把 `result.targets`、`result.cards`、`result.cost_data` 传给该事件。
- 因此技能 content 里可以读 `event.targets`、`event.cards`、`event.cost_data`。

### 4.4 `check` 与 `frequent`

- `check(event, player, triggername, indexedData)`：AI 判断"是否值得发动"，同时作为玩家确认框的默认值。
- `frequent`：可以自动发动（不弹确认）；`frequent: "check"` 时用 `check` 的结果决定。
- `silent`：不显示 popup，且 `finishSkill` 会自动补 `forced: true`（见 §6.3）。

## 5. 主动技与视为技

### 5.1 `enable`

`enable` 决定技能在什么上下文可用：

- `"phaseUse"` → 出牌阶段（`filterEnable` 把 `event.type === "phase"` 视为出牌阶段）；
- `"chooseToUse"` → 响应使用；
- `"chooseToRespond"` → 响应打出；
- 字符串 → 与事件名相等；
- 数组 → 任一满足；
- 函数 → 以事件为参数。

### 5.2 主动技的选择字段

`filterCard`/`selectCard`/`position`/`filterTarget`/`selectTarget`/`check` 与牌的对应字段同义（见 [05](./05-use-and-respond.md) §3）。技能发动后，选中的牌与目标写入 `event.cards`/`event.targets`。

### 5.3 视为技

`viewAs` 把选中的实体牌当作另一张牌使用/打出：

- `viewAs` 是对象/字符串 → 直接生成虚拟牌；
- `viewAs` 是函数 → 以"所选实体牌、玩家"为参数调用；
- `filterCard` 约束可选实体牌，`position` 约束来源区域，`viewAsFilter` 约束技能按钮是否出现。

视为技的完整转化流程见 [05](./05-use-and-respond.md) §4。

## 6. 限制与特殊字段

### 6.1 `usable`

- 触发技的 `usable` 用 `player.getStat("triggerSkill")[skill]` 计数，达到上限后 `filterTrigger` 拒绝；
- 主动技的 `usable` 用 `get.skillCount(skill, player)`（即 `getStat("skill")`）计数，达到上限后 `filterEnable` 拒绝。

两套计数互不相干。

### 6.2 `round`

`round: n` 表示"每 n 轮一次"。`finishSkill` 会：

- 自动创建 `${skill}_roundcount` 技能，并把它 group 进主技能；
- 该子技能在 `roundStart` 时维护标记；
- `filterTrigger`/`filterEnable` 用 `round - (game.roundNumber - player.storage[skill + "_roundcount"]) > 0` 判断是否已用。

> 【疑点】`round` 的初始 storage 被写成 `1 - round`（`game/index.js:8769`），因此**第一轮恒可用**；而触发技的冷却起点只有技能自己写 storage 才会更新（引擎只在主动技路径写入），所以触发技的 `round` 限制实际上可能永远不生效。

### 6.3 `silent`

`finishSkill`：

```js
if (info.silent) {
	if (!("forced" in info)) info.forced = true;
	if (!("popup" in info)) info.popup = false;
}
```

即 `silent` 会**隐式把技能变成强制技**。

### 6.4 `limited`

`finishSkill` 自动补 `mark: true`、`intro.content = "limited"`、`skillAnimation: true`、`init: storage[skill] = false`。"是否已发动"由 `storage[skill]` 表示。

> 【疑点】`limited` **不参与任何发动判定**：引擎没有"限定技是否已发动"的门槛，完全依赖技能自己检查 `storage`。`limited` 只做标记、初始化与动画开关。

### 6.5 `priority`

`get.priority(skill)` = `priority * 100 + (silent ? 1 : 0) - (equipSkill ? 25 : 0) - (cardSkill ? 50 : 0) - (ruleSkill ? 75 : 0)`。结果缓存在 `info._priority`。

> 【疑点】缓存没有失效接口；运行期改 `priority`/`silent`/`cardSkill` 不会生效。

## 7. 技能标签（`hasSkillTag`）

`player.hasSkillTag(tag, hidden, arg, globalskill)`（`player.js:13784`）：

1. 取 `getSkills(hidden)`，默认并上 `lib.skill.global`；
2. `expandSkills`；
3. 逐个技能看 `info.ai[tag]`：
   - 若有 `ai.skillTagFilter` 且返回 `false` → 跳过；
   - `ai[tag] === true` → 命中；
   - `ai[tag] === arg`（宽松相等）→ 命中。

**技能标签是放在 `ai` 对象里的**，因此很多"规则性"的标签（`unequip2`、`nomingzhi`、`respondSha`、`freeShan`、`directHit_ai` 等）实际是 AI 字段承载规则。

> 【疑点】`hasSkillTag` 用 `==` 比较 `arg` 与 `ai[tag]`，因此 `0 == false`、`"" == false` 都会成立。类型不符时只打 `console.warn`，不报错。

## 8. 隐藏技能与明置

- `hiddenSkills` 中的技能在 `filterTrigger` 里走特殊分支：若模式不是国战且技能不在"可见技能"里 → 拒绝；`noHidden` 技能同样拒绝。
- 技能发动时若来自隐藏技能，会触发 `triggerHidden`；来自不可见技能触发 `triggerInvisible`。
- 身份场没有暗将机制，因此这些分支在本规则集范围内基本不触发。

## 9. 疑点与不自洽汇总（本章）

| 编号 | 事实 |
| --- | --- |
| S-1 | `expandSkills` 只展开一层，`group` 链不会递归。 |
| S-2 | `removeSkill` 只处理 `player.skills` 一层。 |
| S-3 | 触发技与主动技的 `usable` 计数是两套。 |
| S-4 | `silent` 隐式变成 `forced`，从而**跳过 `cost`**。 |
| S-5 | `_priority` 缓存无失效接口。 |
| S-6 | `hasSkillTag` 用宽松相等比较，类型错误只警告。 |
| S-7 | 大量规则性标签放在 `ai` 字段里。 |
| S-8 | `_` 前缀自动全局化，是一个隐式命名约定，没有显式声明。 |
