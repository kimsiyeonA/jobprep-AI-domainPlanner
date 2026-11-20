<script setup>
import { deepClone } from '@/utils/clone'
// 04-1 검색 결과: 필터 클릭 → 다시 찾기 (마지막 조건 기억), 카드 그리드
import { computed, onMounted, ref, toRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useCaseStore, useSearchStore, useSavedStore, emptyConditions } from '@/store'
import FilterBar from '@/components/posting/FilterBar.vue'
import ReplanNotice from '@/components/posting/ReplanNotice.vue'
import AgentSteps from '@/components/posting/AgentSteps.vue'
import PostingCard from '@/components/posting/PostingCard.vue'
import StatusBlock from '@/components/common/StatusBlock.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import ManualPostingModal from '@/components/posting/ManualPostingModal.vue'
import RelaxConfirmModal from '@/components/posting/RelaxConfirmModal.vue'
import { useModal } from '@/composables/useModal'
import { useAgentSteps } from '@/composables/useAgentSteps'
import { caseToConditions } from '@/utils/conditions'

const router = useRouter()
const route = useRoute()
const search = useSearchStore()
const saved = useSavedStore()
const caseStore = useCaseStore()
const { steps } = useAgentSteps(toRef(search, 'running'))

const draft = ref(deepClone(search.conditions))
const sort = ref('deadline')
const { isOpen: manualOpen, open: openManual } = useModal()
const onManualSaved = (p) => router.push({ name: 'posting-detail', params: { id: p.id }, query: { from: 'saved' } })

// 주소로 조건 넘기기: /postings?q={"ncs":"R600020","regions":["제주"],…} — 조건 공유 · 검증 캡처 스크립트용
function fromQuery() {
  try {
    return route.query.q ? { ...emptyConditions(), ...JSON.parse(String(route.query.q)) } : null
  } catch {
    return null
  }
}
onMounted(async () => {
  const q = fromQuery()
  if (q) {
    draft.value = deepClone(q)
    await search.run(q)
  } else if (!search.result && !search.running) {
    await caseStore.load()
    const c = caseStore.current ? caseToConditions(caseStore.current) : emptyConditions()
    draft.value = deepClone(c)
    await search.run(c)
  }
  draft.value = deepClone(search.conditions)
})

const list = computed(() => {
  const arr = [...search.postings]
  if (sort.value === 'deadline') arr.sort((a, b) => a.deadline.localeCompare(b.deadline))
  else arr.sort((a, b) => (b.score?.met ?? 0) - (a.score?.met ?? 0))
  return arr
})
// 보강 단계 Tool 실패 (F3019 · NF3003) — 결과는 그대로 보이고, 어떤 근거를 못 불러왔는지 알린다
const TOOL_NAME = { institution: '기관 사업', competencies: '직무 역량' }
const enrichFails = computed(() => {
  const errs = search.result?.errors ?? []
  if (!errs.length) return null
  const org = (id) => search.postings.find((p) => p.id === id)?.org ?? id
  const what = [...new Set(errs.map((e) => TOOL_NAME[e.tool] ?? e.tool))].join(' · ')
  const orgs = [...new Set(errs.map((e) => org(e.posting_id)))]
  return { what, orgs, message: errs[0].message }
})
const regionRelaxed = computed(() => search.result?.replans.some((r) => r.relaxed === '지역'))

const changes = ref([]) // 0건 팝업에서 바꾼 조건 (안내용)
const rerun = () => { changes.value = []; kept.value = []; return search.run(draft.value) }

// 0건이면 묻는다: 넓힐 조건을 고르면 그 조건만 넓혀 다시 찾는다
// 찾는 중에는 이전 결과의 '없어요'를 보이지 않는다 (11/19 피드백: 스피너 → 끝나고 0건이면 팝업 → 닫으면 빈 화면 안내)
// Tool 실패로 멈춘 실행 (키 누락 · 키 오류 · 한도 · 외부 오류) — 0건 안내 대신 원인 안내 (F3019)
const stopErr = computed(() => {
  const c = !search.running && search.result?.stop?.code
  return c && !['NEED_CONFIRM', 'NO_RESULT_REPLAN_DONE'].includes(c) ? c : null
})
const askStop = computed(() => (!search.running && search.result?.stop?.code === 'NEED_CONFIRM' ? search.result.stop : null))
const askOpen = ref(false)
watch(askStop, (s) => (askOpen.value = !!s), { immediate: true })
// 넓히기만 한 경우(지역 더하기 · 고용형태/키워드 빼기 · 마감 여유 줄이기)는 원래 조건 그대로 Agent 재계획으로 보낸다
//   → Agent 가 받은 결과를 재사용하고, 재계획 지점이 실행 로그 · 안내에 남는다 (F3009 · F3019)
// 직무 · 채용 구분을 바꾸는 등 넓히기가 아닌 변경이 섞이면 새 조건으로 다시 찾는다
const RELAX_NAME = { region: '지역', hire_type: '고용 형태', deadline: '마감 여유', keyword: '키워드' }
const kept = ref([])   // 고른 조건 중 넓히기 전에 결과가 나와 그대로 둔 것 (Agent 는 하나씩 넓히고 결과가 나오면 멈춘다)
function asRelax(from, to) {
  const relax = []
  let relaxRegions = []
  let relaxMinDays = null
  const same = (a = [], b = []) => a.join() === b.join()
  if (from.ncs !== to.ncs || !same(from.careers, to.careers)) return null
  if (!same(from.regions, to.regions)) {
    const old = from.regions ?? []
    const now = to.regions ?? []
    if (!old.length || (now.length && !old.every((r) => now.includes(r)))) return null   // 좁히거나 바꿈
    relax.push('region')
    relaxRegions = now.filter((r) => !old.includes(r))                                    // 비면 전국
  }
  if (!same(from.hireTypes, to.hireTypes)) {
    if (to.hireTypes?.length) return null
    relax.push('hire_type')
  }
  if ((to.minDays ?? 0) !== (from.minDays ?? 0)) {
    if ((to.minDays ?? 0) > (from.minDays ?? 0)) return null
    relax.push('deadline')
    relaxMinDays = to.minDays ?? 0
  }
  if (!same(from.keywords, to.keywords)) {
    if (to.keywords?.length) return null
    relax.push('keyword')
  }
  return relax.length ? { relax, relaxRegions, relaxMinDays } : null
}
async function relaxRun({ conditions, changes: ch }) {
  const r = asRelax(search.conditions, conditions)
  if (r) {
    changes.value = []                                  // 안내는 ReplanNotice(Agent 가 실제로 넓힌 것)로
    await search.run(search.conditions, r.relax, r.relaxRegions, r.relaxMinDays)
    const done = new Set(search.result?.replans.map((x) => x.kind) ?? [])
    kept.value = search.result?.passed ? r.relax.filter((k) => !done.has(k)).map((k) => RELAX_NAME[k]) : []
    return
  }
  changes.value = ch
  draft.value = deepClone(conditions)
  await search.run(conditions)
}
const reset = () => (draft.value = emptyConditions())

const toggleSave = (p) => saved.toggle(p.id, p.saved)
</script>

<template>
  <div class="bar">
    <div class="bar__row">
      <h1>검색 결과 <span v-if="search.result" class="mut sub">{{ search.result.total }}건 · 조건 통과 {{ search.result.passed }}</span></h1>
      <div class="bar__right">
        <label for="sort" class="sr-only">정렬</label>
        <select id="sort" v-model="sort" class="input sort"><option value="deadline">마감 임박순</option><option value="score">판정순</option></select>
        <BaseButton @click="openManual">+ 공고 직접 추가</BaseButton>
        <BaseButton to="/saved">관심 공고에서 비교하기</BaseButton>
      </div>
    </div>
    <FilterBar v-model="draft" :relaxed-region="regionRelaxed" :running="search.running" @rerun="rerun" @reset="reset" />
    <!-- 진행 단계는 끝난 뒤에도 남긴다 (모두 ✓ 초록) — 11/19 피드백 -->
    <AgentSteps v-if="search.running || search.result" :steps="steps" />
    <template v-if="search.running" />
    <p v-else-if="changes.length && search.result" class="chg sm" role="status">
      <strong>조건 바꿈</strong>
      <span v-for="x in changes" :key="x.label">{{ x.label }}: {{ x.from }} → {{ x.to }}</span>
    </p>
    <ReplanNotice v-else-if="search.result" :replans="search.result.replans" :run-id="search.result.runId" />
    <p v-if="!search.running && kept.length" class="sm mut">조건을 하나씩 넓히다 결과가 나와서 {{ kept.join(' · ') }}은(는) 그대로 뒀어요. 더 넓히려면 위 조건에서 바꿔 다시 찾으세요.</p>
    <p v-if="!search.running && enrichFails" class="efail sm" role="status">
      <strong>근거 일부를 불러오지 못했어요</strong>
      {{ enrichFails.orgs.join(', ') }} 공고의 {{ enrichFails.what }} 정보 ({{ enrichFails.message.replace(/\.$/, '') }}). 판정은 공고 내용으로 했고, 상세를 열면 한 번 더 찾아봐요.
      <RouterLink :to="{ name: 'logs', params: { runId: search.result.runId } }">실행 로그</RouterLink>
    </p>
    <p v-if="!search.running && search.result?.keywordFiltered" class="sm mut">키워드({{ search.conditions.keywords.join('·') }}) 부분일치로 {{ search.result.keywordFiltered }}건을 걸렀어요.</p>
  </div>

  <div class="page">
    <div v-if="search.running" class="seek" role="status" aria-live="polite">
      <span class="seek__spin" aria-hidden="true" />
      <strong>공고를 찾는 중이에요</strong>
      <span class="sm mut">조건에 맞는 공고를 조회하고 판정하고 있어요. 잠시만 기다려 주세요.</span>
    </div>
    <StatusBlock v-else-if="search.error" :code="search.error.code">
      <BaseButton variant="primary" @click="rerun">다시 시도</BaseButton>
      <BaseButton to="/saved">관심 공고 보기</BaseButton>
    </StatusBlock>
    <StatusBlock v-else-if="stopErr" :code="stopErr">
      <BaseButton variant="primary" @click="rerun">다시 시도</BaseButton>
      <BaseButton to="/status">서비스 상태 보기</BaseButton>
      <BaseButton v-if="search.result.runId" :to="{ name: 'logs', params: { runId: search.result.runId } }">실행 로그</BaseButton>
    </StatusBlock>
    <EmptyState v-else-if="search.result && !list.length && askStop" title="찾는 공고가 없어요" desc="조건을 바꿔서 다시 찾아볼 수 있어요. 바꿀 조건을 직접 골라요.">
      <BaseButton variant="primary" @click="askOpen = true">조건 바꿔 다시 찾기</BaseButton>
      <BaseButton @click="openManual">+ 공고 직접 추가</BaseButton>
    </EmptyState>
    <EmptyState v-else-if="search.result && !list.length" :title="search.result.replans.length ? '조건을 넓혀도 0건이에요' : '조건에 맞는 공고가 없어요'" desc="직무를 넓히거나, 알고 있는 공고가 있으면 직접 추가하세요."><BaseButton @click="openManual">+ 공고 직접 추가</BaseButton></EmptyState>
    <div v-else class="grid-cards">
      <PostingCard v-for="p in list" :key="p.id" :posting="p" from="search" @toggle-save="toggleSave" />
    </div>
    <ManualPostingModal v-model="manualOpen" @saved="onManualSaved" />
    <RelaxConfirmModal v-model="askOpen" :options="askStop?.options ?? []" :conditions="search.conditions" @confirm="relaxRun" />
  </div>
</template>

<style scoped>
.bar { padding: 16px 24px 12px; background: var(--sf); border-bottom: 1px solid var(--line); display: flex; flex-direction: column; gap: 10px; }
.bar__row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.bar__row h1 { font-size: 20px; }
.sub { font-size: 14px; font-weight: 400; font-family: var(--font-body); }
.bar__right { margin-left: auto; display: flex; gap: 8px; align-items: center; }
.sort { width: 140px; }
.seek { display: flex; flex-direction: column; align-items: center; gap: 10px; padding: 56px 16px; text-align: center; }
.seek__spin { width: 44px; height: 44px; border-radius: 50%; border: 4px solid var(--acs); border-top-color: var(--ac); animation: seek 0.9s linear infinite; }
@keyframes seek { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) { .seek__spin { animation-duration: 2.4s; } }
.chg { display: flex; flex-wrap: wrap; gap: 4px 12px; align-items: center; margin: 0; padding: 8px 10px; border-radius: var(--rs); background: var(--ws); color: var(--wi); }
.efail { margin: 8px 0 0; padding: 8px 12px; border-radius: var(--rs); background: var(--ws); color: var(--wi); display: flex; gap: 8px; flex-wrap: wrap; align-items: baseline; }
.efail a { margin-left: auto; color: inherit; }
</style>