<script setup>
import { computed } from 'vue'
import BaseCard from '@/components/common/BaseCard.vue'
import BaseChip from '@/components/common/BaseChip.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import DdayBadge from '@/components/common/DdayBadge.vue'
import ProgressBar from '@/components/common/ProgressBar.vue'

const props = defineProps({ resume: { type: Object, required: true } })
const r = computed(() => props.resume)
const done = computed(() => r.value.items.filter((i) => i.state === 'done').length)
const submitted = computed(() => r.value.status === 'submitted')
const state = computed(() => {
  if (submitted.value) return { tone: 'ok', label: '제출 완료' }
  if (r.value.items.every((i) => i.state === 'empty')) return { tone: 'neutral', label: '작성 전' }
  return { tone: 'acc', label: '작성 중' }
})
</script>

<template>
  <BaseCard as="article" class="rc">
    <div class="rc__top"><span class="sm mut">{{ r.org }}</span><DdayBadge :deadline="r.deadline" /></div>
    <h3>{{ r.title }}</h3>
    <div class="rc__mid sm"><span>문항 {{ done }} / {{ r.items.length }} 완료</span><BaseChip :tone="state.tone">{{ state.label }}</BaseChip></div>
    <ProgressBar :value="(done / r.items.length) * 100" />
    <div class="sm mut">마지막 수정 {{ r.updatedAt }}</div>
    <div v-if="submitted" class="rc__btns">
      <BaseButton :to="{ name: 'resume-final', params: { id: r.id } }">제출본 보기</BaseButton>
      <BaseButton variant="primary" :to="{ name: 'interview', params: { id: r.id } }">면접 준비 →</BaseButton>
    </div>
    <BaseButton v-else variant="primary" :to="{ name: 'resume-write', params: { id: r.id } }">이어서 쓰기</BaseButton>
  </BaseCard>
</template>

<style scoped>
.rc { display: flex; flex-direction: column; gap: 10px; }
.rc h3 { font-size: 16px; }
.rc__btns { display: flex; gap: 6px; }
.rc__btns > * { flex: 1; }
.rc__top, .rc__mid { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
</style>
