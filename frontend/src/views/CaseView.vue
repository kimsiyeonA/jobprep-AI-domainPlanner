<script setup>
// 02 조건 케이스
// - 관리 모드 (/cases): 만들어 둔 케이스를 고치거나 지운다. 새로 만들기는 여기서 하지 않는다.
// - 추가 모드 (/cases?new=1, 홈의 '+ 케이스 추가'): 새 케이스 하나만 만든다. 저장·취소 말고는 잠근다.
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { storeToRefs } from 'pinia'
import { useCaseStore, useSearchStore, emptyConditions } from '@/store'
import CaseList from '@/components/case/CaseList.vue'
import CaseForm from '@/components/case/CaseForm.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import { caseToConditions } from '@/utils/conditions'
import { deepClone } from '@/utils/clone'
import { MAX_CASES } from '@/utils/constants'

const route = useRoute()
const router = useRouter()
const store = useCaseStore()
const search = useSearchStore()
const { cases, currentId } = storeToRefs(store)
const form = ref(null)
const saving = ref(false)
const message = ref('')

const isNew = computed(() => !!route.query.new)
const full = computed(() => cases.value.length >= MAX_CASES)

function openNew() {
  form.value = { ...emptyConditions(), name: `새 케이스 ${cases.value.length + 1}`, skills: [], education: '전문학사' }
}
function openCurrent() {
  form.value = store.current ? deepClone(store.current) : null
}

// 추가 모드는 목록을 기다리지 않고 폼부터 연다 (11/19: 목록을 못 불러오면 폼이 안 열리고 '케이스가 없어요'만 보였음)
function openByMode() {
  if (isNew.value) full.value ? (form.value = null) : openNew()
  else openCurrent()
}
onMounted(async () => {
  if (isNew.value) openNew()
  try {
    await store.load()
  } catch (e) {
    message.value = `케이스 목록을 불러오지 못했어요 (${e.code || e.message}). 백엔드가 켜져 있는지 확인해 주세요.`
  }
  if (isNew.value && form.value?.name?.startsWith('새 케이스')) form.value.name = `새 케이스 ${cases.value.length + 1}`
  if (!isNew.value || full.value) openByMode()
})
watch(currentId, () => !isNew.value && openCurrent())
watch(isNew, (v) => (v ? openNew() : openCurrent()))

async function save() {
  saving.value = true
  try {
    const saved = await store.save(form.value)
    store.select(saved.id)
    message.value = isNew.value ? `‘${saved.name}’ 케이스를 만들었어요.` : '저장했어요.'
    if (isNew.value) router.replace('/') // 새로 만든 뒤에는 홈으로 (홈에서 바로 선택된 상태)
  } catch (e) {
    message.value = e.message
  } finally {
    saving.value = false
  }
}
const cancel = () => router.back()
async function remove() {
  if (!confirm(`‘${form.value.name}’ 케이스를 삭제할까요?`)) return
  await store.remove(form.value.id)
  message.value = '삭제했어요.'
}
function searchNow() {
  search.run(caseToConditions(form.value))
  router.push('/postings')
}
</script>

<template>
  <!-- 추가 모드는 관리 화면(왼쪽 목록)과 헷갈리지 않게 폼 하나만 (11/19 피드백) -->
  <div class="page" :class="isNew ? 'add' : 'row'">
    <CaseList v-if="!isNew" :cases="cases" :selected-id="form?.id" @select="store.select" />
    <nav v-else aria-label="경로" class="sm add__nav"><RouterLink to="/">← 홈</RouterLink> <span class="mut">· 케이스 {{ cases.length }} / {{ MAX_CASES }}</span></nav>
    <div :class="isNew ? 'add__col' : 'main-col'">
      <p v-if="message" class="sm mut" role="status">{{ message }}</p>
      <EmptyState v-if="isNew && full" :title="`케이스는 ${MAX_CASES}개까지 만들 수 있어요`" desc="필요 없는 케이스를 지운 뒤 다시 추가해 주세요.">
        <BaseButton variant="primary" to="/cases">케이스 관리로</BaseButton>
      </EmptyState>
      <CaseForm v-else-if="form" v-model="form" :mode="isNew ? 'new' : 'edit'" :saving="saving" @save="save" @cancel="cancel" @search="searchNow" @remove="remove" />
      <EmptyState v-else title="만들어 둔 케이스가 없어요" desc="아래 버튼이나 홈의 [+ 케이스 추가]에서 만들 수 있어요."><BaseButton variant="primary" :to="{ path: '/cases', query: { new: 1 } }">+ 케이스 추가</BaseButton></EmptyState>
    </div>
  </div>
</template>

<style scoped>
.add { max-width: 920px; margin: 0 auto; width: 100%; }
.add__nav { display: flex; gap: 6px; }
.add__col { display: flex; flex-direction: column; gap: 8px; }
</style>