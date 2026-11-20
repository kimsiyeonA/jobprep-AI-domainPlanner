<script setup>
// 07 지원 계획 편집 — 계획 CRUD (새로 만들기: /plans/new?posting=ID → 마감일에서 거꾸로 계산한 초안)
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { usePlanStore } from '@/store'
import { planApi, settingsApi } from '@/services'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseChip from '@/components/common/BaseChip.vue'
import BaseModal from '@/components/common/BaseModal.vue'
import DdayBadge from '@/components/common/DdayBadge.vue'
import ToggleChips from '@/components/common/ToggleChips.vue'
import LoadingBlock from '@/components/common/LoadingBlock.vue'
import PlanStepTable from '@/components/plan/PlanStepTable.vue'
import CalendarSyncCard from '@/components/plan/CalendarSyncCard.vue'
import ScheduleSuggestion from '@/components/plan/ScheduleSuggestion.vue'
import { useModal } from '@/composables/useModal'
import { addDays } from '@/utils/date'
import { PLAN_STATUSES, STATUS_EFFECT } from '@/utils/planStatus'

const props = defineProps({ id: String })
const route = useRoute()
const router = useRouter()
const store = usePlanStore()
const plan = ref(null)
const google = ref(null)
const saving = ref(false)
const syncing = ref(false)
const { isOpen: confirmOpen, open: askDelete, close: closeDelete } = useModal()

async function load() {
  plan.value = props.id ? await planApi.get(props.id) : await planApi.draft(route.query.posting)
}
onMounted(async () => {
  store.load()
  google.value = (await settingsApi.get()).google
  load()
})
watch(() => [props.id, route.query.posting], load)

const synced = computed(() => plan.value?.steps.filter((s) => s.synced).length ?? 0)
const submitStep = computed(() => plan.value?.steps.find((s) => s.name.includes('제출')))
const lastDayWarn = computed(() => submitStep.value && plan.value && submitStep.value.end >= addDays(plan.value.deadline, -1))

// 상태를 바꾸면 하는 일: 지원 완료 → 단계를 모두 '완료'로 (되돌리면 그대로 둠 — 단계 표에서 직접)
const statusMsg = ref('')
function setStatus(v) {
  const prev = plan.value.status
  plan.value.status = v
  statusMsg.value = ''
  if (v === '지원 완료' && prev !== '지원 완료') {
    const n = plan.value.steps.filter((s) => s.state !== '완료').length
    plan.value.steps.forEach((s) => (s.state = '완료'))
    if (n) statusMsg.value = `단계 ${n}개를 ‘완료’로 바꿨어요. 저장하면 반영돼요.`
  }
}

const syncError = ref('')
const overlaps = ref([])   // F3015: 저장 결과에 온 겹치는 계획 — 저장은 됐고, 알린 뒤 사용자가 넘어간다
async function save() {
  saving.value = true
  overlaps.value = []
  const saved = await store.save(plan.value)
  if (google.value?.connected && google.value.autoSync) {
    try {
      await planApi.syncCalendar(saved.id)
    } catch (e) {
      syncError.value = e.message                  // 저장은 됐고 Google 보내기만 실패 — 화면에 남아 알린다
      plan.value = saved
      saving.value = false
      return
    }
  }
  saving.value = false
  if (saved.overlaps?.length) {
    overlaps.value = saved.overlaps
    plan.value = saved
    if (!props.id) router.replace({ name: 'plan-edit', params: { id: saved.id } })
    return
  }
  router.push('/calendar')
}
// Agent 제안 적용: 단계 표를 바꾸고(저장 전), Google 등록 표시는 다시 해야 하므로 미등록으로
function applySuggestion(steps) {
  plan.value.steps = steps.map((s) => ({ ...s, synced: false }))
}
async function sync() {
  syncing.value = true
  syncError.value = ''
  let newId = null
  try {
    if (!plan.value.id) {                 // 새 계획(저장 전)이면 먼저 저장 — id 가 있어야 보낼 수 있다
      const saved = await store.save(plan.value)
      overlaps.value = saved.overlaps ?? []
      plan.value = saved
      newId = saved.id
    }
    plan.value = await planApi.syncCalendar(plan.value.id)
  } catch (e) {
    syncError.value = e.message
    if (e.code === 'GOOGLE_EXPIRED') google.value = { ...google.value, connected: false }
  } finally {
    syncing.value = false
    if (newId) router.replace({ name: 'plan-edit', params: { id: newId } })   // 보낸 뒤에 주소를 바꾼다 (다시 불러와도 등록 상태 그대로)
  }
}
async function remove() {
  await store.remove(plan.value.id)
  closeDelete()
  router.push('/calendar')
}
</script>

<template>
  <div class="page">
    <div class="topline">
      <nav aria-label="경로" class="sm"><RouterLink to="/calendar">지원 계획</RouterLink> <span class="mut">›</span> {{ plan?.org ?? '새 계획' }}</nav>
      <div class="plans">
        <RouterLink v-for="p in store.plans" :key="p.id" :to="{ name: 'plan-edit', params: { id: p.id } }" class="pill" :class="{ on: String(p.id) === id }">
          {{ p.org }} <DdayBadge :deadline="p.deadline" />
        </RouterLink>
        <BaseButton to="/calendar" pill size="sm">캘린더 보기</BaseButton>
      </div>
    </div>

    <LoadingBlock v-if="!plan" />
    <div v-else class="row">
      <form class="main-col card" @submit.prevent="save">
        <div class="head">
          <div><div class="sm mut">{{ id ? '지원 계획 편집' : '새 지원 계획 · 마감일에서 거꾸로 계산한 초안' }}</div><h1>{{ plan.org }} · {{ plan.title }}</h1>
            <div v-if="plan.id" class="sm mut">만든 날 {{ plan.createdAt ?? '—' }} · 고친 날 {{ plan.updatedAt ?? '—' }}</div></div>
          <BaseChip tone="acc">마감 {{ plan.deadline }} · <DdayBadge :deadline="plan.deadline" /></BaseChip>
        </div>
        <div v-if="overlaps.length" class="ovl" role="status">
          <strong>저장했어요. 같은 날짜에 겹치는 계획이 있어요.</strong>
          <ul>
            <li v-for="(o, i) in overlaps" :key="i">
              {{ o.start === o.end ? o.start : `${o.start} ~ ${o.end}` }} · 이 계획 ‘{{ o.mine }}’ ↔
              <RouterLink :to="{ name: 'plan-edit', params: { id: o.planId } }">{{ o.org }}</RouterLink> ‘{{ o.other }}’
            </li>
          </ul>
          <BaseButton size="sm" to="/calendar">캘린더에서 보기</BaseButton>
        </div>
        <div class="status">
          <div class="line"><strong>상태</strong><ToggleChips :model-value="plan.status" single :options="PLAN_STATUSES" label="계획 상태" @update:model-value="setStatus" /></div>
          <p class="sm mut status__fx">{{ STATUS_EFFECT[plan.status] }}<template v-if="statusMsg"> <strong class="ok">{{ statusMsg }}</strong></template></p>
        </div>
        <PlanStepTable v-model="plan.steps" />
        <label class="f"><strong>메모</strong><textarea v-model="plan.memo" class="input" rows="3" /></label>
        <p v-if="lastDayWarn" class="warn sm">‘서류 제출’이 마감 직전이에요. 마감 당일 제출은 피하세요.</p>
        <div class="line">
          <BaseButton type="submit" variant="primary" :loading="saving">저장하고 캘린더로</BaseButton>
          <BaseButton to="/calendar">취소</BaseButton>
          <BaseButton v-if="plan.id" variant="danger" class="ml" @click="askDelete">계획 삭제</BaseButton>
        </div>
      </form>

      <aside class="side-col">
        <ScheduleSuggestion :posting-id="plan.postingId" :plan-id="plan.id" :deadline="plan.deadline" @apply="applySuggestion" />
        <CalendarSyncCard :google="google" :synced="synced" :unsynced="plan.steps.length - synced" :syncing="syncing" :ics-url="plan.id ? planApi.icsUrl(plan.id) : ''" :error="syncError" :synced-at="plan.syncedAt" :new-plan="!plan.id" @sync="sync" />
        <section class="card side">
          <h2>다음 할 일</h2>
          <p class="sm mut">계획을 저장했다면 자소서를 시작해 보세요.</p>
          <BaseButton to="/resumes">자소서 쓰러 가기 →</BaseButton>
        </section>
      </aside>
    </div>

    <BaseModal v-model="confirmOpen" title="이 계획을 삭제할까요?" width="440px">
      <p class="sm mut">단계 {{ plan?.steps.length }}개와 메모가 지워지고, Google 캘린더의 일정 {{ synced }}개도 함께 지워져요. 관심 공고는 남아요.</p>
      <template #footer>
        <BaseButton class="ml" @click="closeDelete">취소</BaseButton>
        <BaseButton variant="danger" @click="remove">삭제</BaseButton>
      </template>
    </BaseModal>
  </div>
</template>

<style scoped>
.topline { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.plans { margin-left: auto; display: flex; flex-wrap: wrap; gap: 6px; }
.pill { display: inline-flex; gap: 6px; align-items: center; padding: 6px 12px; border-radius: 999px; border: 1px solid var(--line); background: var(--sf); color: var(--ink); text-decoration: none; }
.pill.on { background: var(--acs); border-color: var(--ac); }
.card { background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); padding: 24px; display: flex; flex-direction: column; gap: 16px; }
.side { padding: 16px; gap: 8px; }
.side h2 { font-size: 15px; }
.head { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px; }
.head h1 { font-size: 21px; }
.line { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.f { display: flex; flex-direction: column; gap: 6px; }
.warn { background: var(--ws); color: var(--wi); padding: 10px 12px; border-radius: var(--rs); }
.ml { margin-left: auto; }
.status { display: flex; flex-direction: column; gap: 6px; }
.status__fx { margin: 0; padding-left: 2px; }
.ok { color: var(--oki); font-weight: 700; }
.ovl { margin: 0 0 14px; padding: 10px 14px; border-radius: var(--rs); background: var(--ws); color: var(--wi); font-size: 13px; }
.ovl ul { margin: 6px 0 8px; padding-left: 18px; }
</style>
