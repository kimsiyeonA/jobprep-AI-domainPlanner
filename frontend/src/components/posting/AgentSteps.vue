<script setup>
// Agent 진행 단계 표시 (조건 확인 → 공고 조회 → 판정 → 응답)
defineProps({ steps: { type: Array, required: true } }) // [{label, state: todo|doing|done}]
const mark = { todo: '', doing: '…', done: ' ✓' }
</script>

<template>
  <ol class="as" aria-label="Agent 진행 단계">
    <li v-for="s in steps" :key="s.label" :class="`as--${s.state}`">{{ s.label }}{{ mark[s.state] }}</li>
  </ol>
</template>

<style scoped>
.as { display: flex; flex-wrap: wrap; gap: 6px; list-style: none; margin: 0; padding: 0; font-size: 13px; }
.as li { padding: 4px 10px; border-radius: 999px; background: var(--nt); color: var(--mut); }
.as--doing { background: var(--acs) !important; color: var(--aci) !important; font-weight: 700; }
.as--done { background: var(--oks) !important; color: var(--oki) !important; }
</style>
