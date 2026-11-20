<script setup>
// 09 간트 일정
import { onMounted } from 'vue'
import { usePlanStore } from '@/store'
import GanttChart from '@/components/plan/GanttChart.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseChip from '@/components/common/BaseChip.vue'
import TabNav from '@/components/common/TabNav.vue'
import { addDays, todayYmd } from '@/utils/date'

const store = usePlanStore()
onMounted(() => store.load())
const start = addDays(todayYmd(), -2)
const views = [{ label: '월', to: '/calendar' }, { label: '간트', to: '/calendar/gantt', active: true }]
</script>

<template>
  <div class="page">
    <div class="head">
      <TabNav :tabs="views" label="보기" />
      <h1>지원 일정 타임라인</h1>
      <BaseChip tone="acc">자소서</BaseChip><BaseChip>검토</BaseChip><BaseChip tone="ok">제출</BaseChip><BaseChip tone="warn">◆ 마감</BaseChip>
      <BaseButton variant="primary" to="/saved" class="ml">+ 지원 계획</BaseButton>
    </div>
    <GanttChart :plans="store.plans" :start="start" :days="19" />
    <p class="sm mut">막대를 누르면 지원 계획 편집으로 가요. 기간을 바꾸면 Google 캘린더 일정도 함께 바뀌어요.</p>
    <p v-for="([a, b], i) in store.conflicts" :key="i" class="warn sm">{{ a.start }}~{{ a.end }} {{ a.org }} · {{ b.org }} 자소서가 겹쳐요. 마감이 먼저인 쪽부터 두는 걸 제안해요.</p>
  </div>
</template>

<style scoped>
.head { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
.head h1 { font-size: 20px; }
.ml { margin-left: auto; }
.warn { background: var(--ws); color: var(--wi); padding: 10px 12px; border-radius: var(--rs); }
</style>
