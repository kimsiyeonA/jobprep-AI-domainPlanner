<script setup>
// 06 공고 비교표: 공고는 열, 조건은 행
import { computed } from 'vue'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseChip from '@/components/common/BaseChip.vue'
import DdayBadge from '@/components/common/DdayBadge.vue'
import { RESULT_LABEL, RESULT_TONE } from '@/utils/verdict'

const props = defineProps({ postings: { type: Array, required: true } })
const emit = defineEmits(['remove'])
const rows = computed(() => {
  const labels = [...new Set(props.postings.flatMap((p) => p.verdict.map((v) => v.label)))]
  return labels.map((label) => ({ label, cells: props.postings.map((p) => p.verdict.find((v) => v.label === label)) }))
})
</script>

<template>
  <div class="table-wrap ct">
    <table :style="{ minWidth: `${200 + postings.length * 220}px` }">
      <thead>
        <tr>
          <th scope="col" class="ct__cond">조건</th>
          <th v-for="p in postings" :key="p.id" scope="col" class="ct__col">
            <div class="sm mut">{{ p.org }}</div>
            <div class="serif ct__name">{{ p.title }}</div>
            <DdayBadge :deadline="p.deadline" chip />
            <button type="button" class="ct__x sm" :aria-label="`${p.org} 비교에서 빼기`" @click="emit('remove', p.id)">빼기</button>
          </th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="r in rows" :key="r.label" class="tr">
          <th scope="row" class="ct__cond">{{ r.label }}</th>
          <td v-for="(c, i) in r.cells" :key="i" class="ct__cell">
            <BaseChip v-if="c" :tone="RESULT_TONE[c.result]" :title="c.value">{{ c.result === 'ok' ? c.value : RESULT_LABEL[c.result] }}</BaseChip>
            <span v-else class="mut">—</span>
          </td>
        </tr>
        <tr class="tr">
          <td />
          <td v-for="p in postings" :key="p.id" class="ct__cell">
            <div class="ct__btns">
              <BaseButton size="sm" :to="{ name: 'posting-detail', params: { id: p.id }, query: { from: 'saved' } }">상세</BaseButton>
              <BaseButton size="sm" variant="primary" :to="{ name: 'plan-new', query: { posting: p.id } }">이 공고로 계획 →</BaseButton>
            </div>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.ct { background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); }
.ct__cond { padding: 11px 14px; width: 16%; }
.ct__col { padding: 14px; text-align: center; vertical-align: top; }
.ct__name { color: var(--ink); font-weight: 700; font-size: 14px; margin: 2px 0 4px; }
.ct__x { display: block; margin: 6px auto 0; border: 0; background: transparent; color: var(--mut); cursor: pointer; text-decoration: underline; }
.ct__cell { padding: 11px; text-align: center; }
.ct__btns { display: flex; gap: 6px; justify-content: center; flex-wrap: wrap; }
</style>
