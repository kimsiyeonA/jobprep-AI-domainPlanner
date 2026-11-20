<script setup>
// 08 월간 캘린더. events: [{date, title(1줄: 무슨 날), sub(2줄: 기관), tip, kind: write|submit|deadline|google, color(계획 색), style: ''|maybe|done, to}]
import { computed } from 'vue'
import { toYmd, todayYmd } from '@/utils/date'
const props = defineProps({ year: Number, month: Number, events: { type: Array, default: () => [] } }) // month: 1~12
const emit = defineEmits(['prev', 'next', 'today'])

const cells = computed(() => {
  const first = new Date(props.year, props.month - 1, 1)
  const start = new Date(first)
  start.setDate(1 - first.getDay())
  return Array.from({ length: 35 }, (_, i) => {
    const d = new Date(start)
    d.setDate(start.getDate() + i)
    const ymd = toYmd(d)
    return { ymd, day: d.getDate(), inMonth: d.getMonth() === props.month - 1, events: props.events.filter((e) => e.date === ymd) }
  })
})
const today = todayYmd()
</script>

<template>
  <div class="mc">
    <div class="mc__head">
      <slot name="left" />
      <h1>{{ year }}년 {{ month }}월</h1>
      <div class="mc__nav">
        <button type="button" aria-label="이전 달" @click="emit('prev')">‹</button>
        <button type="button" @click="emit('today')">오늘</button>
        <button type="button" aria-label="다음 달" @click="emit('next')">›</button>
      </div>
    </div>
    <div class="table-wrap">
      <div class="mc__grid">
        <div v-for="w in '일월화수목금토'" :key="w" class="sm mut mc__wd">{{ w }}</div>
        <div v-for="c in cells" :key="c.ymd" class="mc__cell" :class="{ out: !c.inMonth }">
          <span :class="{ today: c.ymd === today }">{{ c.day }}</span>
          <component :is="e.to ? 'RouterLink' : 'span'" v-for="(e, i) in c.events" :key="i" :to="e.to" class="ev sm" :class="[`ev--${e.kind}`, e.style && `ev--${e.style}`]" :style="e.color ? { borderLeftColor: e.color } : null" :title="e.tip || e.title"><span class="ev__t">{{ e.title }}</span><span v-if="e.sub" class="ev__s">{{ e.sub }}</span></component>
        </div>
      </div>
    </div>
    <div class="sm mut mc__legend"><span class="ev ev--write">자소서</span><span class="ev ev--submit">반영·제출</span><span class="ev ev--deadline">◆ 마감</span><span class="ev ev--google">G Google 일정</span><span class="ev ev--write ev--maybe">관심(점선)</span><span class="ev ev--write ev--done">✓ 완료·지원 완료</span><span>윗줄 = 무슨 날 · 아랫줄 = 기관 · 왼쪽 색 띠 = 공고 (오른쪽 ‘내 계획’)</span></div>
  </div>
</template>

<style scoped>
.mc { background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); padding: 14px; }
.mc__head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 8px; }
.mc__head h1 { font-size: 20px; }
.mc__nav { display: flex; gap: 6px; }
.mc__nav button { border: 1px solid var(--line); background: var(--sf); border-radius: var(--rs); padding: 8px 12px; cursor: pointer; }
.mc__grid { min-width: 640px; display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); border-right: 1px solid var(--line); border-bottom: 1px solid var(--line); }
.mc__wd { padding: 8px 6px; }
.mc__cell { min-height: 92px; padding: 6px; border-top: 1px solid var(--line); border-left: 1px solid var(--line); min-width: 0; display: flex; flex-direction: column; gap: 3px; }
.mc__cell.out { color: #a79e90; }
.today { background: var(--ac); color: var(--onac); border-radius: 999px; padding: 0 7px; font-weight: 700; align-self: flex-start; }
.ev { display: block; padding: 1px 6px; border-radius: 3px; border-left: 4px solid transparent; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; text-decoration: none; }
.ev--write { background: var(--acs); color: var(--aci); }
.ev--submit { background: var(--oks); color: var(--oki); }
.ev--deadline { background: var(--ws); color: var(--wi); }
.ev--google { background: var(--nt); color: var(--mut); }
.ev__t, .ev__s { display: block; overflow: hidden; text-overflow: ellipsis; }
.ev__t { font-weight: 700; }
.ev__s { font-size: 11px; opacity: .85; }
.ev--maybe { opacity: .75; outline: 1px dashed currentColor; outline-offset: -1px; }
.ev--done { opacity: .55; }
.mc__legend { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 8px; }
</style>
