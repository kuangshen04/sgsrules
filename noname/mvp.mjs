import assert from 'node:assert/strict';
import { Game } from './engine.mjs';

const two = [['甲', '主公', 4], ['乙', '反贼', 4]];
const four = [...two, ['丙', '忠臣', 4], ['丁', '内奸', 4]];
const hand = (g, p, name, face) => g.card(name, { ...face, owner: p, zone: '手牌' });
const equip = (g, p, name) => g.card(name, { owner: p, zone: '装备' });
const played = (g, p, fn) => {
  g.on('出牌阶段·开始', fn, { owner: p });
  g.runTurn(p, { list: ['出牌'] });
};
const seen = (g, text) => g.trace.some(line => line.trim() === text);
const fillers = (g, n) => { for (let i = 0; i < n; i++) g.card('桃', { suit: '♥' }); };
const present = value => typeof value === 'string' ? value : JSON.stringify(value);
const checks = new Map();
const gaps = new Map();
const check = (id, name, fn) => checks.set(id, { name, fn });
const gap = (id, name, left, right, fn) => gaps.set(id, { name, left, right, fn });

function demo() {
  const actions = [];
  const g = new Game([two[0], ['乙', '反贼', 2]], { choose: ({ kind, player, options }) => {
    if (kind === '出牌') return actions.shift();
    if (kind === '使用闪' && player.id === '乙') return options[0];
  } });
  const [a, b] = g.players;
  const kill = g.card('杀');
  const arrows = g.card('万箭齐发');
  const duel = g.card('决斗');
  g.card('闪');
  const dodge = g.card('闪');
  g.card('过河拆桥'); g.card('酒'); g.card('无中生有');
  fillers(g, 3);
  g.on('游戏开始', () => assert.deepEqual(g.players.map(p => g.hand(p).length), [0, 0]));
  g.start();
  assert.deepEqual(g.players.map(p => g.hand(p).length), [4, 4]);
  assert.ok(!seen(g, '摸牌·开始'));
  actions.push({ card: kill, targets: [b] }, { card: arrows }, { card: duel, targets: [b] });
  g.run(1);
  assert.equal(g.result, '胜');
  assert.equal(b.hp, 0);
  assert.equal(dodge.zone, '弃牌堆');
  assert.equal(g.history.filter(h => h.kind === '伤害').length, 2);
  assert.ok(!seen(g, '死亡时 [乙]'));
  return g;
}

check('game', '标准双人身份局从空手开局到终局', demo);
check('lifecycle', '跳过、前置结束、取消及事件队列', () => {
  const g = new Game(two);
  const order = [];
  g.on('父·前置', e => {
    order.push('甲');
    e.next.push(() => g.event('子', {}, () => order.push('子')));
    e.after.push(() => order.push('延迟'));
    e.finished = true;
  });
  g.on('父·前置', () => order.push('乙'));
  g.on('父·省略', () => order.push('省略'));
  g.event('父', {}, () => assert.fail('内容应省略'));
  assert.deepEqual(order, ['甲', '子', '乙', '省略', '延迟']);
  g.on('取消样例·开始', e => { e.cancelled = true; });
  g.event('取消样例', {}, () => assert.fail('内容应取消'));
  assert.ok(seen(g, '取消样例·取消'));
  assert.ok(!seen(g, '取消样例·收尾'));
  g.event('跳过样例', { skipped: true }, () => assert.fail('内容应跳过'));
  assert.ok(seen(g, '跳过样例·跳过'));
  assert.ok(!seen(g, '跳过样例·前置'));
  return g;
});
check('counts', '同回合额外出牌阶段重置杀，不重置酒；基本牌按名称计数', () => {
  const actions = [];
  const g = new Game(two, { choose: ({ kind }) => kind === '出牌' ? actions.shift() : undefined });
  const [a, b] = g.players;
  const first = hand(g, a, '杀');
  const fire = hand(g, a, '杀', { nature: '火' });
  const firstWine = hand(g, a, '酒');
  const secondWine = hand(g, a, '酒');
  actions.push({ card: firstWine }, { card: first, targets: [b] }, { card: fire, targets: [b] }, undefined,
    { card: secondWine }, { card: fire, targets: [b] });
  g.runTurn(a, { list: ['出牌', '出牌'] });
  assert.equal(first.zone, '弃牌堆');
  assert.equal(fire.zone, '弃牌堆');
  assert.equal(secondWine.zone, '手牌');
  assert.equal(b.hp, 1);
  assert.equal(g.count(g.usage, a, '杀'), 2);
  assert.equal(g.count(g.usage, a, '酒'), 1);
  assert.equal(g.trace.filter(s => s.includes('拒绝出牌')).length, 2);
  return g;
});
check('responses', '闪的使用与打出分开记，群体牌按四组成组、逐目标结算', () => {
  const hits = [];
  const g = new Game(four, { choose: ({ kind, options }) => ['使用闪', '打出闪'].includes(kind) ? options[0] : undefined });
  const [a, b, c, d] = g.players;
  const sha = hand(g, a, '杀');
  const arrows = hand(g, a, '万箭齐发');
  const first = hand(g, b, '闪');
  const second = hand(g, b, '闪');
  for (const step of ['指定目标时', '成为目标时', '指定目标后', '成为目标后']) {
    g.on(`使用牌·${step}`, e => { if (e.card === arrows) hits.push(`${step}${e.target.id}`); });
  }
  g.on('对目标·结算开始', e => { if (e.card === arrows) hits.push(`开始${e.target.id}`); });
  g.on('万箭齐发·收尾', e => hits.push(`收尾${e.target.id}`));
  played(g, a, () => { g.use(a, sha, [b]); g.use(a, arrows); });
  assert.ok(g.history.some(h => h.kind === '使用' && h.card === first));
  assert.ok(g.history.some(h => h.kind === '打出' && h.card === second));
  assert.ok(!g.history.some(h => h.kind === '使用' && h.card === second));
  assert.deepEqual([b.hp, c.hp, d.hp], [4, 3, 3]);
  assert.deepEqual(hits, [...['指定目标时', '成为目标时', '指定目标后', '成为目标后'].flatMap(s => [b, c, d].map(p => s + p.id)), '开始乙', '收尾乙', '开始丙', '收尾丙', '开始丁', '收尾丁']);
  return g;
});
check('nullify', '两层无懈恢复原目标；单层只抵消一个目标且不开放收尾', () => {
  const g = new Game(four, { choose: ({ kind, options, target }) => kind === '无懈' && target?.id !== '丁' ? options[0] : undefined });
  const [a, b, c, d] = g.players;
  const arrows = hand(g, a, '万箭齐发');
  const one = hand(g, b, '无懈可击');
  const two = hand(g, c, '无懈可击');
  const later = () => hand(g, c, '无懈可击');
  g.on('万箭齐发·收尾', e => { if (e.target === b) later(); });
  played(g, a, () => g.use(a, arrows));
  assert.deepEqual([b.hp, c.hp, d.hp], [3, 4, 3]);
  assert.equal(one.zone, '弃牌堆');
  assert.equal(two.zone, '弃牌堆');
  assert.ok(!seen(g, '万箭齐发·收尾 [丙]'));
  return g;
});
check('movement', '获得复核：回原主则剔除，被第三方拿走则继续获得；装备替换不是弃置', () => {
  const g = new Game(four);
  const [a, b, c] = g.players;
  const back = hand(g, b, '闪');
  const stolen = hand(g, b, '桃');
  g.on('失去·收尾', e => {
    if (e.reason !== '测试获得') return;
    g.put(back, '手牌', b);
    g.put(stolen, '手牌', c);
  });
  assert.deepEqual(g.gain(a, [back, stolen], '测试获得'), [stolen]);
  assert.equal(back.owner, b);
  assert.equal(stolen.owner, a);
  const older = equip(g, a, '白银狮子');
  const next = hand(g, a, '仁王盾');
  a.hp = 2;
  played(g, a, () => g.use(a, next));
  assert.equal(a.hp, 3);
  assert.equal(older.zone, '弃牌堆');
  assert.equal(next.zone, '装备');
  assert.ok(!seen(g, '被弃置'));
  return g;
});
check('judge', '判定牌可改判、结果锁定后可取走；迟到的延时牌不进当次快照', () => {
  const g = new Game(two);
  const [a, b] = g.players;
  const delay = g.card('乐不思蜀', { owner: a, zone: '判定' });
  const original = g.card('杀', { suit: '♣' });
  const replacement = hand(g, b, '闪', { suit: '♥' });
  g.on('判定·改判', e => {
    assert.equal(a.judgements.at(-1), original);
    e.replace(replacement);
  });
  g.on('判定·结果确定后', e => {
    assert.equal(a.judgements.length, 0);
    assert.equal(e.result.success, true);
    g.gain(b, [e.card], '取得判定牌');
  });
  let late;
  g.on('判定阶段·延时锦囊', () => { late ??= g.card('兵粮寸断', { owner: a, zone: '判定' }); });
  g.runTurn(a, { list: ['判定', '出牌'] });
  assert.equal(replacement.owner, b);
  assert.equal(delay.zone, '弃牌堆');
  assert.equal(original.zone, '弃牌堆');
  assert.equal(late.zone, '判定');
  assert.ok(seen(g, '出牌阶段·开始'));
  return g;
});
check('dying', '连环等原伤害的濒死结束；同一人连续用桃；死亡奖惩在弃牌之后', () => {
  const g = new Game(four, { choose: ({ kind, player, options }) => kind === '救援' && player.id === '甲' ? options[0] : undefined });
  const [a, b, c] = g.players;
  a.hp = 3; b.hp = 1; c.hp = 4;
  b.linked = c.linked = true;
  const sha = hand(g, a, '杀', { nature: '火' });
  hand(g, a, '酒');
  hand(g, a, '桃'); hand(g, a, '桃');
  const deadCard = hand(g, b, '闪');
  fillers(g, 3);
  played(g, a, () => { g.use(a, g.hand(a).find(c => c.name === '酒')); g.use(a, sha, [b]); });
  assert.deepEqual([b.hp, c.hp], [1, 2]);
  assert.ok(!b.dead);
  const trace = g.trace.map(x => x.trim());
  assert.ok(trace.indexOf('濒死·收尾 [乙]') < trace.indexOf('伤害·前置 [丙]'));
  g.on('死亡时', e => assert.equal(g.hand(e.target).length, 1));
  g.on('死亡后', () => { assert.equal(deadCard.zone, '弃牌堆'); assert.equal(g.hand(a).length, 3); });
  g.damage(b, a, 1);
  assert.ok(b.dead);
  assert.equal(g.result, null);
  return g;
});
check('turn', '翻面取消与阶段跳过不同；额外回合不推进轮次', () => {
  const g = new Game(two);
  const [a, b] = g.players;
  b.faceDown = true;
  g.runTurn(a, { list: [] });
  g.runTurn(b, { list: ['摸牌'] });
  assert.equal(g.current, a);
  assert.equal(b.faceDown, false);
  assert.ok(seen(g, '回合·取消'));
  assert.ok(!seen(g, '摸牌阶段·跳过'));
  g.on('阶段变更', e => e.turn.skip.add('摸牌'));
  g.runTurn(b, { extra: true, list: ['摸牌'] });
  assert.ok(seen(g, '摸牌阶段·跳过'));
  assert.equal(g.round, 1);
  g.runTurn(a, { list: [] });
  assert.equal(g.round, 2);
  return g;
});
check('empty-deck', '牌堆空先洗弃牌堆，两边都空才平局', () => {
  const g = new Game(two);
  const [a] = g.players;
  const c = g.card('杀', { zone: '弃牌堆' });
  g.draw(a, 1);
  assert.equal(c.owner, a);
  assert.equal(g.result, null);
  g.draw(a, 1);
  assert.equal(g.result, '平局');
  assert.equal(g.trace.filter(s => s.trim() === '洗牌·开始').length, 2);
  return g;
});

gap('priority', '跨座位技能先比优先级，还是先按座次',
  ['同组先比优先级', '乙→甲'], ['普通组先按座次', '甲→乙'], rulings => {
    const g = new Game(two, { rulings });
    const [a, b] = g.players;
    const order = [];
    g.on('样例·开始', () => order.push('甲'), { owner: a, priority: 1 });
    g.on('样例·开始', () => order.push('乙'), { owner: b, priority: 9 });
    g.event('样例', { player: a }, () => {});
    return [g, order.join('→')];
  });
gap('roundEnd', '新一轮第一个回合的前置读到旧轮还是新轮',
  ['时间轴：前置先于轮次判定', '前置:1 → 轮末:1 → 轮首:2'], ['轮末在回合之外且前置已加一', '轮末:1 → 前置:2 → 轮首:2'], rulings => {
    const g = new Game(two, { rulings });
    const [a, b] = g.players;
    g.runTurn(a, { list: [] }); g.runTurn(b, { list: [] });
    const order = [];
    g.on('回合·前置', () => order.push(`前置:${g.round}`));
    g.on('轮末', () => order.push(`轮末:${g.round}`));
    g.on('轮首', () => order.push(`轮首:${g.round}`));
    g.runTurn(a, { list: [] });
    return [g, order.join(' → ')];
  });
gap('nullifyWindow', '无懈发生在目标的开始还是生效前',
  ['生效前才询问', '生效前钩子已触发'], ['开始窗口即抵消', '生效前钩子未触发'], rulings => {
    const g = new Game(two, { rulings, choose: ({ kind, options }) => kind === '无懈' ? options[0] : undefined });
    const [a, b] = g.players;
    const c = hand(g, a, '无中生有');
    hand(g, b, '无懈可击');
    let before = false;
    g.on('对目标·生效前', e => { if (e.card === c) before = true; });
    played(g, a, () => g.use(a, c));
    assert.equal(g.hand(a).length, 0);
    return [g, before ? '生效前钩子已触发' : '生效前钩子未触发'];
  });
check('use-history', '整牌结束时历史已记入，处理区的实体牌仍可被获得', () => {
  const g = new Game(two);
  const [a, b] = g.players;
  const c = hand(g, a, '杀');
  g.on('使用牌·结束', () => {
    assert.ok(g.history.some(h => h.kind === '使用' && h.card === c));
    assert.equal(c.zone, '处理区');
    g.gain(b, [c], '收尾取得');
  });
  played(g, a, () => g.use(a, c, [b]));
  assert.equal(c.owner, b);
  return g;
});
gap('targetGroups', '改目标时，新目标要不要补跑当前这组时机',
  ['实时更新本组目标', '丙收到「指定目标时」'], ['只处理本组快照', '丙从「成为目标时」才参与'], rulings => {
    const g = new Game(four, { rulings });
    const [a, b, c] = g.players;
    const rope = hand(g, a, '铁索连环');
    let found = false;
    g.on('使用牌·指定目标时', e => {
      if (e.target === b) e.targets = [c];
      if (e.target === c) found = true;
    });
    played(g, a, () => g.use(a, rope, [b]));
    assert.equal(c.linked, true);
    return [g, found ? '丙收到「指定目标时」' : '丙从「成为目标时」才参与'];
  });
gap('borrowVictim', '借刀指定的被杀者是否也有独立的借刀无懈窗口',
  ['出杀对象只是参数', '丙的无懈留在手中'], ['两个都是锦囊目标', '丙在自己的窗口用掉无懈'], rulings => {
    const g = new Game(four, { rulings, choose: ({ kind, player, options, target }) => kind === '无懈' && player === target && player.id === '丙' ? options[0] : undefined });
    const [a, b, c] = g.players;
    const borrow = hand(g, a, '借刀杀人');
    const counter = hand(g, c, '无懈可击');
    const weapon = equip(g, b, '青釭剑');
    played(g, a, () => g.use(a, borrow, [b, c]));
    assert.equal(weapon.owner, a);
    return [g, counter.zone === '手牌' ? '丙的无懈留在手中' : '丙在自己的窗口用掉无懈'];
  });
gap('judgeOrder', '同一判定区的两张延时锦囊先结算哪张',
  ['旧牌先判', [true, true]], ['新牌先判', [false, false]], rulings => {
    const g = new Game(two, { rulings });
    const [a] = g.players;
    g.card('乐不思蜀', { owner: a, zone: '判定' });
    g.card('兵粮寸断', { owner: a, zone: '判定' });
    g.card('杀', { suit: '♥', rank: 7 });
    g.card('杀', { suit: '♣', rank: 7 });
    fillers(g, 2);
    g.runTurn(a, { list: ['判定', '摸牌', '出牌'] });
    return [g, [seen(g, '摸牌阶段·开始'), seen(g, '出牌阶段·开始')]];
  });
gap('zeroDamage', '伤害中途归零后，后续调整能否加回来',
  ['四窗口后才检查', 3], ['完整调整效果结束后复查并终止', 4], rulings => {
    const g = new Game(two, { rulings });
    const [a, b] = g.players;
    g.on('伤害·造成方调整①', e => { e.n = 0; });
    g.on('伤害·承受方调整①', e => { e.n++; });
    g.damage(b, a, 1);
    return [g, b.hp];
  });
gap('chainedReset', '只有连环起点重置，还是收到传导的角色也重置',
  ['只重置第一个承受者', [false, true, true]], ['传导承受者也重置', [false, false, false]], rulings => {
    const g = new Game(four, { rulings });
    const [a, ...targets] = g.players;
    for (const p of targets) p.linked = true;
    g.damage(targets[0], a, 1, '火');
    assert.deepEqual(targets.map(p => p.hp), [3, 3, 3]);
    return [g, targets.map(p => p.linked)];
  });
gap('deathCleanup', '死亡清理受保护牌是否触发「被弃置」',
  ['正常弃置后直接搬运', '入弃牌堆，不触发被弃置'], ['死亡弃置无视保护', '入弃牌堆，触发被弃置'], rulings => {
    const g = new Game(four, { rulings });
    const [a, b, c] = g.players;
    const protectedCard = hand(g, c, '桃');
    protectedCard.protected = true;
    let observed = false;
    g.on('被弃置', e => { if (e.cards.includes(protectedCard)) observed = true; });
    g.death(c, b);
    assert.equal(g.result, null);
    assert.equal(protectedCard.zone, '弃牌堆');
    assert.equal(a.hp, 4);
    return [g, observed ? '入弃牌堆，触发被弃置' : '入弃牌堆，不触发被弃置'];
  });

gap('deadSource', '已宣告的牌继续结算时，已死亡的使用者是否仍是新伤害来源',
  ['保留死亡来源', ['丙', '丙']], ['开启新伤害时清空死亡来源', [null, null]], rulings => {
    const g = new Game(four, { rulings });
    const [a, b, c, d] = g.players;
    b.hp = c.hp = 1;
    fillers(g, 3);
    const arrows = hand(g, c, '万箭齐发');
    g.on('万箭齐发·收尾', e => { if (e.target === b) assert.ok(b.dead); });
    g.on('伤害·扣体力后', e => {
      if (e.target === a) g.damage(c, a, 1);
    });
    played(g, c, () => g.use(c, arrows));
    assert.ok(c.dead && b.dead);
    assert.equal(d.hp, 3);
    assert.equal(g.result, null);
    const hit = g.history.find(h => h.kind === '伤害' && h.player === b);
    const death = g.history.find(h => h.kind === '死亡' && h.player === b);
    return [g, [hit.source?.id ?? null, death.source?.id ?? null]];
  });

check('adjustment-stop', '完整技能结束后复查归零；同窗口剩余技能也不执行', () => {
  const g = new Game(two);
  const [a, b] = g.players;
  g.on('伤害·造成方调整①', e => { e.n = 0; }, { priority: 2 });
  g.on('伤害·造成方调整①', () => assert.fail('归零后不再调度此处理器'));
  g.damage(b, a, 1);
  assert.equal(b.hp, 4);
  assert.ok(seen(g, '零伤害 [乙]'));
  assert.ok(!seen(g, '伤害·收尾 [乙]'));
  const second = new Game(two);
  second.on('伤害·造成方调整①', e => { e.n = 0; e.n++; });
  second.damage(second.players[1], second.players[0], 1);
  assert.equal(second.players[1].hp, 3);
  return g;
});
check('chain-after-death', '起点在濒死前重置，死亡后仍传播；被防止的传导不重置', () => {
  const g = new Game(four);
  const [a, b, c, d] = g.players;
  c.hp = 1;
  for (const p of [b, c, d]) p.linked = true;
  g.on('进入濒死', e => assert.deepEqual([e.target, c.linked, b.hp], [c, false, 4]));
  g.on('伤害·承受方调整②', e => { if (e.target === d) e.cancelled = true; });
  g.damage(c, a, 1, '火');
  assert.deepEqual([c.dead, b.hp, b.linked, d.hp, d.linked], [true, 3, false, 4, true]);
  return g;
});

const comparisons = {
  priority: ['priority', 'seat', 1],
  roundEnd: ['inside', 'outside', '轮末:1 → 前置:1 → 轮首:2'],
  nullifyWindow: ['effect', 'start', 1],
  targetGroups: ['dynamic', 'snapshot', 0],
  borrowVictim: ['parameter', 'target', 0],
  judgeOrder: ['oldest', 'newest', 1],
  zeroDamage: ['after', 'immediate', 1],
  chainedReset: ['origin', 'all', 1],
  deathCleanup: ['move', 'forced', 1],
  deadSource: ['keep', 'clear', 1],
};
const trace = process.argv.includes('--trace');
const [command = 'demo', id] = process.argv.slice(2).filter(s => s !== '--trace');
const printTrace = g => { if (trace) process.stdout.write(g.trace.join('\n') + '\n'); };
const runCheck = ({ name, fn }) => {
  const g = fn();
  process.stdout.write(`通过：${name}\n`);
  printTrace(g);
};
const runSource = (id, { left, right, fn }) => {
  const [, , expected] = comparisons[id];
  const [g, result] = fn({});
  assert.deepEqual(result, expected === 0 ? left[1] : expected === 1 ? right[1] : expected);
  return [g, result];
};
const runGap = (id, scenario) => {
  const { name, left, right, fn } = scenario;
  const [first, second, expected] = comparisons[id];
  const [a, x] = fn({ [id]: first });
  const [b, y] = fn({ [id]: second });
  const [g, actual] = runSource(id, scenario);
  assert.deepEqual(x, left[1]);
  assert.deepEqual(y, right[1]);
  assert.notDeepEqual(x, y);
  process.stdout.write(`\n${id}：${name}\n  对照甲 ${left[0]}：${present(x)}\n`);
  if (expected !== 0) printTrace(a);
  process.stdout.write(`  对照乙 ${right[0]}：${present(y)}\n`);
  if (expected !== 1) printTrace(b);
  process.stdout.write(`  源码口径（MVP 默认）：${present(actual)}\n`);
  printTrace(g);
};

if (command === 'demo') {
  const g = demo();
  process.stdout.write(`标准双人身份局：甲${g.result}，乙阵亡。\n${trace ? '' : '加 --trace 查看完整结算。\n'}`);
  printTrace(g);
} else if (command === 'test' && (!id || checks.has(id))) {
  for (const c of id ? [checks.get(id)] : checks.values()) runCheck(c);
  process.stdout.write(`\n${id ? 1 : checks.size} 项规则回归通过。\n`);
} else if (command === 'audit' && (!id || gaps.has(id))) {
  for (const [key, c] of id ? [[id, gaps.get(id)]] : gaps) runGap(key, c);
  process.stdout.write(`\n${id ? 1 : gaps.size} 项对照复现了不同的可观察结果。\n`);
} else {
  process.stdout.write('用法：node mvp.mjs demo|test [场景]|audit [场景] [--trace]\n');
  process.stdout.write(`test 场景：${[...checks.keys()].join('、')}\naudit 场景：${[...gaps.keys()].join('、')}\n`);
  if (!['help', '--help'].includes(command)) process.exitCode = 2;
}
