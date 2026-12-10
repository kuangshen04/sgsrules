<script setup lang="ts">
/**
 * 连环传导示意图（对应 p68 原图）。
 *
 * 原图不是一条链：戊被【杀】命中后受到属性伤害，随后由戊向其余四名处于连环状态
 * 的角色各引出一条「连环传导」箭头；四端的 D1—D4 是「传导后受伤结算」的先后，
 * 即乙、丙、丁、己（戊已重置，故跳过）。甲位于下方，是发起【杀】的当前回合角色。
 */
const uid = Math.random().toString(36).slice(2, 8)

type Pt = { x: number; y: number }

const P: Record<string, Pt> = {
  戊: { x: 118, y: 150 },
  丁: { x: 222, y: 56 },
  丙: { x: 328, y: 146 },
  乙: { x: 298, y: 250 },
  己: { x: 128, y: 272 },
  甲: { x: 250, y: 326 },
}

const norm = (dx: number, dy: number) => {
  const len = Math.hypot(dx, dy) || 1
  return { x: dx / len, y: dy / len }
}

const seg = (from: Pt, to: Pt, padA: number, padB: number) => {
  const u = norm(to.x - from.x, to.y - from.y)
  return {
    x1: from.x + u.x * padA,
    y1: from.y + u.y * padA,
    x2: to.x - u.x * padB,
    y2: to.y - u.y * padB,
  }
}

/** A 火杀：甲 → 戊 */
const fire = seg(P.甲, P.戊, 30, 30)

/** C 连环传导：戊 → 其余四名处于连环状态的角色 */
const chains = [
  { key: '丁', labelX: 160, labelY: 92, ...seg(P.戊, P.丁, 32, 30) },
  { key: '丙', labelX: 226, labelY: 132, ...seg(P.戊, P.丙, 32, 30) },
  { key: '乙', labelX: 197, labelY: 190, ...seg(P.戊, P.乙, 32, 30) },
  { key: '己', labelX: 106, labelY: 212, ...seg(P.戊, P.己, 32, 30) },
]

/** D 传导后受伤结算的先后：乙、丙、丁、己 */
const hits = [
  { key: '乙', tag: 'D1', x: 320, y: 226 },
  { key: '丙', tag: 'D2', x: 328, y: 112 },
  { key: '丁', tag: 'D3', x: 222, y: 24 },
  { key: '己', tag: 'D4', x: 96, y: 282 },
]

const seat = (k: string) => P[k]
</script>

<template>
  <div class="sgs-figure" style="max-width: 520px">
    <svg viewBox="12 10 348 394" role="img" aria-label="连环传导示意图">
      <defs>
        <marker
          :id="`chain-head-${uid}`"
          viewBox="0 0 10 10"
          refX="8"
          refY="5"
          markerWidth="4.6"
          markerHeight="4.6"
          orient="auto-start-reverse"
        >
          <path class="chain-head" d="M 0 0 L 10 5 L 0 10 z" />
        </marker>
        <marker
          :id="`fire-head-${uid}`"
          viewBox="0 0 10 10"
          refX="8"
          refY="5"
          markerWidth="4.6"
          markerHeight="4.6"
          orient="auto-start-reverse"
        >
          <path class="fire-head" d="M 0 0 L 10 5 L 0 10 z" />
        </marker>
      </defs>

      <!-- 甲 火杀 戊 -->
      <line
        :x1="fire.x1"
        :y1="fire.y1"
        :x2="fire.x2"
        :y2="fire.y2"
        class="fire-arrow"
        :marker-end="`url(#fire-head-${uid})`"
      />
      <text
        :x="172"
        :y="269"
        class="tag-label"
        font-size="11"
        text-anchor="middle"
      >
        A 火杀
      </text>

      <!-- 戊 向四人连环传导 -->
      <line
        v-for="(c, i) in chains"
        :key="`c${i}`"
        :x1="c.x1"
        :y1="c.y1"
        :x2="c.x2"
        :y2="c.y2"
        class="chain-arrow"
        :marker-end="`url(#chain-head-${uid})`"
      />
      <text
        v-for="(c, i) in chains"
        :key="`cl${i}`"
        :x="c.labelX"
        :y="c.labelY"
        class="tag-label"
        font-size="11"
      >
        C
      </text>

      <!-- 座位 -->
      <g v-for="(k, i) in ['戊', '丁', '丙', '乙', '己', '甲']" :key="`s${i}`">
        <circle
          :cx="seat(k).x"
          :cy="seat(k).y - 14"
          r="8"
          class="seat-head"
        />
        <path
          class="seat-body"
          :d="`M ${seat(k).x - 13} ${seat(k).y + 18} L ${seat(k).x - 13} ${seat(k).y + 3} Q ${seat(k).x - 13} ${seat(k).y - 4} ${seat(k).x - 5} ${seat(k).y - 4} L ${seat(k).x + 5} ${seat(k).y - 4} Q ${seat(k).x + 13} ${seat(k).y - 4} ${seat(k).x + 13} ${seat(k).y + 3} L ${seat(k).x + 13} ${seat(k).y + 18} Z`"
        />
        <text
          :x="seat(k).x"
          :y="seat(k).y + 13"
          class="seat-letter"
          font-size="11"
          text-anchor="middle"
        >
          {{ k }}
        </text>
      </g>
      <text
        :x="250"
        :y="357"
        class="tag-label"
        font-size="9.5"
        text-anchor="middle"
      >
        当前回合角色
      </text>

      <!-- B 受到属性伤害 -->
      <text :x="24" :y="132" class="tag-label" font-size="11">B</text>
      <rect
        x="18"
        y="138"
        width="82"
        height="24"
        rx="4"
        class="tag-box"
      />
      <text x="59" y="154" class="tag-label" font-size="10" text-anchor="middle">
        受到属性伤害
      </text>

      <!-- D 传导后受伤结算的顺序 -->
      <text
        v-for="(h, i) in hits"
        :key="`h${i}`"
        :x="h.x"
        :y="h.y"
        class="tag-label tag-label--hit"
        font-size="11"
      >
        {{ h.tag }}
      </text>

      <!-- 图例 -->
      <text x="18" y="372" class="tag-label" font-size="11">
        步骤：A 火杀　B 受到属性伤害　C 连环传导
      </text>
      <text x="18" y="390" class="tag-label" font-size="11">
        D 传导后受伤结算，顺序为：乙、丙、丁、己
      </text>
    </svg>
  </div>
</template>
