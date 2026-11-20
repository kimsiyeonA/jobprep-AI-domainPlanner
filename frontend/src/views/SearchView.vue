<script setup>
// 03 공고 찾기: 선택형 조건 + (선택) 문장 입력 → Agent 실행 → 04-1
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { storeToRefs } from 'pinia'
import { useCaseStore, useSearchStore } from '@/store'
import { agentApi } from '@/services'
import BaseButton from '@/components/common/BaseButton.vue'
import TagInput from '@/components/common/TagInput.vue'
import ManualPostingModal from '@/components/posting/ManualPostingModal.vue'
import { useModal } from '@/composables/useModal'
import { CAREER_OPTIONS, DEADLINE_OPTIONS, HIRE_TYPE_OPTIONS, NCS_OPTIONS, REGION_OPTIONS } from '@/utils/constants'
import { caseToConditions } from '@/utils/conditions'
import { errorInfo } from '@/utils/errorMessages'

const router = useRouter()
const caseStore = useCaseStore()
const search = useSearchStore()
const { cases, currentId } = storeToRefs(caseStore)

// 채용 구분은 하나씩 따로 고른다 (11/19 피드백: 신입 · 신입+경력 · 경력 · 상관없음 — 선택 상자)
// 케이스에 여러 개가 저장돼 있으면 그 묶음도 선택지로 보여 준다 (예: 신입 · 신입+경력)
const form = ref({ ncs: 'R600020', career: 'R2010', region: '서울·경기', hireType: '', minDays: 7, keywords: [] })
const careerChoices = computed(() => {
  const base = [{ value: '', label: '상관없음' }, ...CAREER_OPTIONS]
  const v = form.value.career
  if (v.includes(',')) base.push({ value: v, label: v.split(',').map((c) => CAREER_OPTIONS.find((o) => o.value === c)?.label ?? c).join(' · ') })
  return base
})
const text = ref('')
const parsing = ref(false)
const parseMsg = ref('')

function fromCase(c) {
  if (!c) return
  form.value = {
    ncs: c.ncs, career: (c.careers ?? []).join(','),
    region: c.regions.join('·') || '전국', hireType: c.hireTypes[0] ?? '', minDays: c.minDays, keywords: [...c.keywords],
  }
}
onMounted(async () => { await caseStore.load(); fromCase(caseStore.current) })
watch(currentId, () => fromCase(caseStore.current))

function toConditions() {
  const f = form.value
  return {
    ncs: f.ncs,
    careers: f.career ? f.career.split(',') : [],
    regions: f.region === '전국' ? [] : f.region.split('·'),
    hireTypes: f.hireType ? [f.hireType] : [],
    minDays: f.minDays,
    keywords: f.keywords,
  }
}

async function submit() {
  search.run(toConditions()) // 기다리지 않고 04-1 로 이동해서 진행 단계를 보여 준다
  router.push('/postings')
}

async function parse() {
  parsing.value = true
  parseMsg.value = ''
  try {
    const c = await agentApi.parseConditions(text.value)
    fromCase({ ...c, careers: c.careers, regions: c.regions, hireTypes: c.hireTypes })
    parseMsg.value = '문장을 조건으로 바꿨어요. 확인 후 [찾기]를 누르세요.'
  } catch (e) {
    parseMsg.value = errorInfo(e.code).title
  } finally {
    parsing.value = false
  }
}

async function saveAsCase() {
  const c = { ...toConditions(), name: `케이스 ${cases.value.length + 1}`, skills: [], education: '전문학사' }
  const saved = await caseStore.save(c)
  caseStore.select(saved.id)
  router.push('/cases')
}

const regionChoices = ['서울·경기', ...REGION_OPTIONS]

// 공고 직접 추가 (잡코리아 · 사람인 등 API 에 없는 공고 — 직접 쓰기 · 링크 · PDF) — 11/19 피드백: 공고 홈에도
const { isOpen: manualOpen, open: openManual } = useModal()
const onManualSaved = (p) => router.push({ name: 'posting-detail', params: { id: p.id }, query: { from: 'saved' } })
</script>

<template>
  <div class="page search">
    <h1 class="search__title">어떤 공고를 찾아볼까요?</h1>
    <p class="mut center">조건을 고르면 공공기관 공고를 찾고, 맞는지 판정해 드려요.</p>

    <div class="wrap chips-row">
      <span class="sm mut">케이스 불러오기</span>
      <button v-for="c in cases" :key="c.id" type="button" class="pill" :class="{ on: c.id === currentId }" @click="caseStore.select(c.id)">{{ c.name }}</button>
    </div>

    <form class="wrap form" @submit.prevent="submit">
      <div class="grid5">
        <label class="f"><span>직무</span><select v-model="form.ncs" class="input"><option value="">전체</option><option v-for="o in NCS_OPTIONS" :key="o.value" :value="o.value">{{ o.label }}</option></select></label>
        <label class="f"><span>채용 구분</span><select v-model="form.career" class="input"><option v-for="o in careerChoices" :key="o.value" :value="o.value">{{ o.label }}</option></select></label>
        <label class="f"><span>지역</span><select v-model="form.region" class="input"><option v-for="r in regionChoices" :key="r">{{ r }}</option></select></label>
        <label class="f"><span>고용 형태</span><select v-model="form.hireType" class="input"><option value="">상관없음</option><option v-for="o in HIRE_TYPE_OPTIONS" :key="o.value" :value="o.value">{{ o.label }}</option></select></label>
        <label class="f"><span>마감 여유</span><select v-model.number="form.minDays" class="input"><option v-for="d in DEADLINE_OPTIONS" :key="d" :value="d">{{ d }}일 이상</option></select></label>
      </div>
      <div class="f"><span>키워드</span><TagInput v-model="form.keywords" label="키워드" /></div>
      <div class="foot">
        <span class="sm mut">키워드는 부분일치로 걸러요. 0건이면 어떤 조건을 넓힐지 물어봐요.</span>
        <BaseButton class="ml" @click="saveAsCase">케이스로 저장</BaseButton>
        <BaseButton type="submit" variant="primary">찾기</BaseButton>
      </div>
    </form>

    <div class="wrap manual">
      <span class="sm"><strong>검색에 없는 공고</strong> <span class="mut">(잡코리아 · 사람인 · 기관 홈페이지 등)는 직접 쓰거나, 링크 · PDF를 읽어 채울 수 있어요.</span></span>
      <BaseButton @click="openManual">+ 공고 직접 추가</BaseButton>
    </div>
    <ManualPostingModal v-model="manualOpen" @saved="onManualSaved" />

    <details class="wrap">
      <summary class="sm summary">문장으로 입력하기 (선택)</summary>
      <div class="nl">
        <label for="nl-text" class="sr-only">조건 문장</label>
        <input id="nl-text" v-model="text" class="input" placeholder="예: 정보통신 신입, 서울·경기, 마감 일주일 이상" />
        <BaseButton :loading="parsing" @click="parse">조건으로 바꾸기</BaseButton>
      </div>
      <p class="sm mut" role="status">{{ parseMsg || 'Agent가 문장을 위 선택 항목으로 바꿔 채워 줘요.' }}</p>
    </details>
  </div>
</template>

<style scoped>
.search { align-items: center; padding-top: 40px; }
.search__title { font-size: 30px; text-align: center; }
.center { text-align: center; }
.wrap { width: 100%; max-width: 880px; }
.chips-row { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.pill { padding: 7px 12px; border-radius: 999px; border: 1px solid var(--line); background: var(--sf); cursor: pointer; }
.pill.on { background: var(--acs); border-color: var(--ac); color: var(--aci); font-weight: 700; }
.form { background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); padding: 20px; display: flex; flex-direction: column; gap: 16px; box-shadow: 0 6px 24px rgba(42, 38, 32, .07); }
.grid5 { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; }
.f { display: flex; flex-direction: column; gap: 6px; min-width: 0; }
.f > span { font-size: 12px; font-weight: 700; }
.foot { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; border-top: 1px solid var(--line); padding-top: 14px; }
.ml { margin-left: auto; }
.summary { cursor: pointer; color: var(--aci); }
.nl { display: flex; gap: 8px; margin: 8px 0 4px; }
.manual { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; justify-content: space-between; padding: 12px 16px; border: 1px dashed var(--line); border-radius: var(--r); background: var(--sf); }
</style>
