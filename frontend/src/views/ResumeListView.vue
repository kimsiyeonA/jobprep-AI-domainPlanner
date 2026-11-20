<script setup>
// 10-1 내 자소서 (카드)
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useResumeStore, useSavedStore } from '@/store'
import { resumeApi } from '@/services'
import ResumeCard from '@/components/resume/ResumeCard.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import ToggleChips from '@/components/common/ToggleChips.vue'

const router = useRouter()
const store = useResumeStore()
const saved = useSavedStore()
const tab = ref('writing')
const pick = ref('')
onMounted(() => { store.loadList(); saved.load() })

const list = computed(() => store.list.filter((r) => (tab.value === 'submitted' ? r.status === 'submitted' : r.status !== 'submitted')))
const tabs = computed(() => [
  { value: 'writing', label: `작성 중 ${store.list.filter((r) => r.status !== 'submitted').length}` },
  { value: 'submitted', label: `제출 완료 ${store.list.filter((r) => r.status === 'submitted').length}` },
])
// 자소서는 관심/계획 공고에만 연결한다
const candidates = computed(() => saved.items.filter((p) => !store.list.some((r) => r.postingId === p.id)))

async function create() {
  if (!pick.value) return
  const r = await resumeApi.create(pick.value)
  router.push({ name: 'resume-write', params: { id: r.id } })
}
</script>

<template>
  <div class="page">
    <PageHeader title="내 자소서" :sub="`${store.list.length}건`">
      <template #actions><ToggleChips v-model="tab" single :options="tabs" label="자소서 상태" /></template>
    </PageHeader>
    <div class="grid-cards">
      <ResumeCard v-for="r in list" :key="r.id" :resume="r" />
      <div class="new">
        <strong>+ 새 자소서</strong>
        <span class="sm mut">관심 공고에서 공고를 고르면, 그 공고의 문항으로 시작해요.</span>
        <label for="new-posting" class="sr-only">공고 선택</label>
        <select id="new-posting" v-model="pick" class="input" @change="create">
          <option value="">공고 고르기…</option>
          <option v-for="p in candidates" :key="p.id" :value="p.id">{{ p.org }} · {{ p.title }}</option>
        </select>
      </div>
    </div>
  </div>
</template>

<style scoped>
.new { border: 1px dashed var(--mut); border-radius: var(--r); padding: 16px; display: flex; flex-direction: column; gap: 8px; }
</style>
