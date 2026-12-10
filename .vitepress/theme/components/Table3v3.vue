<script setup lang="ts">
import { computed } from 'vue'

/**
 * 3V3 模式双方身份牌摆放示意图（对应 p82）。
 * 双方各将三张身份牌（主帅一张、前锋两张）正面朝上竖置于自己面前，围桌子摆成一圈。
 */
const CX = 170
const CY = 178
const R = 104
const RAD = Math.PI / 180

type Seat = { kind: '主帅' | '前锋'; color: string }

const LAYOUT: Seat[] = [
  { kind: '主帅', color: '#b23a3a' },
  { kind: '前锋', color: '#c79a3a' },
  { kind: '前锋', color: '#3f7f4f' },
  { kind: '主帅', color: '#35507f' },
  { kind: '前锋', color: '#3f7f4f' },
  { kind: '前锋', color: '#c79a3a' },
]

const cards = computed(() =>
  LAYOUT.map((s, i) => {
    const a = (-90 + i * 60) * RAD
    return { ...s, x: CX + R * Math.cos(a), y: CY + R * Math.sin(a) }
  }),
)

const legend = [
  { color: '#b23a3a', text: '暖色主帅' },
  { color: '#c79a3a', text: '暖色前锋' },
  { color: '#3f7f4f', text: '冷色前锋' },
  { color: '#35507f', text: '冷色主帅' },
]
</script>

<template>
  <div class="sgs-figure" style="max-width: 430px">
    <svg viewBox="36 30 268 362" role="img" aria-label="3V3 模式身份牌摆放示意图">
      <circle :cx="CX" :cy="CY" r="58" class="table-fill" />
      <text
        :x="CX"
        :y="CY + 7"
        class="table-label"
        font-size="18"
        text-anchor="middle"
      >
        桌子
      </text>

      <g v-for="(c, i) in cards" :key="`c${i}`">
        <rect
          :x="c.x - 22"
          :y="c.y - 31"
          width="44"
          height="62"
          rx="4"
          :fill="c.color"
          stroke="currentColor"
          stroke-opacity="0.35"
          stroke-width="1"
        />
        <rect
          :x="c.x - 17"
          :y="c.y - 26"
          width="34"
          height="52"
          rx="2"
          fill="none"
          stroke="#ffffff"
          stroke-opacity="0.45"
          stroke-width="0.8"
        />
        <text
          :x="c.x"
          :y="c.y + 4"
          font-size="12"
          text-anchor="middle"
          fill="#ffffff"
          font-family="var(--vp-font-family-base)"
        >
          {{ c.kind }}
        </text>
      </g>

      <g>
        <template v-for="(l, i) in legend" :key="`l${i}`">
          <rect
            :x="47 + i * 64"
            y="340"
            width="12"
            height="17"
            rx="2"
            :fill="l.color"
            stroke="currentColor"
            stroke-opacity="0.35"
            stroke-width="1"
          />
          <text
            :x="64 + i * 64"
            y="353"
            class="seat-label"
            font-size="11.5"
          >
            {{ l.text }}
          </text>
        </template>
      </g>
    </svg>
  </div>
</template>
