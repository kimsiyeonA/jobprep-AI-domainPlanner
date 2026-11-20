<script setup>
// 09 간트: plans 를 행으로, 단계를 막대로. 막대를 누르면 07 계획 편집
import { computed } from 'vue'
import { addDays, toDate, todayYmd, daysLeft } from '@/utils/date'
import { isDone, planColor } from '@/utils/planStatus'
const props = defineProps({ plans: { type: Array, default: () => [] }, start: String, days: { type: Number, default: 19 } })

const dates = computed(() => Array.from({ length: props.days }, (_, i) => addDays(props.start, i)))
const col = (ymd) => daysLeft(ymd, props.start) + 2 // 1열은 이름
const inRange = (ymd) => daysLeft(ymd, props.start) >= 0 && daysLeft(ymd, props.start) < props.days
const kind = (name) => (/제출/.test(name) ? 'submit' : /검토|반영/.test(name) ? 'review' : 'write')
const md = (ymd) => { const d = toDate(ymd); return `${d.getMonth() + 1}/${d.getDate()}` }
const today = todayYmd()
</script>

<template>
  <div class="table-wrap gc">
    <div class="gc__grid" :style="{ gridTemplateColumns: `170px repeat(${days}, minmax(0, 1fr))` }">
      <div />
      <div v-for="d in dates" :key="d" class="sm gc__d" :class="{ today: d === today }">{{ md(d) }}</div>
      <template v-for="(p, r) in plans" :key="p.id">
        <RouterLink :to="{ name: 'plan-edit', params: { id: p.id } }" class="gc__name" :class="{ dim: isDone(p) }" :style="{ gridRow: r + 2, borderLeftColor: planColor(plans, p.id) }" :title="`${p.org} · ${p.title}`">
          {{ p.org }}<span class="gc__st">{{ p.status }}</span>
        </RouterLink>
        <div class="gc__line" :style="{ gridRow: r + 2 }" />
        <RouterLink
          v-for="s in (p.status === '결과' ? [] : p.steps).filter((s) => inRange(s.start) || inRange(s.end))"
          :key="s.id"
          :to="{ name: 'plan-edit', params: { id: p.id } }"
          class="gc__bar"
          :class="[`gc__bar--${kind(s.name)}`, { dim: isDone(p) || s.state === '완료', maybe: p.status === '관심' }]"
          :style="{ gridRow: r + 2, gridColumn: `${Math.max(2, col(s.start))} / ${Math.min(days + 2, col(s.end) + 1)}` }"
          :title="`${p.org} · ${s.name} ${s.start} ~ ${s.end} (${s.state})`"
        >{{ s.state === '완료' ? '✓ ' : '' }}{{ s.name }}</RouterLink>
        <div v-if="inRange(p.deadline)" class="gc__dl" :style="{ gridRow: r + 2, gridColumn: col(p.deadline) }" title="마감" />
      </template>
    </div>
  </div>
</template>

<style scoped>
.gc { background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); padding: 12px; }
.gc__grid { min-width: 1000px; display: grid; }
.gc__d { padding: 6px 0; text-align: center; color: var(--mut); }
.gc__d.today { background: var(--ac); color: var(--onac); border-radius: 3px; font-weight: 700; }
.gc__name { grid-column: 1; padding: 8px 8px 8px 10px; font-weight: 700; border-top: 1px solid var(--line); border-left: 4px solid transparent; color: var(--ink); text-decoration: none; display: flex; flex-direction: column; }
.gc__st { font-size: 11px; font-weight: 400; color: var(--mut); }
.dim { opacity: .55; }
.maybe { outline: 1px dashed currentColor; outline-offset: -1px; }
.gc__line { grid-column: 2 / -1; border-top: 1px solid var(--line); }
.gc__bar { margin: 9px 2px; padding: 4px 8px; border-radius: 3px; font-size: 12px; font-weight: 700; white-space: nowrap; overflow: hidden; text-decoration: none; }
.gc__bar--write { background: var(--acs); color: var(--aci); }
.gc__bar--review { background: var(--nt); color: var(--ink); }
.gc__bar--submit { background: var(--oks); color: var(--oki); }
.gc__dl { margin: auto; width: 14px; height: 14px; transform: rotate(45deg); background: var(--ac); align-self: center; }
</style>
