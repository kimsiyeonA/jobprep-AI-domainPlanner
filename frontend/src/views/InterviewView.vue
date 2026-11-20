<script setup>
// 12 면접 준비: extract_interview_keywords 결과 + 예상 질문 카드
import { computed, onMounted, ref } from 'vue'
import { useResumeStore } from '@/store'
import { resumeApi } from '@/services'
import ResumeTabs from '@/components/resume/ResumeTabs.vue'
import InterviewQuestionCard from '@/components/resume/InterviewQuestionCard.vue'
import LoadingBlock from '@/components/common/LoadingBlock.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import EmptyState from '@/components/common/EmptyState.vue'

const props = defineProps({ id: String })
const store = useResumeStore()
const data = ref(null)
const active = ref(0)
const ready = computed(() => store.current?.status === 'submitted')
onMounted(async () => {
  await store.open(props.id)
  // 면접 키워드는 자소서를 마친(제출 완료) 뒤에 뽑는다
  data.value = ready.value ? await resumeApi.interview(props.id) : { keywords: [], questions: [] }
})
const done = computed(() => data.value?.questions.filter((q) => q.done).length ?? 0)
// 연습 완료 · 메모는 서버에 저장한다 (새로고침해도 남게)
const toggle = (q) => { q.done = !q.done; resumeApi.saveQuestion(props.id, q.id, { done: q.done }) }
const saveMemo = (q, m) => { q.memo = m; resumeApi.saveQuestion(props.id, q.id, { memo: m }) }

// [키워드 다시 뽑기] — 이전 키워드와 다르게 다시 뽑는다. 같은 질문이 다시 나오면 연습 기록은 이어 간다
const refreshing = ref(false)
const refreshMsg = ref('')
async function refresh() {
  const practiced = data.value.questions.filter((q) => q.done || q.memo).length
  if (practiced && !confirm(`연습 기록이 있는 질문이 ${practiced}개 있어요. 다시 뽑으면 같은 질문만 기록이 남고 나머지는 새 질문으로 바뀌어요. 다시 뽑을까요?`)) return
  refreshing.value = true
  refreshMsg.value = ''
  try {
    const before = new Set(data.value.keywords.map((k) => k.text))
    data.value = await resumeApi.interview(props.id, true)
    active.value = 0
    const fresh = data.value.keywords.filter((k) => !before.has(k.text)).length
    refreshMsg.value = fresh ? `새 키워드 ${fresh}개를 뽑았어요.` : '자료가 적어서 비슷한 키워드가 나왔어요. 자소서나 공고 정보를 늘리면 달라져요.'
  } catch (e) {
    refreshMsg.value = e.message
  } finally {
    refreshing.value = false
  }
}
</script>

<template>
  <LoadingBlock v-if="!store.current || !data" />
  <template v-else>
    <ResumeTabs :resume="store.current" active="interview" />
    <div v-if="!ready" class="page page--narrow">
      <EmptyState title="자소서를 마치면 키워드를 뽑을 수 있어요" desc="최종 확인에서 ‘제출 완료’를 켜면, 완성된 자소서에서 면접에 나올 만한 키워드와 예상 질문을 뽑아요.">
        <BaseButton variant="primary" :to="{ name: 'resume-final', params: { id } }">최종 확인으로</BaseButton>
      </EmptyState>
    </div>
    <div v-else class="page row">
      <aside class="kw">
        <h2>면접 키워드</h2>
        <button v-for="(k, i) in data.keywords" :key="k.text" type="button" class="kw__item" :class="{ on: i === active }" @click="active = i">
          <strong>{{ k.text }}</strong><span class="sm mut">출처 · {{ k.src }}</span>
        </button>
        <BaseButton variant="primary" :loading="refreshing" @click="refresh">키워드 다시 뽑기</BaseButton>
        <p class="sm mut" role="status">{{ refreshMsg || '이전과 다른 키워드로 다시 뽑아요. 연습한 질문은 같은 질문이면 기록이 남아요.' }}</p>
      </aside>
      <section class="main-col qs">
        <h1>예상 질문 {{ data.questions.length }} <span class="sm mut">연습 {{ done }} / {{ data.questions.length }}</span></h1>
        <div class="grid-cards">
          <InterviewQuestionCard v-for="q in data.questions" :key="q.id" :question="q" @toggle-done="toggle" @memo="(m) => saveMemo(q, m)" />
        </div>
      </section>
    </div>
  </template>
</template>

<style scoped>
.kw { flex: 1 1 260px; max-width: 300px; display: flex; flex-direction: column; gap: 10px; }
.kw h2 { font-size: 15px; }
.kw__item { text-align: left; padding: 14px; border: 1px solid var(--line); background: var(--sf); border-radius: var(--r); display: flex; flex-direction: column; cursor: pointer; }
.kw__item.on { border: 2px solid var(--ac); }
.qs { display: flex; flex-direction: column; gap: 12px; }
.qs h1 { font-size: 21px; }
</style>
