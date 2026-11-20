<script setup>
// 링크로 이동하는 탭 (자소서 작성 | 최종 확인 | 면접 준비 등)
defineProps({ tabs: { type: Array, required: true }, label: String }) // [{label,to,active,disabled,hint}]
</script>

<template>
  <nav class="tabs" :aria-label="label">
    <template v-for="t in tabs" :key="t.label">
      <span v-if="t.disabled" class="tab tab--off" aria-disabled="true" :title="t.hint">{{ t.label }} · 잠금</span>
      <RouterLink v-else :to="t.to" class="tab" :class="{ 'tab--on': t.active }" :aria-current="t.active ? 'page' : undefined">{{ t.label }}</RouterLink>
    </template>
  </nav>
</template>

<style scoped>
.tabs { display: flex; flex-wrap: wrap; gap: 4px; }
.tab { padding: 6px 12px; border-radius: var(--rs); border: 1px solid var(--line); background: var(--sf); color: var(--ink); text-decoration: none; }
.tab--on { background: var(--acs); border-color: var(--ac); color: var(--aci); font-weight: 700; }
.tab--off { background: var(--nt); color: var(--mut); cursor: not-allowed; }
</style>
