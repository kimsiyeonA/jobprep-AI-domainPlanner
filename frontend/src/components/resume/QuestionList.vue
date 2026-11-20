<script setup>
// 10-2 왼쪽 문항 목록
import BaseChip from '@/components/common/BaseChip.vue'
defineProps({ items: Array, selectedId: Number })
const emit = defineEmits(['select', 'add'])
const STATE = { done: ['ok', '검토 완료 ✓'], writing: ['acc', '작성 중'], empty: ['neutral', '작성 전'] }
</script>

<template>
  <aside class="ql" aria-label="문항">
    <h2>문항</h2>
    <button v-for="it in items" :key="it.id" type="button" class="ql__item" :class="{ on: it.id === selectedId }" @click="emit('select', it.id)">
      <strong>{{ it.no }}. {{ it.title }}</strong>
      <span class="ql__row"><BaseChip :tone="STATE[it.state][0]">{{ STATE[it.state][1] }}</BaseChip><span class="sm mut">{{ it.body.length }} / {{ it.limit }}자</span></span>
    </button>
    <button type="button" class="ql__add" @click="emit('add')">+ 문항 추가</button>
    <p class="sm mut">검토 화면에서 [저장하고 문항으로]를 누르면 이 화면으로 돌아오고, 문항 상태가 ‘검토 완료’로 바뀌어요.</p>
  </aside>
</template>

<style scoped>
.ql { flex: 1 1 260px; max-width: 300px; display: flex; flex-direction: column; gap: 8px; }
.ql h2 { font-size: 15px; }
.ql__item { text-align: left; padding: 12px 14px; border: 1px solid var(--line); background: var(--sf); border-radius: var(--r); display: flex; flex-direction: column; gap: 4px; cursor: pointer; }
.ql__item.on { border: 2px solid var(--ac); }
.ql__row { display: flex; justify-content: space-between; align-items: center; }
.ql__add { padding: 10px; border: 1px dashed var(--line); background: var(--sf); border-radius: var(--rs); cursor: pointer; }
</style>
