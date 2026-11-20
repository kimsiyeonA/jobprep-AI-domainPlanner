<script setup>
// 06 공고 비교 (+06-1 공고 추가 팝업). ids 는 주소(?ids=a,b)로 받는다.
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useSavedStore, useSearchStore } from '@/store'
import { postingApi } from '@/services'
import PageHeader from '@/components/common/PageHeader.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import LoadingBlock from '@/components/common/LoadingBlock.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import CompareTable from '@/components/posting/CompareTable.vue'
import AddPostingModal from '@/components/posting/AddPostingModal.vue'
import { useModal } from '@/composables/useModal'

const route = useRoute()
const router = useRouter()
const saved = useSavedStore()
const search = useSearchStore()
const { isOpen, open } = useModal()

const ids = computed(() => (route.query.ids ? String(route.query.ids).split(',').filter(Boolean) : []))
const result = ref(null)
const loading = ref(false)

async function load() {
  if (!ids.value.length) return (result.value = null)
  loading.value = true
  result.value = await postingApi.compare(ids.value)
  loading.value = false
}
onMounted(async () => { await saved.load(); load() })
watch(ids, load)

const setIds = (next) => router.replace({ query: { ids: next.join(',') } })
const add = (more) => setIds([...ids.value, ...more])
const remove = (id) => setIds(ids.value.filter((x) => x !== id))
</script>

<template>
  <div class="page">
    <PageHeader title="공고 비교" :sub="`선택한 ${ids.length}건`" :crumbs="[{ label: '관심 공고', to: '/saved' }, { label: '공고 비교' }]">
      <template #actions>
        <BaseButton to="/saved">← 관심 공고로</BaseButton>
        <BaseButton @click="open">+ 공고 추가</BaseButton>
      </template>
    </PageHeader>
    <LoadingBlock v-if="loading" />
    <EmptyState v-else-if="!result" title="비교할 공고를 골라 주세요" desc="관심 공고나 검색 결과에서 2건 이상 고르면 비교할 수 있어요."><BaseButton variant="primary" @click="open">공고 고르기</BaseButton></EmptyState>
    <template v-else>
      <CompareTable :postings="result.postings" @remove="remove" />
      <p class="soft advice"><strong>AI 정리</strong> <span class="mut">{{ result.advice }}</span></p>
    </template>
    <AddPostingModal v-model="isOpen" :saved="saved.items" :recent="search.postings" :current="ids" @add="add" />
  </div>
</template>

<style scoped>
.advice { border: 1px solid var(--line); border-radius: var(--r); padding: 14px 16px; }
</style>
