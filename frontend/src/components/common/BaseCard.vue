<script setup>
defineProps({
  as: { type: String, default: 'section' },
  selected: Boolean,
  dim: Boolean,
  pad: { type: String, default: '16px' },
})
</script>

<template>
  <component :is="as" class="card" :class="{ 'card--sel': selected, 'card--dim': dim }" :style="{ padding: pad }">
    <slot />
  </component>
</template>

<style scoped>
.card { background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); min-width: 0; }
.card--sel { border: 2px solid var(--ac); }
.card--dim { opacity: .6; }
</style>
