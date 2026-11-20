<script setup>
// 0건일 때 묻는 팝업 (11/19 피드백: 알림 없이 자동으로 다시 찾지 않는다)
// 모든 조건(직무 · 채용 구분 · 지역 · 고용 형태 · 마감 여유 · 키워드)을 선택 상자로 바꿔 다시 찾는다.
// Agent 가 넓혀 볼 만하다고 본 조건(options)에는 '추천' 표시.
import { computed, ref, watch } from 'vue'
import BaseModal from '@/components/common/BaseModal.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import { CAREER_OPTIONS, DEADLINE_OPTIONS, HIRE_TYPE_OPTIONS, NCS_OPTIONS, REGION_OPTIONS } from '@/utils/constants'
import { labelOf } from '@/utils/conditions'

const open = defineModel({ type: Boolean })
const props = defineProps({ options: { type: Array, default: () => [] }, conditions: { type: Object, required: true } })
const emit = defineEmits(['confirm'])

const KEEP = '__keep__'
const f = ref({})
const regionsPick = ref([]) // 지역은 체크 목록 (11/19 피드백: 여러 지역 · 전국)
const reset = () => {
  f.value = { ncs: KEEP, career: KEEP, region: KEEP, hire: KEEP, minDays: KEEP, keywords: KEEP }
  regionsPick.value = props.conditions.regions?.length ? [...props.conditions.regions] : ['전국']
}
watch(() => [props.options, open.value], reset, { immediate: true })

const c = computed(() => props.conditions)
const rec = computed(() => new Set(props.options.map((o) => o.kind)))
const curRegions = computed(() => c.value.regions?.join('·') || '전국')
const careerText = computed(() => c.value.careers?.map((v) => labelOf(CAREER_OPTIONS, v)).join(' · ') || '상관없음')
const hireText = computed(() => c.value.hireTypes?.map((v) => labelOf(HIRE_TYPE_OPTIONS, v)).join(' · ') || '상관없음')

const rows = computed(() => [
  { key: 'ncs', label: '직무', now: labelOf(NCS_OPTIONS, c.value.ncs) || '전체',
    opts: [{ value: '', label: '전체' }, ...NCS_OPTIONS].filter((o) => o.value !== c.value.ncs) },
  { key: 'career', label: '채용 구분', now: careerText.value,
    opts: [{ value: '', label: '상관없음' }, ...CAREER_OPTIONS].filter((o) => (o.value ? [o.value] : []).join() !== (c.value.careers ?? []).join()) },
  { key: 'region', label: '지역', now: curRegions.value, kind: 'region', check: true },
  { key: 'hire', label: '고용 형태', now: hireText.value, kind: 'hire_type',
    opts: [{ value: '', label: '상관없음' }, ...HIRE_TYPE_OPTIONS].filter((o) => (o.value ? [o.value] : []).join() !== (c.value.hireTypes ?? []).join()) },
  { key: 'minDays', label: '마감 여유', now: `${c.value.minDays ?? 0}일 이상`, kind: 'deadline',
    opts: [0, ...DEADLINE_OPTIONS].filter((d) => d !== c.value.minDays).map((d) => ({ value: d, label: d ? `${d}일 이상` : '상관없음' })) },
  ...(c.value.keywords?.length
    ? [{ key: 'keywords', label: '키워드', now: c.value.keywords.join(' · '), kind: 'keyword', opts: [{ value: '', label: '빼기' }] }]
    : []),
])

const regionList = REGION_OPTIONS.filter((r) => r !== '해외')
const regionTo = computed(() => regionsPick.value.join('·') || '전국')
const regionChanged = computed(() => regionTo.value !== curRegions.value)
function toggleRegion(r) {
  const on = regionsPick.value.includes(r)
  if (r === '전국') return (regionsPick.value = ['전국'])                          // 전국 = 다른 지역 해제
  const next = on ? regionsPick.value.filter((x) => x !== r) : [...regionsPick.value.filter((x) => x !== '전국'), r]
  regionsPick.value = next.length ? next : ['전국']
}
const isChanged = (r) => (r.check ? regionChanged.value : f.value[r.key] !== KEEP)
const changed = computed(() => rows.value.filter(isChanged))

function go() {
  const next = { ...c.value }
  const v = f.value
  const out = []
  for (const r of changed.value) out.push({ label: r.label, from: r.now, to: r.check ? regionTo.value : r.opts.find((o) => o.value === v[r.key])?.label })
  if (v.ncs !== KEEP) next.ncs = v.ncs
  if (v.career !== KEEP) next.careers = v.career ? [v.career] : []
  if (regionChanged.value) next.regions = regionsPick.value.filter((r) => r !== '전국')
  if (v.hire !== KEEP) next.hireTypes = v.hire ? [v.hire] : []
  if (v.minDays !== KEEP) next.minDays = v.minDays
  if (v.keywords !== KEEP) next.keywords = []
  emit('confirm', { conditions: next, changes: out })
  open.value = false
}
</script>

<template>
  <BaseModal v-model="open" title="찾는 공고가 없어요" width="560px">
    <p class="rc__msg">조건을 바꿔서 다시 찾아볼까요? 바꿀 조건만 고르세요. <span class="rec">추천</span>은 Agent가 넓혀 볼 만하다고 본 조건이에요.</p>
    <div class="rc__grid">
      <template v-for="r in rows" :key="r.key">
        <span class="rc__lab">{{ r.label }} <span v-if="r.kind && rec.has(r.kind)" class="rec">추천</span></span>
        <div v-if="r.check" class="rc__chk" :class="{ on: regionChanged }" role="group" aria-label="지역">
          <label v-for="g in regionList" :key="g" class="rc__box" :class="{ all: g === '전국' }">
            <input type="checkbox" :checked="regionsPick.includes(g)" @change="toggleRegion(g)" /> {{ g }}
          </label>
          <span v-if="regionChanged" class="sm rc__to">→ {{ regionTo }}</span>
        </div>
        <label v-else class="rc__sel" :class="{ on: f[r.key] !== KEEP }">
          <span class="sr-only">{{ r.label }}</span>
          <select v-model="f[r.key]" class="input">
            <option :value="KEEP">그대로 ({{ r.now }})</option>
            <option v-for="o in r.opts" :key="String(o.value)" :value="o.value">{{ o.label }}</option>
          </select>
        </label>
      </template>
    </div>
    <p v-if="changed.length" class="sm rc__sum">바꿀 조건 {{ changed.length }}개: {{ changed.map((r) => r.label).join(' · ') }}</p>
    <template #footer>
      <BaseButton variant="ghost" @click="open = false">그대로 둘게요</BaseButton>
      <BaseButton variant="primary" :disabled="!changed.length" @click="go">이 조건으로 다시 찾기</BaseButton>
    </template>
  </BaseModal>
</template>

<style scoped>
.rc__msg { margin: 0 0 12px; }
.rc__grid { display: grid; grid-template-columns: 110px 1fr; gap: 8px 12px; align-items: center; }
.rc__lab { font-weight: 700; font-size: 13px; display: flex; gap: 6px; align-items: center; }
.rc__sel.on .input { border-color: var(--ac); background: var(--acs); }
.rc__chk { display: grid; grid-template-columns: repeat(auto-fill, minmax(72px, 1fr)); gap: 4px 6px; padding: 8px 10px; border: 1px solid var(--line); border-radius: var(--rs); }
.rc__chk.on { border-color: var(--ac); background: var(--acs); }
.rc__box { display: flex; gap: 5px; align-items: center; font-size: 13px; cursor: pointer; }
.rc__box.all { font-weight: 700; }
.rc__to { grid-column: 1 / -1; color: var(--aci); font-weight: 700; }
.rc__lab { align-self: start; padding-top: 8px; }
.rec { font-size: 11px; font-weight: 700; padding: 1px 7px; border-radius: 999px; background: var(--ws); color: var(--wi); }
.rc__sum { margin: 12px 0 0; color: var(--aci); }
@media (max-width: 480px) { .rc__grid { grid-template-columns: 1fr; } }
</style>
