<script setup>
defineProps({ value: { type: Number, default: 0 }, label: { type: String, default: '진행률' } })
</script>

<template>
  <div class="bar" role="progressbar" :aria-label="label" :aria-valuenow="Math.round(value)" aria-valuemin="0" aria-valuemax="100">
    <div class="bar__fill" :style="{ width: `${Math.min(100, Math.max(0, value))}%` }" />
  </div>
</template>

<style scoped>
.bar { height: 6px; background: var(--nt); border-radius: 999px; overflow: hidden; }
.bar__fill { height: 100%; background: var(--ac); border-radius: 999px; }
</style>
