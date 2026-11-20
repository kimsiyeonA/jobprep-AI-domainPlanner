<script setup>
import { deepClone } from '@/utils/clone'
// 11 자소서 검토: review_resume 결과(맞춤법 🔴 · 제안 🟡) + 근거. 저장하면 10-2 로 돌아간다.
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useResumeStore } from '@/store'
import { postingApi, resumeApi } from '@/services'
import ResumeTabs from '@/components/resume/ResumeTabs.vue'
import ReviewItem from '@/components/resume/ReviewItem.vue'
import EvidencePanel from '@/components/resume/EvidencePanel.vue'
import MarkedText from '@/components/resume/MarkedText.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseChip from '@/components/common/BaseChip.vue'
import LoadingBlock from '@/components/common/LoadingBlock.vue'

const props = defineProps({ id: String, itemId: String })
const router = useRouter()
const store = useResumeStore()
const item = ref(null)
const review = ref(null)
const posting = ref(null)
const reviewing = ref(false)
const editing = ref(false) // false: 검토 표시 보기 / true: 본문 고치기
const activeId = ref(null)

async function runReview() {
  reviewing.value = true
  review.value = await resumeApi.review(props.id, item.value.id)
  reviewing.value = false
}
onMounted(async () => {
  const r = await store.open(props.id)
  if (store.locked) return router.replace({ name: 'resume-final', params: { id: props.id } })
  item.value = deepClone(r.items.find((i) => i.id === Number(props.itemId)))
  posting.value = await postingApi.detail(r.postingId)
  runReview()
})

const counts = computed(() => ({
  fix: review.value?.items.filter((i) => i.kind !== 'suggest').length ?? 0,
  suggest: review.value?.items.filter((i) => i.kind === 'suggest').length ?? 0,
}))
function apply(it) {
  if (it.from) item.value.body = item.value.body.replace(it.from, it.to)
  it.applied = true
}
const ignore = (it) => (it.ignored = true)
// 아직 처리 안 한 의견만 본문에 표시 (맞춤법은 틀린 말, 제안은 가리키는 문장)
const marks = computed(() =>
  (review.value?.items ?? [])
    .filter((it) => !it.applied && !it.ignored)
    .map((it) => ({ id: it.id, kind: it.kind === 'suggest' ? 'suggest' : 'fix', text: it.kind === 'suggest' ? it.target : it.from })),
)
function pick(id) {
  activeId.value = id
  document.getElementById(`review-${id}`)?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
}

async function rereview() {
  item.value.version += 1
  await store.saveItem(item.value)
  editing.value = false
  runReview()
}
async function saveAndBack() {
  await store.saveItem({ ...item.value, state: 'done', version: item.value.version + 1 })
  router.push({ name: 'resume-write', params: { id: props.id }, query: { q: item.value.id } })
}
const copy = () => navigator.clipboard?.writeText(item.value.body)
</script>

<template>
  <LoadingBlock v-if="!store.current || !item" />
  <template v-else>
    <ResumeTabs :resume="store.current" active="write" />
    <div class="page row">
      <section class="main-col doc" aria-label="자기소개서">
        <div class="bar">
          <strong class="serif">{{ item.no }}. {{ item.title }}</strong>
          <BaseChip tone="err">맞춤법·띄어쓰기 {{ counts.fix }}</BaseChip>
          <BaseChip tone="warn">수정 제안 {{ counts.suggest }}</BaseChip>
          <RouterLink :to="{ name: 'resume-write', params: { id }, query: { q: item.id } }" class="sm ml">← 문항 목록</RouterLink>
          <BaseButton :loading="reviewing" @click="rereview">고친 내용 다시 검토</BaseButton>
          <BaseButton variant="primary" @click="saveAndBack">저장하고 문항으로</BaseButton>
        </div>
        <div class="meta sm">
          <BaseChip tone="ok">자동 저장</BaseChip><span class="mut">버전 {{ item.version }}</span><button type="button" class="link" @click="copy">본문 복사</button>
          <span class="mut full">본문을 여기서 바로 고칠 수 있어요. [고친 내용 다시 검토]는 새 버전으로 저장돼요.</span>
        </div>
        <div class="modes" role="tablist" aria-label="본문 보기 방식">
          <button type="button" role="tab" :aria-selected="!editing" class="mode" :class="{ on: !editing }" @click="editing = false">검토 표시 보기</button>
          <button type="button" role="tab" :aria-selected="editing" class="mode" :class="{ on: editing }" @click="editing = true">본문 고치기</button>
          <span class="legend sm"><span class="lg lg--fix">맞춤법</span><span class="lg lg--sug">제안</span></span>
        </div>
        <MarkedText v-if="!editing" :text="item.body" :marks="marks" :active-id="activeId" @pick="pick" />
        <template v-else>
          <label for="rv-body" class="sr-only">본문</label>
          <textarea id="rv-body" v-model="item.body" class="serif body" rows="14" />
        </template>
        <div v-if="review?.keywords?.length" class="kw sm">
          <strong>면접 키워드</strong>
          <BaseChip v-for="k in review.keywords" :key="k" tone="acc">{{ k }}</BaseChip>
          <RouterLink :to="{ name: 'interview', params: { id } }" class="ml">예상 질문 보기 →</RouterLink>
        </div>
      </section>
      <aside class="side-col">
        <section class="panel">
          <h2>검토 의견</h2>
          <LoadingBlock v-if="reviewing" text="검토 중… (맞춤법 → 공고 근거 대조)" />
          <template v-else>
            <ReviewItem v-for="it in review?.items" :id="`review-${it.id}`" :key="it.id" :item="it" :class="{ active: it.id === activeId }" @apply="apply" @ignore="ignore" />
            <p class="sm mut">AI 검토 결과입니다. 최종 확인은 직접 해 주세요.</p>
          </template>
        </section>
        <EvidencePanel :posting="posting" />
      </aside>
    </div>
  </template>
</template>

<style scoped>
.doc { background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); display: flex; flex-direction: column; }
.bar { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; padding: 14px 18px; border-bottom: 1px solid var(--line); }
.meta { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; padding: 8px 18px 0; }
.full { flex-basis: 100%; }
.ml { margin-left: auto; }
.link { border: 0; background: transparent; color: var(--aci); text-decoration: underline; cursor: pointer; padding: 0; }
.body { border: 0; background: transparent; padding: 18px 26px; font-size: 16px; line-height: 2; resize: vertical; min-height: 320px; }
.kw { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; padding: 14px 18px; border-top: 1px solid var(--line); }
.panel { background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); padding: 14px; display: flex; flex-direction: column; gap: 8px; }
.panel h2 { font-size: 15px; }
.modes { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; padding: 10px 18px 0; }
.mode { padding: 6px 12px; border: 1px solid var(--line); border-radius: var(--rs); background: var(--sf); cursor: pointer; }
.mode.on { background: var(--acs); border-color: var(--ac); color: var(--aci); font-weight: 700; }
.legend { margin-left: auto; display: flex; gap: 10px; color: var(--mut); }
.lg--fix { text-decoration: underline wavy var(--ei); text-underline-offset: 3px; }
.lg--sug { background: var(--hl); padding: 0 4px; }
.active { outline: 2px solid var(--ac); }
</style>
