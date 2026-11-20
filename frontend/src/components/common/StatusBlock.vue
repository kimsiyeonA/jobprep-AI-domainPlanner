<script setup>
// 오류 코드별 안내 (15 상태 모음의 카드). 버튼은 slot 으로 받는다.
import { computed } from 'vue'
import { errorInfo } from '@/utils/errorMessages'
import BaseChip from './BaseChip.vue'
const props = defineProps({ code: String, title: String, desc: String })
const info = computed(() => errorInfo(props.code))
</script>

<template>
  <section class="sb" role="status">
    <BaseChip :tone="info.tone">{{ code }}</BaseChip>
    <strong class="serif">{{ title ?? info.title }}</strong>
    <p class="sm mut">{{ desc ?? info.desc }}</p>
    <div v-if="$slots.default" class="sb__act"><slot /></div>
  </section>
</template>

<style scoped>
.sb { background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); padding: 18px; display: flex; flex-direction: column; gap: 8px; align-items: flex-start; }
.sb__act { display: flex; flex-wrap: wrap; gap: 6px; }
</style>
