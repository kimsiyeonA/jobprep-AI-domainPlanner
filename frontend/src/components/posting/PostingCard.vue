<script setup>
// 공고 카드 (04-1 검색 결과 / 04-2 관심 공고 공용)
import { computed } from 'vue'
import BaseCard from '@/components/common/BaseCard.vue'
import BaseChip from '@/components/common/BaseChip.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import DdayBadge from '@/components/common/DdayBadge.vue'
import { dots, STATUS_TONE } from '@/utils/verdict'
import { mmdd, daysLeft } from '@/utils/date'

const props = defineProps({
  posting: { type: Object, required: true },
  from: { type: String, default: 'search' }, // search | saved — 상세의 '뒤로 가기' 대상
  comparing: Boolean,
  showMemo: Boolean,
})
const emit = defineEmits(['toggle-save', 'toggle-compare'])
const p = computed(() => props.posting)
const expired = computed(() => daysLeft(p.value.deadline) < 0)
</script>

<template>
  <BaseCard as="article" :selected="comparing" :dim="expired" class="pc">
    <div class="pc__top">
      <label v-if="from === 'saved'" class="sm mut pc__chk">
        <input type="checkbox" :checked="comparing" :disabled="expired" @change="emit('toggle-compare', p.id)" /> {{ p.org }}
      </label>
      <span v-else class="sm mut">{{ p.org }}</span>
      <DdayBadge :deadline="p.deadline" />
    </div>
    <h3 class="pc__title">{{ p.title }}</h3>
    <BaseChip v-if="p.source === 'manual'" tone="acc" class="pc__src">직접 추가</BaseChip>
    <div class="sm mut">{{ p.region }} · {{ p.career }} · 마감 {{ mmdd(p.deadline) }}</div>
    <div class="pc__mid">
      <span class="pc__dots" :aria-label="`조건 충족 ${p.score?.met}/${p.score?.total}`">{{ dots(p.score?.met, p.score?.total) }}</span>
      <BaseChip v-if="from === 'saved'" :tone="p.hasPlan ? 'ok' : 'neutral'">{{ p.hasPlan ? '계획 있음' : '계획 없음' }}</BaseChip>
      <BaseChip v-else :tone="STATUS_TONE[p.status]">{{ p.statusLabel }}</BaseChip>
    </div>
    <slot name="extra" />
    <div class="pc__act">
      <BaseButton v-if="from === 'saved'" :variant="p.hasPlan ? 'default' : 'primary'" :to="p.hasPlan ? { name: 'plan-edit', params: { id: p.planId } } : { name: 'plan-new', query: { posting: p.id } }">
        {{ p.hasPlan ? '계획 열기' : '계획 만들기' }}
      </BaseButton>
      <BaseButton :to="{ name: 'posting-detail', params: { id: p.id }, query: { from } }">상세</BaseButton>
      <BaseButton :aria-label="p.saved ? '관심 해제' : '관심 저장'" :aria-pressed="!!p.saved" @click="emit('toggle-save', p)">{{ p.saved ? '★' : '☆' }}</BaseButton>
    </div>
  </BaseCard>
</template>

<style scoped>
.pc { display: flex; flex-direction: column; gap: 8px; }
.pc__top, .pc__mid { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.pc__chk { display: flex; gap: 6px; align-items: center; }
.pc__title { font-size: 16px; }
.pc__src { align-self: flex-start; }
.pc__dots { letter-spacing: 2px; color: var(--ac); }
.pc__act { display: flex; gap: 6px; margin-top: 4px; }
.pc__act > :not(:last-child) { flex: 1; }
</style>
