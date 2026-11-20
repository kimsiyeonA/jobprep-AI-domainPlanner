<script setup>
// 08 캘린더 + 할 일. 계획 단계 · 마감 · Google 일정을 한 달에 모아 그린다.
import { computed, onMounted, ref, watch } from 'vue'
import { usePlanStore } from '@/store'
import { calendarApi, planApi, settingsApi, todoApi } from '@/services'
import MonthCalendar from '@/components/plan/MonthCalendar.vue'
import TodoList from '@/components/plan/TodoList.vue'
import CalendarSyncCard from '@/components/plan/CalendarSyncCard.vue'
import DdayBadge from '@/components/common/DdayBadge.vue'
import TabNav from '@/components/common/TabNav.vue'
import { addDays, daysLeft, todayYmd } from '@/utils/date'
import { isDone, planColor } from '@/utils/planStatus'

const store = usePlanStore()
const now = new Date()
const year = ref(now.getFullYear())
const month = ref(now.getMonth() + 1)
const todos = ref([])
const gEvents = ref([])
const google = ref(null)
const syncing = ref(false)

onMounted(async () => {
  await store.load()
  todos.value = await todoApi.list(todayYmd())
  gEvents.value = await calendarApi.googleEvents(`${year.value}-${month.value}`)
  google.value = (await settingsApi.get()).google
})

// 단계 기간을 날짜별 이벤트로 펼친다. 계획마다 색을 하나씩 (같은 공고 일정 = 같은 색 · 오른쪽 '내 계획'에 색 안내)
// 상태: 관심 = 점선 · 지원 완료 = ✓ 흐리게 · 결과 = 단계 숨김(마감만)
const focus = ref(null) // 계획 하나만 보기
const shortStep = (n) => (/제출/.test(n) ? '제출' : /초안|작성/.test(n) ? '자소서' : /검토|반영/.test(n) ? '검토' : /확인/.test(n) ? '공고 확인' : n)
const shown = computed(() => store.plans.filter((p) => !focus.value || p.id === focus.value))
const events = computed(() => {
  const out = []
  for (const p of shown.value) {
    const color = planColor(store.plans, p.id)
    const to = { name: 'plan-edit', params: { id: p.id } }
    const style = p.status === '관심' ? 'maybe' : isDone(p) ? 'done' : ''
    const tip = (what) => `${p.org} · ${p.title}\n${what} · 상태 ${p.status}`
    if (p.status !== '결과') {
      for (const s of p.steps) {
        const kind = /제출|반영/.test(s.name) ? 'submit' : 'write'
        const mark = s.state === '완료' ? '✓ ' : ''
        // 11/19 피드백: 칸이 좁아 잘리므로 두 줄 — 1줄 '무슨 날'(자소서·제출·마감), 2줄 기관 (색 띠로도 구분)
        for (let d = s.start; d && d <= s.end; d = addDays(d, 1))
          out.push({ date: d, title: `${mark}${shortStep(s.name)}`, sub: p.org, tip: tip(`${s.name} ${s.start}~${s.end} (${s.state})`), kind, color, style, to })
      }
    }
    out.push({ date: p.deadline, title: '◆ 마감', sub: p.org, tip: tip(`마감 ${p.deadline}`), kind: 'deadline', color, style, to })
  }
  if (google.value?.showGoogleEvents) for (const g of gEvents.value) out.push({ date: g.date, title: `G ${g.title}`, kind: 'google' })
  return out
})
const upcoming = computed(() => [...store.plans].filter((p) => daysLeft(p.deadline) >= 0 && !isDone(p)).sort((a, b) => a.deadline.localeCompare(b.deadline)))

function shift(n) {
  const d = new Date(year.value, month.value - 1 + n, 1)
  year.value = d.getFullYear()
  month.value = d.getMonth() + 1
}
// 달을 넘기면 그 달의 Google 일정을 다시 받는다 (list_schedule)
watch([year, month], async () => {
  if (google.value?.connected && google.value.showGoogleEvents) {
    try { gEvents.value = await calendarApi.googleEvents(`${year.value}-${month.value}`) } catch { gEvents.value = [] }
  }
})
function goToday() { year.value = now.getFullYear(); month.value = now.getMonth() + 1 }

async function toggleTodo(t) { t.done = !t.done; await todoApi.save(t) }
async function removeTodo(t) { t.deleted = true; await todoApi.save(t) }
async function restoreTodo(t) { t.deleted = false; await todoApi.save(t) }
async function purgeTodo(t) {
  if (!confirm(`‘${t.text}’을(를) 완전히 지울까요? 되살릴 수 없어요.`)) return
  await todoApi.remove(t.id)
  todos.value = todos.value.filter((x) => x.id !== t.id)
}
async function addTodo(text) { todos.value.push(await todoApi.save({ date: todayYmd(), text, done: false, tag: '직접' })) }
const syncError = ref('')
async function syncAll() {
  syncing.value = true
  syncError.value = ''
  const res = await Promise.allSettled(store.plans.map((p) => planApi.syncCalendar(p.id)))
  const bad = res.filter((r) => r.status === 'rejected')
  if (bad.length) syncError.value = `${bad.length}개 계획을 보내지 못했어요 — ${bad[0].reason.message}`
  await store.load()
  syncing.value = false
}
const views = [{ label: '월', to: '/calendar', active: true }, { label: '간트', to: '/calendar/gantt' }]
</script>

<template>
  <div class="page row">
    <MonthCalendar class="main-col" :year="year" :month="month" :events="events" @prev="shift(-1)" @next="shift(1)" @today="goToday">
      <template #left><TabNav :tabs="views" label="보기" /></template>
    </MonthCalendar>
    <aside class="side-col">
      <CalendarSyncCard :google="google" compact :syncing="syncing" :error="syncError" @sync="syncAll" />
      <TodoList :todos="todos" title="할 일 · 오늘" @toggle="toggleTodo" @add="addTodo" @remove="removeTodo" @restore="restoreTodo" @purge="purgeTodo" />
      <section class="box">
        <h2>내 계획 <span class="sm mut">· 색 = 공고</span></h2>
        <p class="sm mut">누르면 그 공고 일정만 보여요.</p>
        <button v-for="p in store.plans" :key="p.id" type="button" class="pl" :class="{ on: focus === p.id, dim: focus && focus !== p.id }" @click="focus = focus === p.id ? null : p.id">
          <i class="pl__sw" :style="{ background: planColor(store.plans, p.id) }" />
          <span class="pl__t"><strong>{{ p.org }}</strong><span class="sm mut">{{ p.title }}</span><span v-if="p.createdAt" class="sm mut">만든 날 {{ p.createdAt.slice(0, 10) }}</span></span>
          <span class="pl__st sm" :class="`st--${p.status === '관심' ? 'maybe' : isDone(p) ? 'done' : 'ing'}`">{{ p.status }}</span>
        </button>
        <button v-if="focus" type="button" class="sm pl__all" @click="focus = null">전체 보기</button>
        <p v-if="!store.plans.length" class="sm mut">아직 계획이 없어요. 관심 공고에서 계획을 만들어요.</p>
      </section>
      <section class="box">
        <h2>다가오는 마감</h2>
        <RouterLink v-for="p in upcoming" :key="p.id" :to="{ name: 'plan-edit', params: { id: p.id } }" class="dl"><span>{{ p.org }}</span><DdayBadge :deadline="p.deadline" /></RouterLink>
      </section>
      <p v-for="([a, b], i) in store.conflicts" :key="i" class="warn sm">{{ a.org }} · {{ b.org }} 자소서 기간이 겹쳐요</p>
    </aside>
  </div>
</template>

<style scoped>
.box { background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); padding: 14px; display: flex; flex-direction: column; gap: 6px; }
.box h2 { font-size: 15px; }
.dl { display: flex; justify-content: space-between; color: var(--ink); text-decoration: none; }
.pl { display: flex; align-items: center; gap: 8px; text-align: left; padding: 6px 8px; border: 1px solid transparent; border-radius: var(--rs); background: none; cursor: pointer; color: var(--ink); }
.pl.on { border-color: var(--line); background: var(--sf2); }
.pl.dim { opacity: .5; }
.pl__sw { flex: none; width: 12px; height: 12px; border-radius: 3px; }
.pl__t { display: flex; flex-direction: column; min-width: 0; flex: 1; }
.pl__t .mut { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pl__st { flex: none; padding: 1px 8px; border-radius: 999px; background: var(--nt); }
.st--ing { background: var(--acs); color: var(--aci); }
.st--done { background: var(--oks); color: var(--oki); }
.pl__all { align-self: flex-start; border: 0; background: none; color: var(--aci); cursor: pointer; }
.warn { background: var(--ws); color: var(--wi); padding: 10px 12px; border-radius: var(--rs); }
</style>
