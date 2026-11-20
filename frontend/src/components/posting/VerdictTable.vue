<script setup>
// 매칭 판정표 (코드 계산 결과 그대로)
import { computed } from 'vue'
import { RESULT_LABEL, scoreOf } from '@/utils/verdict'
const props = defineProps({ verdict: { type: Array, default: () => [] }, salary: { type: Number, default: null } })
const score = computed(() => scoreOf(props.verdict))
const color = { ok: 'var(--oki)', relaxed: 'var(--wi)', fail: 'var(--ei)', unknown: 'var(--mut)' }
</script>

<template>
  <table class="vt">
    <caption class="sm mut">매칭 판정 — 코드 계산 · 충족 {{ score.met }} / 판단 가능 {{ score.total }} (확인 불가 제외)</caption>
    <tbody>
      <tr v-for="v in verdict" :key="v.label" class="tr">
        <th scope="row">{{ v.label }}</th>
        <td v-if="v.label === '급여'"><span v-if="salary">희망 {{ salary.toLocaleString() }}만 원 이상 · </span>공고 데이터에 급여가 없어요 — <strong :style="{ color: color.unknown }">확인 불가 (판정 제외)</strong></td>
        <td v-else>{{ v.value }} — <strong :style="{ color: color[v.result] }">{{ RESULT_LABEL[v.result] }}</strong></td>
      </tr>
    </tbody>
  </table>
</template>

<style scoped>
.vt caption { text-align: left; padding-bottom: 4px; }
.vt th { width: 26%; padding: 9px 0; color: var(--ink); font-size: 14px; }
</style>
