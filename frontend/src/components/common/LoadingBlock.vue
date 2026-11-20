<script setup>
defineProps({ text: { type: String, default: '불러오는 중…' } })
</script>

<template>
  <p class="sm mut loading" role="status">{{ text }}</p>
</template>

<style scoped>
.loading { padding: 24px; text-align: center; }
</style>
