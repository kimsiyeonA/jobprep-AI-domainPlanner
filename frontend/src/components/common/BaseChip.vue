<script setup>
defineProps({ tone: { type: String, default: 'neutral' } }) // neutral | ok | warn | acc | err
</script>

<template>
  <span class="chip" :class="`chip--${tone}`"><slot /></span>
</template>

<style scoped>
.chip { display: inline-flex; align-items: center; gap: 4px; padding: 3px 10px; border-radius: 999px; font-size: 12px; white-space: nowrap; background: var(--nt); color: var(--ink); }
.chip--ok { background: var(--oks); color: var(--oki); }
.chip--warn { background: var(--ws); color: var(--wi); }
.chip--acc { background: var(--acs); color: var(--aci); }
.chip--err { background: var(--es); color: var(--ei); }
</style>
