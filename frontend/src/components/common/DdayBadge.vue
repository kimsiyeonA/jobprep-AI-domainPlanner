<script setup>
import { toRef } from 'vue'
import { useDday } from '@/composables/useDday'
const props = defineProps({ deadline: String, chip: Boolean })
const { label } = useDday(toRef(props, 'deadline'))
</script>

<template>
  <span :class="chip ? 'dd-chip' : 'dday'">{{ label }}</span>
</template>

<style scoped>
.dd-chip { padding: 3px 10px; border-radius: 999px; background: var(--acs); color: var(--aci); font-weight: 700; font-size: 12px; white-space: nowrap; }
</style>
