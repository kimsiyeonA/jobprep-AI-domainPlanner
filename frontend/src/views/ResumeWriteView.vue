<script setup>
import { deepClone } from '@/utils/clone'
// 10-2 문항별 작성. ?q=문항ID 로 고른 문항을 기억한다.
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { storeToRefs } from 'pinia'
import { useResumeStore } from '@/store'
import ResumeTabs from '@/components/resume/ResumeTabs.vue'
import QuestionList from '@/components/resume/QuestionList.vue'
import TalentKeywords from '@/components/resume/TalentKeywords.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import ProgressBar from '@/components/common/ProgressBar.vue'
import LoadingBlock from '@/components/common/LoadingBlock.vue'

const props = defineProps({ id: String })
const route = useRoute()
const router = useRouter()
const store = useResumeStore()
const { current: resume, doneCount, allDone, locked } = storeToRefs(store)
const draft = ref(null)
const savedMsg = ref('')

onMounted(async () => {
  await store.open(props.id)
  if (store.locked) router.replace({ name: 'resume-final', params: { id: props.id } })
})
const selectedId = computed(() => Number(route.query.q) || resume.value?.items[0]?.id)
watch([selectedId, resume], () => {
  const it = resume.value?.items.find((i) => i.id === selectedId.value)
  draft.value = it ? deepClone(it) : null
}, { immediate: true })

const select = (id) => router.replace({ query: { q: id } })
async function addItem() {
  const no = resume.value.items.length + 1
  await store.saveItem({ no, title: `문항 ${no}`, limit: 800, body: '', state: 'empty', version: 0 })
  select(resume.value.items.at(-1).id)
}
async function saveDraft() {
  if (draft.value.body && draft.value.state === 'empty') draft.value.state = 'writing'
  await store.saveItem(draft.value)
  savedMsg.value = '임시 저장됨'
}
async function goReview() {
  await saveDraft()
  router.push({ name: 'resume-review', params: { id: props.id, itemId: draft.value.id } })
}
</script>

<template>
  <LoadingBlock v-if="!resume" />
  <template v-else>
    <ResumeTabs :resume="resume" active="write">
      <span class="sm">문항 {{ doneCount }} / {{ resume.items.length }} 완료</span>
      <ProgressBar :value="(doneCount / resume.items.length) * 100" style="width: 120px" />
      <BaseButton :disabled="!allDone" :to="allDone ? { name: 'resume-final', params: { id } } : null" :title="allDone ? '' : '모든 문항 검토가 끝나면 눌려요'">최종 확인 →</BaseButton>
    </ResumeTabs>
    <div class="page row">
      <QuestionList :items="resume.items" :selected-id="selectedId" @select="select" @add="addItem" />
      <section v-if="draft" class="main-col editor">
        <p v-if="locked" class="lock sm">제출 완료로 잠겨 있어요. 고치려면 <RouterLink :to="{ name: 'resume-final', params: { id } }">최종 확인</RouterLink>에서 제출 완료를 해제하세요.</p>
        <div class="head"><h1>{{ draft.no }}. <input v-model="draft.title" class="title-in" aria-label="문항 제목" /></h1><span class="sm mut">{{ draft.body.length }} / {{ draft.limit }}자 · {{ savedMsg }}</span></div>
        <label :for="`body-${draft.id}`" class="sr-only">본문</label>
        <textarea :id="`body-${draft.id}`" v-model="draft.body" class="input serif body" rows="14" :maxlength="draft.limit" :readonly="locked" @input="savedMsg = ''" />
        <div class="act">
          <BaseButton variant="primary" :disabled="locked || !draft.body.trim()" @click="goReview">검토 받기 →</BaseButton>
          <BaseButton :disabled="locked" @click="saveDraft">임시 저장</BaseButton>
        </div>
      </section>
      <aside class="talent"><TalentKeywords :resume-id="id" :locked="locked" /></aside>
    </div>
  </template>
</template>

<style scoped>
.editor { background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); padding: 22px; display: flex; flex-direction: column; gap: 12px; }
.head { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; flex-wrap: wrap; }
.head h1 { font-size: 19px; display: flex; gap: 4px; align-items: baseline; }
.title-in { border: 0; border-bottom: 1px dashed var(--line); background: transparent; font: inherit; }
.body { line-height: 1.9; font-size: 15px; }
.act { display: flex; gap: 8px; }
.talent { flex: 1 1 260px; max-width: 320px; }
.lock { background: var(--nt); padding: 10px 12px; border-radius: var(--rs); }
</style>
