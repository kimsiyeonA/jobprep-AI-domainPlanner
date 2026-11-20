<script setup>
defineProps({ title: String, desc: String })
</script>

<template>
  <div class="empty">
    <strong class="serif">{{ title }}</strong>
    <p v-if="desc" class="sm mut">{{ desc }}</p>
    <slot />
  </div>
</template>

<style scoped>
.empty { border: 1px dashed var(--mut); border-radius: var(--r); padding: 28px; display: flex; flex-direction: column; gap: 8px; align-items: center; text-align: center; }
</style>
