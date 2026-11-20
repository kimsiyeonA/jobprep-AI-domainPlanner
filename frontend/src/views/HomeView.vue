<script setup>
// 01 홈: 케이스 · 가장 잘 맞는 공고 · 마지막 실행 · 오늘 할 일 · 마감 · 자소서
import { computed, onMounted, ref } from 'vue'
import { storeToRefs } from 'pinia'
import { useCaseStore, usePlanStore, useResumeStore, useSearchStore, useSavedStore } from '@/store'
import { logApi, todoApi } from '@/services'
import BaseCard from '@/components/common/BaseCard.vue'
import BaseChip from '@/components/common/BaseChip.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import DdayBadge from '@/components/common/DdayBadge.vue'
import { summarize, caseToConditions } from '@/utils/conditions'
import { todayYmd, mmdd, daysLeft } from '@/utils/date'
import { RESULT_TONE } from '@/utils/verdict'
import { MAX_CASES } from '@/utils/constants'

const caseStore = useCaseStore()
const planStore = usePlanStore()
const resumeStore = useResumeStore()
const search = useSearchStore()
const savedStore = useSavedStore()
const saveBest = () => savedStore.toggle(best.value.id, best.value.saved)
const { cases, currentId } = storeToRefs(caseStore)

const lastRun = ref(null)
const todos = ref([])

onMounted(async () => {
  await Promise.all([caseStore.load(), planStore.load(), resumeStore.loadList()])
  const runs = await logApi.list()
  lastRun.value = runs.find((r) => r.title.includes('찾기')) ?? null
  todos.value = await todoApi.list(todayYmd())
  if (!search.result && caseStore.current) await search.run(caseToConditions(caseStore.current))
})

const best = computed(() => search.postings.find((p) => p.status === 'pass'))
const deadlines = computed(() =>
  [...planStore.plans].filter((p) => daysLeft(p.deadline) >= 0).sort((a, b) => a.deadline.localeCompare(b.deadline)).slice(0, 3),
)
const writing = computed(() => resumeStore.list.find((r) => r.status === 'writing'))
</script>

<template>
  <div class="page row">
    <aside class="cases" aria-label="조건 케이스">
      <div class="cases__head"><h2>조건 케이스</h2><RouterLink to="/cases" class="sm">관리</RouterLink></div>
      <button v-for="c in cases" :key="c.id" type="button" class="case" :class="{ on: c.id === currentId }" @click="caseStore.select(c.id)">
        <strong>{{ c.name }}</strong><span class="sm mut">{{ summarize(c) }}</span>
      </button>
      <BaseButton :to="{ path: '/cases', query: { new: 1 } }" :disabled="cases.length >= MAX_CASES" style="border-style: dashed">+ 케이스 추가</BaseButton>
      <p v-if="cases.length >= MAX_CASES" class="sm mut">케이스는 {{ MAX_CASES }}개까지예요. [관리]에서 지운 뒤 추가할 수 있어요.</p>
    </aside>

    <section class="main-col bento">
      <BaseCard class="bento__wide" pad="20px">
        <div class="between"><span class="sm mut">가장 잘 맞는 공고</span><DdayBadge v-if="best" :deadline="best.deadline" chip /></div>
        <template v-if="best">
          <h2 class="best__title">{{ best.org }} · {{ best.title }}</h2>
          <div class="chips">
            <BaseChip v-for="v in best.verdict ?? []" :key="v.label" :tone="RESULT_TONE[v.result]">{{ v.label }}</BaseChip>
            <BaseChip v-if="!best.verdict" tone="ok">충족 {{ best.score.met }} / {{ best.score.total }}</BaseChip>
          </div>
          <div class="btns">
            <BaseButton variant="primary" :to="{ name: 'posting-detail', params: { id: best.id } }">상세 보기</BaseButton>
            <BaseButton @click="saveBest">{{ best.saved ? '★ 관심 해제' : '☆ 관심 저장' }}</BaseButton>
          </div>
        </template>
        <p v-else class="mut">아직 찾은 공고가 없어요.</p>
      </BaseCard>

      <BaseCard pad="18px">
        <span class="sm mut">Agent 마지막 실행 {{ lastRun ? '· ' + lastRun.at.slice(11) : '' }}</span>
        <div class="serif big">{{ search.result ? `${search.result.total}건 → ${search.result.passed}건` : '—' }}</div>
        <BaseChip v-if="search.result?.replans.length" tone="warn">재계획 {{ search.result.replans.length }}/3 · {{ search.result.replans[0].relaxed }} 완화</BaseChip>
        <div class="btns"><BaseButton variant="primary" to="/search">새로 찾기</BaseButton><BaseButton to="/postings">결과 보기</BaseButton></div>
      </BaseCard>

      <BaseCard pad="18px">
        <div class="between"><span class="sm mut">오늘 할 일</span><RouterLink to="/calendar" class="sm">캘린더</RouterLink></div>
        <ul class="list">
          <li v-for="t in todos.filter((x) => !x.deleted)" :key="t.id"><s v-if="t.done" class="mut">{{ t.text }}</s><span v-else>{{ t.text }}</span></li>
        </ul>
      </BaseCard>

      <BaseCard pad="18px">
        <span class="sm mut">다가오는 마감</span>
        <ul class="list">
          <li v-for="p in deadlines" :key="p.id"><RouterLink :to="{ name: 'plan-edit', params: { id: p.id } }">{{ mmdd(p.deadline) }} {{ p.org }}</RouterLink> <DdayBadge :deadline="p.deadline" /></li>
        </ul>
      </BaseCard>

      <BaseCard pad="18px">
        <span class="sm mut">자소서</span>
        <template v-if="writing">
          <p class="writing">{{ writing.org }} · 문항 {{ writing.items.filter((i) => i.state === 'done').length }} / {{ writing.items.length }}</p>
          <RouterLink :to="{ name: 'resume-write', params: { id: writing.id } }" class="sm">이어서 쓰기</RouterLink>
        </template>
        <RouterLink v-else to="/resumes" class="sm">자소서 시작하기</RouterLink>
      </BaseCard>
    </section>
  </div>
</template>

<style scoped>
.cases { flex: 1 1 220px; max-width: 260px; display: flex; flex-direction: column; gap: 10px; }
.cases__head { display: flex; justify-content: space-between; align-items: baseline; }
.cases__head h2 { font-size: 15px; }
.case { text-align: left; padding: 14px; border: 1px solid var(--line); background: var(--sf); border-radius: var(--r); display: flex; flex-direction: column; gap: 2px; cursor: pointer; }
.case.on { border: 2px solid var(--ac); }
.bento { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 14px; align-content: start; }
.bento > * { display: flex; flex-direction: column; gap: 10px; }
.bento .chip { align-self: flex-start; }
.bento__wide { grid-column: span 2; }
@media (max-width: 640px) { .bento__wide { grid-column: auto; } }
.between { display: flex; justify-content: space-between; align-items: center; }
.best__title { font-size: 21px; }
.chips, .btns { display: flex; flex-wrap: wrap; gap: 6px; }
.big { font-size: 26px; font-weight: 700; }
.list { margin: 0; padding-left: 18px; }
.writing { margin: 4px 0; }
</style>
