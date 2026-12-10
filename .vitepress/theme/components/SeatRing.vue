<script setup lang="ts">
import { computed } from 'vue'

/**
 * 牌桌座位示意图。
 * mode="direction"：座位环与逆时针箭头（对应 p23「座次方向示意图」）。
 * mode="distance"：在每对相邻座位之间标注「1」，即一步（对应 p43「角色间距离示意图」）。
 * 箭头方向按正文「从当前回合角色开始按逆时针方向排序」绘制。
 */
const props = withDefaults(defineProps<{ mode?: 'direction' | 'distance' }>(), {
  mode: 'direction',
})

const LETTERS = ['A', 'B', 'C', 'D', 'E', 'F']
const CX = 170
const CY = 195
const R = 120
const RAD = Math.PI / 180

const uid = Math.random().toString(36).slice(2, 8)

const seats = computed(() =>
  LETTERS.map((letter, i) => {
    const a = (-90 + i * 60) * RAD
    return { letter, x: CX + R * Math.cos(a), y: CY + R * Math.sin(a) }
  }),
)

const norm = (dx: number, dy: number) => {
  const len = Math.hypot(dx, dy) || 1
  return { x: dx / len, y: dy / len }
}

// 逆时针：第 i 个座位指向第 i-1 个座位（屏幕上自 A 起向左绕行）
const arrows = computed(() =>
  seats.value.map((p, i) => {
    const q = seats.value[(i + LETTERS.length - 1) % LETTERS.length]
    const u = norm(q.x - p.x, q.y - p.y)
    return {
      start: { x: p.x + u.x * 24, y: p.y + u.y * 24 },
      end: { x: q.x - u.x * 26, y: q.y - u.y * 26 },
    }
  }),
)

const steps = computed(() =>
  seats.value.map((p, i) => {
    const q = seats.value[(i + 1) % LETTERS.length]
    const mid = { x: (p.x + q.x) / 2, y: (p.y + q.y) / 2 }
    const out = norm(mid.x - CX, mid.y - CY)
    return { x: mid.x + out.x * 24, y: mid.y + out.y * 24 }
  }),
)
</script>

<template>
  <div class="sgs-figure">
    <svg viewBox="20 30 300 330" role="img" aria-label="牌桌座位示意图">
      <defs>
        <marker
          :id="`arrowhead-${uid}`"
          viewBox="0 0 10 10"
          refX="8"
          refY="5"
          markerWidth="4.4"
          markerHeight="4.4"
          orient="auto-start-reverse"
        >
          <path class="arrow-head" d="M 0 0 L 10 5 L 0 10 z" />
        </marker>
      </defs>

      <circle :cx="CX" :cy="CY" r="76" class="table-fill" />
      <text
        :x="CX"
        :y="CY + 8"
        class="table-label"
        font-size="19"
        text-anchor="middle"
      >
        桌子
      </text>

      <line
        v-for="(a, i) in arrows"
        :key="`a${i}`"
        :x1="a.start.x"
        :y1="a.start.y"
        :x2="a.end.x"
        :y2="a.end.y"
        class="arrow"
        :marker-end="`url(#arrowhead-${uid})`"
      />

      <g v-for="(s, i) in seats" :key="`s${i}`">
        <circle :cx="s.x" :cy="s.y - 15" r="8.5" class="seat-head" />
        <path
          class="seat-body"
          :d="`M ${s.x - 14} ${s.y + 19} L ${s.x - 14} ${s.y + 3} Q ${s.x - 14} ${s.y - 4} ${s.x - 5.5} ${s.y - 4} L ${s.x + 5.5} ${s.y - 4} Q ${s.x + 14} ${s.y - 4} ${s.x + 14} ${s.y + 3} L ${s.x + 14} ${s.y + 19} Z`"
        />
        <text
          :x="s.x"
          :y="s.y + 14"
          class="seat-letter"
          font-size="12"
          text-anchor="middle"
        >
          {{ s.letter }}
        </text>
      </g>

      <template v-if="props.mode === 'distance'">
        <text
          v-for="(t, i) in steps"
          :key="`t${i}`"
          :x="t.x"
          :y="t.y + 4"
          class="step-label"
          text-anchor="middle"
        >
          1
        </text>
      </template>
    </svg>
  </div>
</template>
