const delays = new Set(['乐不思蜀', '兵粮寸断', '闪电']);
const tricks = new Set(['无懈可击', '无中生有', '南蛮入侵', '万箭齐发', '桃园结义', '五谷丰登', '决斗', '顺手牵羊', '过河拆桥', '借刀杀人', '火攻', '铁索连环']);
const equips = new Map([
  ['诸葛连弩', ['武器', 1]], ['青釭剑', ['武器', 2]],
  ['八卦阵', ['防具']], ['仁王盾', ['防具']], ['藤甲', ['防具']], ['白银狮子', ['防具']],
  ['赤兔', ['进攻马']], ['的卢', ['防御马']],
]);
const phases = ['准备', '判定', '摸牌', '出牌', '弃牌', '结束'];
const attributes = new Set(['火', '雷', '冰', '神']);
const red = card => ['♥', '♦'].includes(card.suit);
const tally = (map, key) => map.set(key, (map.get(key) ?? 0) + 1);

const sourceRulings = {
  priority: 'seat', roundEnd: 'source', nullifyWindow: 'start', judgeOrder: 'newest',
  zeroDamage: 'immediate', chainedReset: 'all', deathCleanup: 'forced', deadSource: 'clear',
};

export class Game {
  constructor(seats, { choose = () => undefined, rulings = {}, local = 0 } = {}) {
    this.players = seats.map(([id, role, hp]) => ({
      id, role, hp, max: hp, armor: 0, dead: false, away: false, linked: false, faceDown: false,
      revealed: role === '主公' || seats.length === 2, judgements: [],
    }));
    this.deck = [];
    this.discard = [];
    this.cards = [];
    this.dying = new Set();
    this.stack = [];
    this.handlers = [];
    this.trace = [];
    this.history = [];
    this.usage = new Map();
    this.phaseUsage = new Map();
    this.current = null;
    this.lastNormal = null;
    this.round = 0;
    this.turn = null;
    this.phase = null;
    this.result = null;
    this.local = this.players[local];
    this.choose = choose;
    this.rulings = { ...sourceRulings, ...rulings };
  }

  log(text) { this.trace.push(`${'  '.repeat(this.stack.length)}${text}`); }
  active(p) { return p && !p.dead && !p.away; }
  order(start) {
    const i = Math.max(0, this.players.indexOf(start));
    return [...this.players.slice(i), ...this.players.slice(0, i)];
  }
  on(time, run, { owner = null, priority = 0, group = 0, when = () => true } = {}) {
    this.handlers.push({ time, run, owner, priority, group, when });
  }
  emit(time, event) {
    if (this.result) return;
    this.log(`${time}${event.target ? ` [${event.target.id}]` : ''}`);
    const seats = this.order(this.current ?? event.source ?? event.player ?? this.local);
    const seat = handler => handler.owner ? seats.indexOf(handler.owner) : -1;
    const handlers = this.handlers.filter(h => h.time === time).sort((a, b) => a.group - b.group || (
      this.rulings.priority === 'seat' && a.group === 0
        ? seat(a) - seat(b) || b.priority - a.priority
        : b.priority - a.priority || seat(a) - seat(b)
    ));
    const wasCancelled = event.cancelled;
    for (const h of handlers) {
      if (this.result || (event.cancelled && !wasCancelled) || event.stopped) break;
      if ((!h.owner || this.active(h.owner)) && h.when(event)) {
        this.event('处理器', { player: h.owner, cause: event }, child => h.run(event, child));
        this.drain(event);
        if (event.stopAdjustment?.()) break;
      }
    }
    event.stopped = false;
  }
  drain(e) {
    while (e.next?.length && !this.result) e.next.shift()();
  }
  event(name, params, content, cleanup = () => {}) {
    const e = { name, parent: this.stack.at(-1), next: [], after: [], ...params };
    if (this.result) return e;
    this.stack.push(e);
    const emit = time => { this.emit(`${name}·${time}`, e); this.drain(e); };
    try {
      if (e.skipped) emit('跳过');
      else {
        emit('前置');
        if (!this.result && !e.cancelled && !e.finished) e.beforeStart?.(e);
        if (!this.result && !e.cancelled) {
          if (e.finished) {
            if (!e.suppressEnd) emit('省略');
          } else {
            emit('开始');
            if (!e.cancelled && !e.finished && !this.result) {
              content(e);
              this.drain(e);
            }
            if (!e.cancelled && !e.suppressEnd) emit('结束');
            if (!e.cancelled && !e.suppressEnd) {
              emit('收尾');
              e.cancelledInCleanup = e.cancelled;
            }
          }
        }
        if (e.cancelled && !e.cancelledInCleanup) emit('取消');
      }
      if (!this.result) cleanup(e);
      while (e.after.length && !this.result) { e.after.shift()(); this.drain(e); }
      return e;
    } finally { this.stack.pop(); }
  }
  ask(kind, player, options, context = {}) {
    const choice = this.choose({ kind, player, options, ...context });
    if (choice !== undefined && !options.includes(choice)) throw new Error(`无效的 mock 选择：${kind}/${player.id}`);
    this.log(`选择 ${kind} ${player.id}: ${choice?.id ?? choice ?? '放弃'}`);
    return choice;
  }

  card(name, { suit = '♠', rank = 1, nature = '', zone = '牌堆', owner = null } = {}) {
    const c = { id: `${name}#${this.cards.length + 1}`, name, suit, rank, nature };
    this.cards.push(c);
    this.put(c, zone, owner);
    return c;
  }
  in(player, zone) { return this.cards.filter(c => c.owner === player && c.zone === zone); }
  owned(player) { return this.cards.filter(c => c.owner === player); }
  hand(p) { return this.in(p, '手牌'); }
  put(c, zone, owner = null) {
    const from = c.zone === '牌堆' ? this.deck : c.zone === '弃牌堆' ? this.discard : null;
    if (from) from.splice(from.indexOf(c), 1);
    Object.assign(c, { zone, owner, placed: this.moveNumber = (this.moveNumber ?? 0) + 1 });
    if (zone === '牌堆') this.deck.push(c);
    if (zone === '弃牌堆') this.discard.push(c);
  }
  lose(player, cards, zone, reason, source = player, owner = null) {
    return this.event('失去', { player, source, cards: cards.filter(c => c.owner === player), reason }, e => {
      e.cards = e.cards.filter(c => c.owner === player);
      const heal = e.cards.some(c => c.zone === '装备' && c.name === '白银狮子') && player.hp < player.max;
      for (const c of e.cards) this.put(c, zone, owner);
      if (e.cards.length) this.history.push({ kind: '失去', player, cards: [...e.cards], reason, turn: this.turn });
      if (heal) this.recover(player, 1);
    }).cards;
  }
  gain(player, cards, reason) {
    const origins = new Map(cards.map(c => [c, c.owner]));
    return this.event('获得', { player, cards: [...cards], reason }, e => {
      const valid = e.cards.filter(c => c.owner === origins.get(c) && !(c.owner === player && c.zone === '手牌'));
      for (const owner of this.order(this.current ?? player)) {
        const leaving = valid.filter(c => origins.get(c) === owner && c.owner === owner);
        if (leaving.length) this.lose(owner, leaving, '暂存', reason ?? '获得', player);
        if (this.result) return;
      }
      e.cards = valid.filter(c => c.zone !== '销毁' && (!origins.get(c) || c.owner !== origins.get(c)));
      for (const c of e.cards) this.put(c, '手牌', player);
      if (e.cards.length) this.history.push({ kind: '获得', player, cards: [...e.cards], reason, turn: this.turn });
    }).cards;
  }
  discardCards(player, cards, source = player, forced = false) {
    return this.event('弃置', { player, source, cards: cards.filter(c => forced || !c.protected) }, e => {
      e.cards = this.lose(player, e.cards, '弃牌堆', '弃置', source);
      if (e.cards.length) this.emit('被弃置', e);
    }).cards;
  }
  cleanup(cards) {
    for (const c of cards) if (c.zone === '处理区') this.put(c, '弃牌堆');
  }
  takeTop() {
    if (!this.deck.length) this.event('洗牌', {}, () => {
      // 固定洗牌排列，保证探针重复运行时输入相同。
      for (const c of [...this.discard].reverse()) this.put(c, '牌堆');
    });
    if (!this.deck.length && !this.result) this.over('平局');
    return this.deck[0];
  }
  take(n, zone, owner = null) {
    const cards = [];
    for (let i = 0; i < n && !this.result; i++) {
      const c = this.takeTop();
      if (c) { cards.push(c); this.put(c, zone, owner); }
    }
    return cards;
  }
  draw(player, n) {
    if (!this.active(player)) return;
    return this.event('摸牌', { player, n }, e => this.gain(player, this.take(e.n, '暂存'), '摸牌'));
  }
  equipped(p, slot) { return this.in(p, '装备').find(c => equips.get(c.name)?.[0] === slot); }
  equip(p, card) {
    const slot = equips.get(card.name)[0];
    this.event('装备', { player: p, card }, () => {
      const old = this.equipped(p, slot);
      if (old) this.lose(p, [old], '弃牌堆', '装备替换');
      if (!this.result && this.active(p) && card.zone === '处理区' && !this.equipped(p, slot)) this.put(card, '装备', p);
    });
  }
  distance(a, b) {
    if (a === b) return 0;
    const ring = this.order(a).filter(p => this.active(p));
    const d = ring.indexOf(b);
    return Math.max(1, Math.min(d, ring.length - d) - Number(Boolean(this.equipped(a, '进攻马'))) + Number(Boolean(this.equipped(b, '防御马'))));
  }
  inRange(a, b) { return a !== b && this.active(b) && this.distance(a, b) <= (equips.get(this.equipped(a, '武器')?.name)?.[1] ?? 1); }
  count(map, p, name) { return map.get(`${p.id}/${name}`) ?? 0; }
  targetsFor(p, c, selected) {
    const alive = this.order(this.current ?? p).filter(t => this.active(t));
    if (['无中生有', '闪电', '桃', '酒'].includes(c.name) || equips.has(c.name)) return [p];
    if (['桃园结义', '五谷丰登'].includes(c.name)) return alive;
    if (['南蛮入侵', '万箭齐发'].includes(c.name)) return alive.filter(t => t !== p);
    return [...selected];
  }
  canUse(player, card, targets) {
    if (this.current !== player || this.phase !== '出牌' || !this.hand(player).includes(card)) return false;
    if (!targets.every(t => this.active(t)) || new Set(targets).size !== targets.length) return false;
    const [target, victim] = targets;
    switch (card.name) {
      case '杀': return targets.length === 1 && this.inRange(player, target) && (this.count(this.phaseUsage, player, '杀') < 1 || this.equipped(player, '武器')?.name === '诸葛连弩');
      case '桃': return player.hp < player.max;
      case '酒': return this.count(this.usage, player, '酒') < 1;
      case '决斗': return targets.length === 1 && target !== player;
      case '铁索连环': return targets.length >= 1 && targets.length <= 2;
      case '火攻': return targets.length === 1 && this.hand(target).length > 0;
      case '顺手牵羊': return targets.length === 1 && target !== player && this.distance(player, target) === 1 && this.accessible(target).length > 0;
      case '过河拆桥': return targets.length === 1 && target !== player && this.accessible(target).some(c => !c.protected);
      case '借刀杀人': return targets.length === 2 && target !== player && Boolean(this.equipped(target, '武器')) && this.inRange(target, victim);
      case '无中生有': case '桃园结义': case '五谷丰登': case '南蛮入侵': case '万箭齐发': return targets.length > 0;
      default:
        if (equips.has(card.name)) return true;
        return delays.has(card.name) && targets.length === 1 && this.canDelay(target, card) && (
          card.name === '闪电' ? target === player : target !== player && (card.name !== '兵粮寸断' || this.distance(player, target) === 1)
        );
    }
  }
  accessible(player) { return this.owned(player).filter(c => ['手牌', '装备', '判定'].includes(c.zone)); }
  use(player, card, selected = [], { mode = '主动', noCount = false, responseTo = null, materials = [card] } = {}) {
    const active = mode === '主动';
    const targets = active ? this.targetsFor(player, card, selected) : [...selected];
    if (this.result || !this.active(player) || (active && !this.canUse(player, card, targets))) return false;
    const moved = [];
    let used = false;
    const e = this.event('使用牌', { player, source: player, card, targets, responseTo, excluded: new Set(), mode }, e => {
      used = true;
      this.history.push({ kind: '使用', player, card, noCount, turn: this.turn });
      this.log(`${player.id} 使用 ${card.id}${noCount ? '（不计次数）' : ''}`);
      if (!noCount) {
        tally(this.usage, `${player.id}/${card.name}`);
        if (this.phase === '出牌' && this.current === player) tally(this.phaseUsage, `${player.id}/${card.name}`);
      }
      this.emit('使用牌·宣告后', e);
      if (card.name === '借刀杀人') {
        [e.borrower, e.borrowVictim] = e.targets;
        if (this.rulings.borrowVictim !== 'target') e.targets.pop();
      }
      const order = this.order(this.current ?? player);
      e.targets.sort((a, b) => order.indexOf(a) - order.indexOf(b));
      this.emit('使用牌·目标确定后', e);
      if (e.cancelled || this.result) return;
      if (materials.length) {
        moved.push(...this.lose(player, materials, '处理区', '使用'));
        if (moved.length !== materials.length) e.cancelled = true;
      }
      if (e.cancelled || this.result) return;
      if (card.name === '杀') { e.base = 1 + (this.turn?.wine.get(player) ?? 0); this.turn?.wine.delete(player); }
      for (const time of ['指定目标时', '成为目标时', '指定目标后', '成为目标后']) {
        const done = new Map();
        const snapshot = this.rulings.targetGroups === 'snapshot' ? [...e.targets] : null;
        while (!e.cancelled && !this.result) {
          const counts = new Map();
          const available = [...(snapshot ?? e.targets)].sort((a, b) => order.indexOf(a) - order.indexOf(b));
          const target = available.find(t => {
            tally(counts, t);
            return (counts.get(t) > (done.get(t) ?? 0)) && (!snapshot || e.targets.includes(t));
          });
          if (!target) break;
          tally(done, target);
          e.target = target;
          this.emit(`使用牌·${time}`, e);
        }
      }
      delete e.target;
      if (e.cancelled || this.result) return;
      if (card.name === '闪') { e.effect = true; return; }
      if (card.name === '无懈可击') { e.effect = !this.nullify(e); return; }
      if (card.name === '五谷丰登') moved.push(...(e.revealed = this.take(e.targets.length, '处理区')));
      for (const target of e.targets) {
        if (e.cancelled || this.result) break;
        if (!this.active(target) || e.excluded.has(target) || (card.name === '桃园结义' && target.hp >= target.max)) continue;
        this.resolveTarget(e, target);
      }
    }, () => this.cleanup(moved));
    return used && !e.cancelled && (['闪', '无懈可击'].includes(card.name) ? Boolean(e.effect) : true);
  }
  nullify(cause) {
    const target = cause.target ?? cause.responseTo?.target;
    for (const player of this.order(this.current ?? cause.source ?? target)) {
      if (!this.active(player)) continue;
      const choices = this.hand(player).filter(c => c.name === '无懈可击');
      if (!choices.length) continue;
      const c = this.ask('无懈', player, choices, { cause, target });
      if (c) return this.use(player, c, [], { mode: '响应', responseTo: { cause, target } });
    }
    return false;
  }
  resolveTarget(use, target) {
    const { card, player } = use;
    const beforeStart = e => {
      if (this.rulings.nullifyWindow !== 'start') return;
      this.emit('对目标·结算开始', e);
      if (!e.cancelled && !e.finished && this.active(target) && tricks.has(card.name) && this.nullify(e)) {
        e.finished = true;
        e.suppressEnd = true;
      }
    };
    this.event(card.name, { source: player, player: target, target, card, use, beforeStart }, e => {
      if (this.rulings.nullifyWindow !== 'start') this.emit('对目标·结算开始', e);
      if (e.cancelled || e.finished || !this.active(target)) return;
      const armor = card.name === '杀' && this.equipped(player, '武器')?.name === '青釭剑' ? null : this.equipped(target, '防具')?.name;
      if ((armor === '仁王盾' && card.name === '杀' && ['♣', '♠'].includes(card.suit)) || (
        armor === '藤甲' && ((card.name === '杀' && !card.nature) || ['南蛮入侵', '万箭齐发'].includes(card.name))
      )) { e.cancelled = true; return; }
      if (!delays.has(card.name)) this.emit('对目标·生效前', e);
      if (e.cancelled || e.finished || !this.active(target)) return;
      if (tricks.has(card.name) && this.rulings.nullifyWindow !== 'start' && this.nullify(e)) { e.cancelled = true; return; }
      if (this.result || !this.active(target)) return;
      const hit = (n = 1, nature = '') => this.damage(target, player, n, nature, card, false, armor === null);
      switch (card.name) {
        case '杀':
          if (!e.direct && this.respond(target, '闪', e, '使用', armor)) this.emit('杀·被闪避', e);
          else hit(use.base, card.nature === '刺杀' ? '' : card.nature);
          break;
        case '南蛮入侵': case '万箭齐发':
          if (e.direct || !this.respond(target, card.name === '南蛮入侵' ? '杀' : '闪', e, '打出', armor)) hit();
          break;
        case '决斗': {
          let a = target, b = player;
          while (!this.result && this.respond(a, '杀', e, '打出')) [a, b] = [b, a];
          this.damage(a, b, 1, '', card);
          break;
        }
        case '借刀杀人': {
          if (target !== use.borrower) break;
          const victim = use.borrowVictim;
          const c = this.inRange(target, victim) && this.ask('借刀', target, this.hand(target).filter(c => c.name === '杀'), { target: victim });
          if (c) this.use(target, c, [victim], { mode: '要求', noCount: true });
          else if (this.active(player)) this.gain(player, this.in(target, '装备').filter(c => equips.get(c.name)?.[0] === '武器'), '交给');
          break;
        }
        case '桃': case '桃园结义': this.recover(target, 1); break;
        case '酒':
          if (use.mode === '救援') this.recover(target, 1);
          else if (this.turn) tally(this.turn.wine, player);
          break;
        case '铁索连环': target.linked = !target.linked; break;
        case '无中生有': this.draw(target, 2); break;
        case '五谷丰登': {
          const left = use.revealed.filter(c => c.zone === '处理区');
          if (left.length) this.gain(target, [left.length === 1 ? left[0] : this.ask('选谷', target, left) ?? left[0]], '五谷');
          break;
        }
        case '顺手牵羊': case '过河拆桥': {
          if (!this.active(player)) break;
          const pick = this.accessible(target).filter(c => card.name !== '过河拆桥' || !c.protected);
          if (!pick.length) break;
          const c = this.ask('选牌', player, pick, { target }) ?? pick[0];
          if (card.name === '顺手牵羊') this.gain(player, [c], card.name);
          else this.discardCards(target, [c], player);
          break;
        }
        case '火攻': {
          if (!this.hand(target).length || !this.active(player)) break;
          const show = this.ask('展示', target, this.hand(target)) ?? this.hand(target)[0];
          const pay = this.ask('火攻弃牌', player, this.hand(player).filter(c => c.suit === show.suit && !c.protected));
          if (pay && this.discardCards(player, [pay]).includes(pay)) hit(1, '火');
          break;
        }
        default:
          if (delays.has(card.name) && this.canDelay(target, card) && card.zone === '处理区') this.put(card, '判定', target);
          else if (equips.has(card.name) && card.zone === '处理区') this.equip(target, card);
      }
    });
  }
  respond(player, name, cause, mode, armor) {
    if (!this.active(player) || this.result) return false;
    const choices = this.hand(player).filter(c => c.name === name);
    const canJudge = name === '闪' && armor === '八卦阵';
    if (canJudge) choices.push('八卦阵');
    let card = this.ask(`${mode}${name}`, player, choices, { cause });
    if (card === '八卦阵') {
      if (this.judge(player, c => red(c) ? 1 : -1).success) {
        card = { name: '闪', id: '八卦阵视为闪' };
        return mode === '使用' ? this.use(player, card, [], { mode: '响应', materials: [] }) : this.play(player, card, []);
      }
      card = this.ask(`${mode}${name}`, player, choices.filter(c => c !== '八卦阵'), { cause });
    }
    if (!card || this.result) return false;
    return mode === '使用' ? this.use(player, card, [], { mode: '响应' }) : this.play(player, card);
  }
  play(player, card, materials = [card]) {
    const moved = [];
    const e = this.event('打出牌', { player, card }, e => {
      if (materials.length) moved.push(...this.lose(player, materials, '处理区', '打出'));
      this.history.push({ kind: '打出', player, card, turn: this.turn });
      e.played = true;
    }, () => this.cleanup(moved));
    return e.played && !e.cancelled;
  }
  reforge(player, card) {
    if (this.current !== player || this.phase !== '出牌' || card.name !== '铁索连环' || !this.hand(player).includes(card)) return false;
    this.event('重铸', { player, card }, () => {
      if (this.lose(player, [card], '弃牌堆', '重铸').includes(card)) this.draw(player, 1);
    });
    return true;
  }

  judge(player, evaluate, cleanupAt = null) {
    const moved = [];
    let result = {};
    this.event('判定', { player }, e => {
      e.card = this.take(1, '处理区')[0];
      if (!e.card) return;
      moved.push(e.card);
      player.judgements.push(e.card);
      e.replace = card => {
        if (card.owner) this.lose(card.owner, [card], '处理区', '改判');
        else this.put(card, '处理区');
        if (card.zone !== '处理区') return;
        moved.push(card);
        player.judgements[player.judgements.length - 1] = e.card = card;
      };
      try {
        this.emit('判定·改判', e);
        if (e.cancelled || this.result) return;
        const face = { ...e.card, ...e.fixed };
        if (!('color' in face)) face.color = red(face) ? '红' : '黑';
        const value = (e.evaluate ?? evaluate)(face);
        result = { ...face, card: e.card, value, success: value === 0 ? null : value > 0 };
      } finally { player.judgements.pop(); }
      if (e.modify) result.success = e.modify(result.success);
      this.emit('判定·结果确定后', Object.assign(e, { result }));
    }, () => cleanupAt ? cleanupAt.push(...moved) : this.cleanup(moved));
    return result;
  }
  canDelay(p, card) { return this.active(p) && !this.in(p, '判定').some(c => c.name === card.name); }
  passLightning(p, card) {
    const next = this.order(p).slice(1).find(t => this.canDelay(t, card));
    if (next && card.zone === '处理区') this.put(card, '判定', next);
  }
  judgePhase(p, snapshot, cleanup) {
    for (const card of snapshot) {
      if (!this.active(p) || this.result) break;
      if (card.zone !== '判定' || card.owner !== p || card.disabled) continue;
      if (!this.lose(p, [card], '处理区', '延时锦囊判定').includes(card)) continue;
      cleanup.push(card);
      this.event('延时锦囊判定', { player: p, target: p, card }, e => {
        this.emit('判定阶段·延时锦囊', e);
        if (e.cancelled || this.nullify(e)) {
          e.cancelled = true;
          if (card.name === '闪电') this.passLightning(p, card);
          return;
        }
        const { success } = this.judge(p, c => {
          if (card.name === '闪电') return c.suit === '♠' && c.rank >= 2 && c.rank <= 9 ? -1 : 1;
          return c.suit === (card.name === '乐不思蜀' ? '♥' : '♣') ? 1 : -1;
        }, cleanup);
        if (success === undefined || success === null || this.result) return;
        if (card.name === '闪电') {
          if (success) this.passLightning(p, card);
          else this.damage(p, null, 3, '雷', card);
        } else if (!success) this.turn.skip.add(card.name === '乐不思蜀' ? '出牌' : '摸牌');
      });
    }
  }

  recover(target, n) {
    if (!this.active(target)) return;
    this.event('回复体力', { player: target, target, n }, e => {
      const delta = Math.min(e.n, target.max - target.hp);
      if (delta > 0) this.changeHp(target, delta);
    });
  }
  changeHp(target, delta) {
    if (!delta) return;
    target.hp += delta;
    this.history.push({ kind: '体力变化', player: target, delta, turn: this.turn });
    this.emit('体力变化', { player: target, target, delta });
  }
  loseHp(target, n) {
    if (!this.active(target)) return;
    this.event('失去体力', { player: target, target, n }, e => {
      if (e.n <= 0) return;
      this.changeHp(target, -e.n);
      this.rescue(target, null);
    });
  }
  damage(target, source, n, nature = '', card = null, chained = false, ignoreArmor = false) {
    if (!this.active(target) || this.result) return;
    if (source?.dead && this.rulings.deadSource === 'clear') source = null;
    return this.event('伤害', { player: target, target, source, n, nature, card, chained }, e => {
      const armor = ignoreArmor ? null : this.equipped(target, '防具')?.name;
      const stopAtZero = () => {
        if (e.n > 0) return false;
        delete e.stopAdjustment;
        e.finished = true;
        e.suppressEnd = true;
        this.emit('零伤害', e);
        return true;
      };
      if (this.rulings.zeroDamage === 'immediate') e.stopAdjustment = () => {
        if (e.cancelled || e.finished || this.result) return true;
        if (e.source?.dead && this.rulings.deadSource === 'clear') e.source = null;
        return stopAtZero();
      };
      for (const time of ['结算前', '造成方调整①', '造成方调整②', '承受方调整①', '承受方调整②']) {
        if (e.stopAdjustment?.()) return;
        this.emit(`伤害·${time}`, e);
        if (e.cancelled || e.finished || this.result || !this.active(target)) return;
        if (time === '承受方调整①' && armor === '藤甲' && e.nature.split('|').includes('火')) e.n++;
        if (time === '承受方调整②' && armor === '白银狮子') e.n = Math.min(1, e.n);
      }
      delete e.stopAdjustment;
      if (stopAtZero()) return;
      this.history.push({ kind: '伤害', player: target, source: e.source, n: e.n, nature: e.nature, turn: this.turn });
      const absorbed = Math.min(e.n, target.armor);
      target.armor -= absorbed;
      this.changeHp(target, absorbed - e.n);
      const propagates = e.nature.split('|').some(a => attributes.has(a));
      const earlyReset = this.rulings.chainedReset === 'all';
      const chainStarted = earlyReset && propagates && target.linked;
      if (chainStarted) target.linked = false;
      this.emit('伤害·扣体力后', e);
      this.rescue(target, e.source);
      this.emit('伤害·结算后', e);
      if (this.result || chained) return;
      if (!earlyReset) {
        if (!propagates || !target.linked) return;
        target.linked = false;
      } else if (!chainStarted) return;
      const chain = this.order(this.current ?? target).filter(p => p !== target && this.active(p) && p.linked);
      for (const p of chain) if (p.linked) this.damage(p, e.source, e.n, e.nature, e.card, true);
    });
  }
  rescue(target, source) {
    if (this.result || !this.active(target) || target.hp > 0 || this.dying.has(target)) return;
    this.dying.add(target);
    try {
      this.event('濒死', { player: target, target, source }, e => {
        this.emit('进入濒死', e);
        for (const p of this.order(this.current ?? source ?? target)) {
          while (!this.result && !target.dead && target.hp <= 0 && this.active(p)) {
            const options = this.hand(p).filter(c => c.name === '桃' || (p === target && c.name === '酒'));
            const c = this.ask('救援', p, options, { target });
            if (!c) break;
            this.use(p, c, [target], { mode: '救援', noCount: c.name === '酒' });
            if (this.hand(p).includes(c)) break;
          }
        }
        if (!this.result && !target.dead && target.hp <= 0) this.death(target, source);
      });
    } finally { this.dying.delete(target); }
  }
  over(result) { this.result = result; this.log(`游戏结束：${result}`); }
  checkWin() {
    const lord = this.players.find(p => p.role === '主公');
    const alive = this.players.filter(p => !p.dead);
    const n = role => alive.filter(p => p.role === role).length;
    if (!lord || (!lord.dead && (n('反贼') || n('内奸')))) return;
    for (const p of this.players) p.revealed = true;
    let win;
    switch (this.local.role) {
      case '内奸': win = alive.length === 1 && alive[0] === this.local; break;
      case '反贼': win = lord.dead && (n('反贼') || n('忠臣') || n('内奸') > 1); break;
      default: win = !lord.dead;
    }
    this.over(win ? '胜' : '负');
  }
  death(target, source) {
    if (target.dead || this.result) return;
    this.event('死亡', { player: target, target, source }, e => {
      target.revealed = true;
      target.dead = true;
      this.history.push({ kind: '死亡', player: target, source, turn: this.turn });
      this.checkWin();
      if (this.result) return;
      this.emit('死亡时', e);
      if (this.result) return;
      const remaining = this.owned(target);
      this.discardCards(target, remaining, target, this.rulings.deathCleanup === 'forced');
      for (const c of this.owned(target)) this.put(c, '弃牌堆');
      if (this.active(source)) {
        if (target.role === '反贼') this.draw(source, 3);
        if (target.role === '忠臣' && source.role === '主公') this.discardCards(source, this.accessible(source).filter(c => c.zone !== '判定'));
      }
      this.emit('死亡后', e);
    });
  }

  start() {
    const lord = this.players.find(p => p.role === '主公');
    if (this.players.length > 4) { lord.hp++; lord.max++; }
    this.event('游戏开始', { player: lord }, e => this.emit('游戏开始', e));
    for (const p of this.order(lord)) this.take(4, '手牌', p);
    this.log(`发完起始手牌：${this.players.map(p => `${p.id}:${this.hand(p).length}`).join(' ')}`);
  }
  runTurn(player, { extra = false, list = phases } = {}) {
    if (!this.active(player) || this.result) return;
    const old = { turn: this.turn, phase: this.phase, current: this.current, usage: this.usage, phaseUsage: this.phaseUsage };
    const turn = { player, extra, list: [...list], skip: new Set(), wine: new Map() };
    Object.assign(this, { turn, phase: null, usage: new Map(), phaseUsage: new Map() });
    try {
      const wraps = !extra && this.lastNormal && this.players.indexOf(player) < this.players.indexOf(this.lastNormal);
      if (wraps && this.rulings.roundEnd !== 'inside') {
        this.event('轮末', { player }, e => this.emit('轮末', e));
        if (!this.result && this.rulings.roundEnd === 'outside') this.round++;
      }
      const beforeStart = e => {
        if (!extra) {
          if (wraps && this.rulings.roundEnd === 'inside') this.emit('轮末', e);
          if (this.result) return;
          if (!this.round || wraps) {
            if (!(wraps && this.rulings.roundEnd === 'outside')) this.round++;
            if (this.rulings.roundEnd !== 'source') this.emit('轮首', e);
            for (const p of this.players) if (p.away && p.awayRounds > 0 && --p.awayRounds === 0) p.away = false;
            if (this.rulings.roundEnd === 'source') this.emit('轮首', e);
          }
          this.lastNormal = player;
        }
        this.emit('回合·准备①', e);
        this.emit('回合·准备②', e);
        if (e.cancelled || e.finished || this.result || !this.active(player)) return;
        if (player.faceDown) { player.faceDown = false; e.cancelled = true; return; }
        this.current = player;
      };
      this.event('回合', { player, turn, beforeStart }, e => {
        this.emit('回合·正式开始①', e);
        this.emit('回合·正式开始②', e);
        for (let i = 0; i < turn.list.length && !this.result && this.active(player) && !e.cancelled && !e.finished; i++) {
          e.phaseIndex = i;
          this.emit('阶段变更', e);
          if (!e.cancelled && !e.finished) this.runPhase(player, turn.list[i]);
        }
        turn.wine.clear();
      });
    } finally {
      this.turn = old.turn;
      this.phase = old.phase;
      if (old.turn) Object.assign(this, { current: old.current, usage: old.usage, phaseUsage: old.phaseUsage });
    }
  }
  runPhase(p, phase) {
    this.phase = phase;
    const cleanup = [];
    const skipped = this.turn.skip.delete(phase);
    if (!skipped && phase === '出牌') this.phaseUsage = new Map();
    this.event(`${phase}阶段`, { player: p, skipped, n: 2 }, e => {
      switch (phase) {
        case '判定': {
          const snapshot = this.in(p, '判定').sort((a, b) => this.rulings.judgeOrder === 'newest' ? b.placed - a.placed : a.placed - b.placed);
          this.judgePhase(p, snapshot, cleanup);
          break;
        }
        case '摸牌': if (e.n > 0) this.draw(p, e.n); break;
        case '出牌': {
          while (this.active(p) && !this.result && !e.cancelled && !e.finished) {
            const actions = this.choose({ kind: '出牌', player: p, game: this });
            if (!actions) break;
            const { card, targets, reforge, skill } = actions;
            const ok = skill ? this.event('发动技能', { player: p }, () => skill(this, p)) : reforge ? this.reforge(p, card) : this.use(p, card, targets);
            if (!ok) this.log(`拒绝出牌 ${p.id}: ${card?.id}`);
          }
          break;
        }
        case '弃牌': {
          const n = Math.max(0, this.hand(p).filter(c => !c.ignoredForLimit).length - Math.max(0, p.hp));
          const cards = this.hand(p).filter(c => !c.protected && !c.ignoredForLimit);
          for (let i = 0, count = Math.min(cards.length, n); i < count; i++) {
            const c = this.ask('弃手牌', p, cards) ?? cards[0];
            cards.splice(cards.indexOf(c), 1);
            (e.discards ??= []).push(c);
          }
          if (e.discards?.length) this.discardCards(p, e.discards);
          break;
        }
        default: this.emit(`${phase}阶段`, e);
      }
    }, () => this.cleanup(cleanup));
    this.phase = null;
  }
  run(maxSeats) {
    const seats = this.order(this.players.find(p => p.role === '主公'));
    for (let i = 0; i < maxSeats && !this.result; i++) {
      const player = seats[i % seats.length];
      this.runTurn(player);
      this.emit('座位处理后', { player });
    }
  }
}
