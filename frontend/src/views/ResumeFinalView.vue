<script setup>
// 11-2 최종 확인: 전체 문항 한 번에 보기 · 제출 전 확인 · 제출 완료 표시
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { storeToRefs } from 'pinia'
import { useResumeStore } from '@/store'
import ResumeTabs from '@/components/resume/ResumeTabs.vue'
import SubmitChecklist from '@/components/resume/SubmitChecklist.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import LoadingBlock from '@/components/common/LoadingBlock.vue'

const props = defineProps({ id: String })
const router = useRouter()
const store = useResumeStore()
const { current: resume, allDone, locked } = storeToRefs(store)
onMounted(() => store.open(props.id))

const checks = computed(() => {
  const r = resume.value
  if (!r) return []
  const over = r.items.filter((i) => i.body.length > i.limit)
  return [
    { label: `문항 ${r.items.length}개 모두 검토 완료`, ok: allDone.value },
    { label: '글자 수 제한 이내', ok: !over.length, note: over.length ? `${over.length}개 초과` : '' },
    { label: '응시자격 직접 확인', ok: false, note: '원문 공고 확인' },
  ]
})
const allText = computed(() => resume.value?.items.map((i) => `${i.no}. ${i.title}\n${i.body}`).join('\n\n') ?? '')
const copyAll = () => navigator.clipboard?.writeText(allText.value)
const download = () => {
  const url = URL.createObjectURL(new Blob([allText.value], { type: 'text/plain' }))
  Object.assign(document.createElement('a'), { href: url, download: `${resume.value.org}_자소서.txt` }).click()
  URL.revokeObjectURL(url)
}
const toggling = ref(false)
async function toggleSubmit() {
  toggling.value = true
  await store.toggleSubmit() // 화면은 그대로 두고 상태만 바꾼다
  toggling.value = false
}
</script>

<template>
  <LoadingBlock v-if="!resume" />
  <template v-else>
    <ResumeTabs :resume="resume" active="final" />
    <div class="page row">
      <article class="main-col doc">
        <section v-for="it in resume.items" :key="it.id" class="item">
          <div class="head"><h2>{{ it.no }}. {{ it.title }}</h2><span class="sm mut">{{ it.body.length }} / {{ it.limit }}자<template v-if="!locked"> · <RouterLink :to="{ name: 'resume-write', params: { id }, query: { q: it.id } }">고치기</RouterLink></template></span></div>
          <p class="serif body">{{ it.body || '(아직 비어 있어요)' }}</p>
        </section>
      </article>
      <aside class="side-col">
        <SubmitChecklist :checks="checks" />
        <section class="box"><h2>내보내기</h2><BaseButton @click="copyAll">전체 복사</BaseButton><BaseButton @click="download">텍스트 파일 받기</BaseButton></section>
        <section class="box">
          <h2>제출</h2>
          <p class="sm mut">지원 사이트에 제출한 뒤 켜 주세요. 켜면 자소서 작성이 잠기고, 지원 계획의 ‘서류 제출’ 단계가 완료로 바뀌어요. 다시 누르면 해제돼요.</p>
          <button type="button" class="switch" role="switch" :aria-checked="locked" :disabled="toggling" @click="toggleSubmit">
            <span class="switch__track"><span class="switch__dot" /></span>
            <span>{{ locked ? '제출 완료 · 수정 잠금' : '제출 완료로 표시' }}</span>
          </button>
          <BaseButton :to="{ name: 'interview', params: { id } }">면접 준비 →</BaseButton>
        </section>
      </aside>
    </div>
  </template>
</template>

<style scoped>
.doc { background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); padding: 8px 26px 18px; }
.item { padding: 16px 0; border-top: 1px solid var(--line); display: flex; flex-direction: column; gap: 6px; }
.item:first-child { border-top: 0; }
.head { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; flex-wrap: wrap; }
.head h2 { font-size: 16px; }
.body { line-height: 1.95; font-size: 15px; white-space: pre-line; }
.box { background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); padding: 16px; display: flex; flex-direction: column; gap: 8px; }
.box h2 { font-size: 15px; }
.switch { display: flex; align-items: center; gap: 10px; padding: 10px 12px; border: 1px solid var(--line); border-radius: var(--rs); background: var(--sf); cursor: pointer; text-align: left; }
.switch[aria-checked='true'] { border-color: var(--oki); background: var(--oks); color: var(--oki); font-weight: 700; }
.switch__track { width: 38px; height: 22px; border-radius: 999px; background: var(--line); position: relative; flex: none; transition: background .15s; }
.switch__dot { position: absolute; top: 3px; left: 3px; width: 16px; height: 16px; border-radius: 50%; background: #fff; transition: left .15s; }
.switch[aria-checked='true'] .switch__track { background: var(--oki); }
.switch[aria-checked='true'] .switch__dot { left: 19px; }
</style>
