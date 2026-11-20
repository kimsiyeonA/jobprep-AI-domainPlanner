<script setup>
// 13 실행 로그: 실행 목록 + 선택한 실행의 이벤트 (로깅 Agent 요약 포함)
import { onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { logApi } from '@/services'
import RunList from '@/components/log/RunList.vue'
import RunEventTable from '@/components/log/RunEventTable.vue'
import LoadingBlock from '@/components/common/LoadingBlock.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import { CAREER_OPTIONS, HIRE_TYPE_OPTIONS, NCS_OPTIONS } from '@/utils/constants'
import { labelOf } from '@/utils/conditions'

const props = defineProps({ runId: String })
const router = useRouter()
const runs = ref([])
const run = ref(null)

onMounted(async () => {
  runs.value = await logApi.list()
  if (!props.runId && runs.value.length) router.replace({ name: 'logs', params: { runId: runs.value[0].id } })
  else load()
})
async function load() {
  if (props.runId) run.value = await logApi.get(props.runId)
}
watch(() => props.runId, load)
const sec = (ms) => `${(ms / 1000).toFixed(1)}초`
// 요청 조건 (공고 찾기 실행) — 두 실행을 비교하면 바뀐 조건만 달라진 것을 볼 수 있다 (F3010)
const condRows = (c) => (c && 'ncs' in c ? [
  ['직무', labelOf(NCS_OPTIONS, c.ncs) || '전체'],
  ['채용 구분', (c.careers ?? []).map((v) => labelOf(CAREER_OPTIONS, v)).join('·') || '상관없음'],
  ['지역', (c.regions ?? []).join('·') || '전국'],
  ['고용 형태', (c.hireTypes ?? []).map((v) => labelOf(HIRE_TYPE_OPTIONS, v)).join('·') || '상관없음'],
  ['마감 여유', c.minDays ? `${c.minDays}일 이상` : '상관없음'],
  ['키워드', (c.keywords ?? []).join('·') || '없음'],
  ...((c.relax ?? []).length ? [['넓히기로 고른 것', c.relax.join('·')]] : []),
] : [])

// F3014 실행 로그 삭제: 지우면 남은 첫 실행으로 이동
async function goFirst() {
  runs.value = await logApi.list()
  run.value = null
  if (runs.value.length) router.replace({ name: 'logs', params: { runId: runs.value[0].id } })
  else router.replace({ name: 'logs' })
}
async function removeRun() {
  if (!confirm(`‘${run.value.title}’ 실행 기록을 지울까요? 단계별 이벤트도 함께 지워져요.`)) return
  await logApi.remove(run.value.id)
  goFirst()
}
async function clearAll() {
  if (!confirm(`실행 기록 ${runs.value.length}개를 모두 지울까요? 되돌릴 수 없어요.`)) return
  await logApi.clear()
  goFirst()
}
</script>

<template>
  <div class="wrap">
    <RunList :runs="runs" :selected-id="runId" @clear="clearAll" />
    <section class="page main-col">
      <EmptyState v-if="!runs.length" title="실행 기록이 없어요" desc="공고를 찾거나 자소서를 검토하면 여기에 단계별 기록이 남아요." />
      <LoadingBlock v-else-if="!run" />
      <template v-else>
        <div class="head">
          <h1 class="t">{{ run.title }} <span class="sm mut">{{ run.at }}</span></h1>
          <BaseButton variant="danger" size="sm" @click="removeRun">이 실행 삭제</BaseButton>
        </div>
        <div class="kpis">
          <div v-for="[k, v] in [['총 소요', sec(run.totalMs)], ['Tool 호출', `${run.toolCalls}회`], ['재계획', `${run.replans} / 3`], ['오류', run.errors]]" :key="k" class="kpi">
            <div class="sm mut">{{ k }}</div><div class="serif kpi__v">{{ v }}</div>
          </div>
        </div>
        <p v-if="condRows(run.conditions).length" class="cond sm"><strong>요청 조건</strong>
          <span v-for="[k, v] in condRows(run.conditions)" :key="k" class="cond__i"><span class="mut">{{ k }}</span> {{ v }}</span>
        </p>
        <p class="soft summary"><strong>로그 요약</strong> <span class="sm mut">· 로깅 Agent</span><br /><span class="mut">{{ run.summary }}</span></p>
        <RunEventTable v-if="run.events.length" :events="run.events" />
        <p class="sm mut">인증키는 기록하지 않고 **** 로 가려 저장해요.</p>
      </template>
    </section>
  </div>
</template>

<style scoped>
.wrap { flex: 1; display: flex; flex-wrap: wrap; }
.t { font-size: 20px; }
.head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; }
.kpis { display: flex; flex-wrap: wrap; gap: 12px; }
.kpi { flex: 1 1 140px; background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); padding: 14px; }
.kpi__v { font-size: 22px; font-weight: 700; }
.cond { display: flex; flex-wrap: wrap; gap: 6px 14px; align-items: baseline; margin: 0; }
.cond__i { white-space: nowrap; }
.summary { border: 1px solid var(--line); border-radius: var(--r); padding: 14px 16px; }
</style>
