<script setup>
// 13 왼쪽 실행 목록
import { computed, ref } from 'vue'
import BaseChip from '@/components/common/BaseChip.vue'
const props = defineProps({ runs: Array, selectedId: String })
const emit = defineEmits(['clear'])
const filter = ref('all')
const shown = computed(() => props.runs.filter((r) => filter.value === 'all' || (filter.value === 'err' ? r.errors > 0 : r.replans > 0)))
</script>

<template>
  <aside class="rl" aria-label="실행 목록">
    <label for="rl-f" class="sr-only">상태 필터</label>
    <select id="rl-f" v-model="filter" class="input"><option value="all">전체</option><option value="err">오류만</option><option value="replan">재계획 있음</option></select>
    <RouterLink v-for="r in shown" :key="r.id" :to="{ name: 'logs', params: { runId: r.id } }" class="rl__item" :class="{ on: r.id === selectedId }">
      <span class="rl__row"><strong class="sm">{{ r.at.slice(11) }}</strong><BaseChip :tone="r.status">{{ r.statusLabel }}</BaseChip></span>
      <span class="sm mut">{{ r.title }}</span>
    </RouterLink>
    <p v-if="!runs.length" class="sm mut">실행 기록이 없어요.</p>
    <button v-else type="button" class="rl__clear sm" @click="emit('clear')">전체 비우기</button>
  </aside>
</template>

<style scoped>
.rl { flex: 1 1 250px; max-width: 280px; background: var(--sf); border-right: 1px solid var(--line); padding: 14px; display: flex; flex-direction: column; gap: 6px; }
.rl__item { padding: 10px; border-radius: var(--rs); color: var(--ink); text-decoration: none; display: flex; flex-direction: column; }
.rl__item.on { background: var(--acs); }
.rl__clear { margin-top: auto; padding: 8px 10px; border: 1px solid #e9b8ae; background: var(--sf); color: var(--ei); border-radius: var(--rs); cursor: pointer; }
.rl__row { display: flex; justify-content: space-between; align-items: center; }
</style>
