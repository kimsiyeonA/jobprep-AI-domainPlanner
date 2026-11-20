<script setup>
// 04-2 관심 공고: 카드 보드, 메모, 비교 선택
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useSavedStore } from '@/store'
import PostingCard from '@/components/posting/PostingCard.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import ToggleChips from '@/components/common/ToggleChips.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import ManualPostingModal from '@/components/posting/ManualPostingModal.vue'
import { useModal } from '@/composables/useModal'
import { daysLeft } from '@/utils/date'

const router = useRouter()
const store = useSavedStore()
const { isOpen: manualOpen, open: openManual } = useModal()
const onManualSaved = (p) => router.push({ name: 'posting-detail', params: { id: p.id }, query: { from: 'saved' } })
const filter = ref('all')
const sort = ref('deadline')
onMounted(() => store.load())

const counts = computed(() => ({
  all: store.items.length,
  plan: store.items.filter((p) => p.hasPlan).length,
  noplan: store.items.filter((p) => !p.hasPlan && daysLeft(p.deadline) >= 0).length,
  expired: store.items.filter((p) => daysLeft(p.deadline) < 0).length,
}))
const filters = computed(() => [
  { value: 'all', label: `전체 ${counts.value.all}` },
  { value: 'plan', label: `계획 있음 ${counts.value.plan}` },
  { value: 'noplan', label: `계획 없음 ${counts.value.noplan}` },
  { value: 'expired', label: `마감 지남 ${counts.value.expired}` },
])
const list = computed(() => {
  const f = {
    all: () => true,
    plan: (p) => p.hasPlan,
    noplan: (p) => !p.hasPlan && daysLeft(p.deadline) >= 0,
    expired: (p) => daysLeft(p.deadline) < 0,
  }[filter.value]
  const arr = store.items.filter(f)
  return sort.value === 'deadline' ? arr.sort((a, b) => a.deadline.localeCompare(b.deadline)) : arr.sort((a, b) => b.savedAt.localeCompare(a.savedAt))
})

const goCompare = () => router.push({ name: 'compare', query: { ids: store.compareIds.join(',') } })
</script>

<template>
  <div class="page">
    <PageHeader title="관심 공고" :sub="`저장 ${store.items.length}건`">
      <template #actions>
        <label for="sv-sort" class="sr-only">정렬</label>
        <select id="sv-sort" v-model="sort" class="input" style="width: 140px"><option value="deadline">마감 임박순</option><option value="saved">저장순</option></select>
        <BaseButton @click="openManual">+ 공고 직접 추가</BaseButton>
        <BaseButton variant="primary" :disabled="store.compareIds.length < 2" @click="goCompare">선택 비교 ({{ store.compareIds.length }})</BaseButton>
      </template>
      <ToggleChips v-model="filter" single :options="filters" label="관심 공고 필터" />
    </PageHeader>

    <EmptyState v-if="!store.items.length" title="아직 저장한 공고가 없어요" desc="공고 카드의 ☆를 눌러 저장하거나, 검색에 없는 공고는 직접 추가하세요."><BaseButton variant="primary" to="/search">공고 찾기</BaseButton><BaseButton @click="openManual">+ 공고 직접 추가</BaseButton></EmptyState>
    <div v-else class="grid-cards">
      <PostingCard
        v-for="p in list"
        :key="p.id"
        :posting="p"
        from="saved"
        :comparing="store.compareIds.includes(p.id)"
        @toggle-compare="store.toggleCompare"
        @toggle-save="store.toggle(p.id, true)"
      >
        <template #extra>
          <label class="sr-only" :for="`memo-${p.id}`">메모</label>
          <input :id="`memo-${p.id}`" class="input memo sm" :value="p.memo" placeholder="📝 메모 추가…" @change="store.updateMemo(p.id, $event.target.value)" />
          <span class="sm mut">저장 {{ p.savedAt }}</span>
        </template>
      </PostingCard>
    </div>
    <ManualPostingModal v-model="manualOpen" @saved="onManualSaved" />
    <p class="sm mut">저장할 때 공고 내용을 함께 보관해서 원본 공고가 내려가도 볼 수 있어요. 두 건 이상 고르면 공고 비교로 가요.</p>
  </div>
</template>

<style scoped>
.memo { background: var(--sf2); padding: 8px 10px; }
</style>
