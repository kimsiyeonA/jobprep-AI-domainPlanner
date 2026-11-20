<script setup>
// locked: 새 케이스를 만드는 중이면 기존 케이스를 고를 수 없게 회색으로 잠근다
import { MAX_CASES } from '@/utils/constants'
import { summarize } from '@/utils/conditions'
defineProps({ cases: Array, selectedId: [Number, String], locked: Boolean })
const emit = defineEmits(['select'])
</script>

<template>
  <aside class="cl" aria-label="조건 케이스 목록">
    <div class="cl__head"><h1>조건 케이스</h1><span class="sm mut">{{ cases.length }} / {{ MAX_CASES }}</span></div>
    <button
      v-for="c in cases"
      :key="c.id"
      type="button"
      class="cl__item"
      :class="{ on: c.id === selectedId }"
      :disabled="locked"
      :aria-disabled="locked"
      @click="emit('select', c.id)"
    >
      <strong>{{ c.name }}</strong>
      <span class="sm mut">{{ summarize(c) }}</span>
    </button>
    <p v-if="locked" class="sm mut">새 케이스를 저장하거나 취소하면 기존 케이스를 다시 고를 수 있어요.</p>
    <p v-else class="sm mut">새 케이스는 홈의 [+ 케이스 추가]에서 만들어요. 여기서는 만들어 둔 케이스를 고치고 지워요.</p>
  </aside>
</template>

<style scoped>
.cl { flex: 1 1 240px; max-width: 280px; display: flex; flex-direction: column; gap: 10px; }
.cl__head { display: flex; justify-content: space-between; align-items: baseline; }
.cl__head h1 { font-size: 19px; }
.cl__item { text-align: left; padding: 14px; border: 1px solid var(--line); background: var(--sf); border-radius: var(--r); display: flex; flex-direction: column; gap: 2px; cursor: pointer; }
.cl__item.on { border: 2px solid var(--ac); }
.cl__item:disabled { background: var(--nt); color: var(--mut); cursor: not-allowed; opacity: .7; }
</style>
