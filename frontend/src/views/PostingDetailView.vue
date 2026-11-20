<script setup>
// 05 공고 상세 (+05-Q 질문). 왼쪽 목록은 들어온 곳(검색 결과/관심 공고)에 따라 다르다.
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useSearchStore, useSavedStore, useCaseStore } from '@/store'
import { postingApi } from '@/services'
import { useAsync } from '@/composables/useAsync'
import BaseCard from '@/components/common/BaseCard.vue'
import BaseChip from '@/components/common/BaseChip.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import DdayBadge from '@/components/common/DdayBadge.vue'
import LoadingBlock from '@/components/common/LoadingBlock.vue'
import StatusBlock from '@/components/common/StatusBlock.vue'
import VerdictTable from '@/components/posting/VerdictTable.vue'
import PostingQA from '@/components/posting/PostingQA.vue'
import FormattedText from '@/components/common/FormattedText.vue'
import CompetencyGroups from '@/components/posting/CompetencyGroups.vue'
import ManualPostingModal from '@/components/posting/ManualPostingModal.vue'
import { useModal } from '@/composables/useModal'
import { useRouter } from 'vue-router'
import { STATUS_TONE } from '@/utils/verdict'

const props = defineProps({ id: String })
const route = useRoute()
const search = useSearchStore()
const saved = useSavedStore()
const caseStore = useCaseStore()

const from = computed(() => (route.query.from === 'saved' ? 'saved' : 'search'))
const side = computed(() => (from.value === 'saved' ? saved.items : search.postings))
const back = computed(() => (from.value === 'saved' ? { to: '/saved', label: '← 관심 공고' } : { to: '/postings', label: '← 검색 결과' }))

const { data: p, loading, error, run: load } = useAsync((id) => postingApi.detail(id))
const qa = ref([])
const asking = ref(false)
const pending = ref('')

async function refresh() {
  await load(props.id)
  qa.value = await postingApi.listQa(props.id)
}
onMounted(async () => {
  if (from.value === 'saved' && !saved.items.length) await saved.load()
  refresh()
})
watch(() => props.id, refresh)

async function ask(q) {
  asking.value = true
  pending.value = q
  try {
    qa.value.push(await postingApi.ask(props.id, q))
  } finally {
    asking.value = false
  }
}
async function toggleSave() {
  p.value.saved = await saved.toggle(p.value.id, p.value.saved)
}
const noLink = computed(() => !p.value?.srcUrl || p.value.srcUrl === '없음')
const isManual = computed(() => p.value?.source === 'manual')
const router = useRouter()
const { isOpen: editOpen, open: openEdit } = useModal()
async function onEdited() { await refresh(); await saved.load() }
async function removeManual() {
  if (!confirm('직접 추가한 이 공고를 지울까요? 관심 공고에서도 빠져요.')) return
  await postingApi.removeManual(p.value.id)
  await saved.load()
  router.push('/saved')
}
</script>

<template>
  <div class="page row">
    <section aria-label="목록" class="side">
      <RouterLink :to="back.to" class="sm">{{ back.label }}</RouterLink>
      <RouterLink
        v-for="it in side"
        :key="it.id"
        :to="{ name: 'posting-detail', params: { id: it.id }, query: { from } }"
        class="item"
        :class="{ on: it.id === id }"
      >
        <span class="between sm mut"><span>{{ it.org }}</span><DdayBadge :deadline="it.deadline" /></span>
        <strong>{{ it.title }}</strong>
        <span class="between"><span class="sm mut">{{ it.region }} · {{ it.career }}</span><BaseChip v-if="it.statusLabel" :tone="STATUS_TONE[it.status]">{{ it.statusLabel }}</BaseChip></span>
      </RouterLink>
    </section>

    <BaseCard class="main-col detail" pad="22px 24px">
      <LoadingBlock v-if="loading && !p" />
      <StatusBlock v-else-if="error" :code="error.code" />
      <template v-else-if="p">
        <div class="between sm mut"><span>{{ p.org }} · {{ p.region }} · 마감 {{ p.deadline }}</span><DdayBadge :deadline="p.deadline" chip /></div>
        <h1 class="title">{{ p.title }}</h1>
        <p v-if="isManual" class="manual sm"><BaseChip tone="acc">직접 추가</BaseChip> 직접 넣은 공고예요. 판정은 입력한 내용을 지금 고른 케이스 조건과 비교해 계산하고, 기관 사업정보·직무 역량은 조회하지 않아요.</p>
        <section class="txt"><h2 class="h">응시자격</h2><FormattedText :text="p.qualification" :max="14" class="mut" /></section>
        <section v-if="p.pref" class="txt"><h2 class="h">우대사항</h2><FormattedText :text="p.pref" :max="10" class="mut" /></section>
        <VerdictTable :verdict="p.verdict" :salary="caseStore.current?.salary ?? null" />
        <div class="two">
          <div>
            <h2 class="h">기관 사업 <span class="sm mut">· 공공기관 사업정보<template v-if="p.institution.baseYear"> · {{ p.institution.baseYear }}년 기준 자료</template></span></h2>
            <ul v-if="p.institution.businesses.length" class="mut blist"><li v-for="b in p.institution.businesses" :key="b">{{ b }}</li></ul>
            <p v-else :class="p.institution.failed ? 'fail sm' : 'mut'" :role="p.institution.failed ? 'status' : undefined">{{ p.institution.note || '—' }}</p>
            <p v-if="p.institution.baseYear && Number(p.institution.baseYear) < new Date().getFullYear() - 1" class="sm old">오래된 자료일 수 있어요. 기관 홈페이지에서 최신 사업을 확인하세요.</p>
          </div>
          <div>
            <h2 class="h">필요 역량 <span class="sm mut">· 고용24 표준직무기술서</span></h2>
            <!-- 공공누리 제4유형(출처표시·변경금지): 받은 문구를 고치거나 요약하지 않고 그대로 보여 준다 -->
            <CompetencyGroups :competencies="p.competencies" :max="5" />
            <p class="sm mut">원문 그대로 · 출처 고용24(한국고용정보원) · 공공누리 제4유형</p>
          </div>
        </div>
        <p v-if="p.explanation" class="soft expl"><strong>AI 참고 설명</strong> <span class="sm mut">(원문 아님 · 판정표를 바탕으로 AI가 쓴 글)</span><br /><span class="mut">{{ p.explanation }}</span></p>
        <div class="chips">
          <template v-if="isManual">
            <BaseButton @click="openEdit">수정</BaseButton>
            <BaseButton variant="danger" @click="removeManual">삭제</BaseButton>
          </template>
          <BaseButton v-else :variant="p.saved ? 'default' : 'primary'" @click="toggleSave">{{ p.saved ? '★ 관심 해제' : '☆ 관심 저장' }}</BaseButton>
          <BaseButton v-if="p.saved" :to="{ path: '/saved' }">관심 공고에서 계획 만들기 →</BaseButton>
          <a v-if="!noLink" :href="p.srcUrl" target="_blank" rel="noopener" class="src">원문 보기</a>
          <span v-else class="sm mut src">원문 링크 없음 — 기관 채용 페이지에서 “{{ p.org }}” 검색</span>
        </div>
        <p v-if="!isManual" class="sm mut">출처: 공공기관 채용정보(잡알리오) · 직무 정보: 고용24(한국고용정보원) · 지원 전 원문 공고를 확인하세요.</p>
        <PostingQA :items="qa" :asking="asking" :pending="pending" class="qa" @ask="ask" />
        <ManualPostingModal v-if="isManual" v-model="editOpen" :posting="p" @saved="onEdited" />
      </template>
    </BaseCard>
  </div>
</template>

<style scoped>
.side { flex: 1 1 300px; max-width: 360px; display: flex; flex-direction: column; gap: 8px; }
.item { display: flex; flex-direction: column; gap: 4px; padding: 12px 14px; border: 1px solid var(--line); border-radius: var(--r); background: var(--sf); color: var(--ink); text-decoration: none; }
.item.on { border: 2px solid var(--ac); }
.between { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.detail { display: flex; flex-direction: column; gap: 14px; }
.title { font-size: 23px; }
.two { display: flex; flex-wrap: wrap; gap: 16px; }
.two > div { flex: 1 1 240px; }
.h { font-size: 14px; margin-bottom: 6px; }
.chips { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.expl { border-radius: var(--rs); padding: 12px; }
.src { padding: 10px 4px; }
.qa { margin-top: 8px; }
.lab { color: var(--ink); font-weight: 700; margin-right: 6px; }
.txt { background: var(--sf2); border-radius: var(--rs); padding: 12px 14px; }
.blist { margin: 0; padding-left: 18px; line-height: 1.6; }
.old { color: var(--wi); margin-top: 4px; }
.manual { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; background: var(--sf2); padding: 8px 10px; border-radius: var(--rs); }
.fail { color: var(--wi); background: var(--ws); padding: 6px 10px; border-radius: var(--rs); }
</style>
