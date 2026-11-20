<script setup>
import BaseButton from '@/components/common/BaseButton.vue'
defineProps({ conn: Object })
const LABEL = { ok: '정상', warn: '확인 필요', err: '오류' }
const DOT = { ok: 'var(--oki)', warn: 'var(--wi)', err: 'var(--ei)' }
</script>

<template>
  <div class="cc">
    <div class="cc__top"><strong>{{ conn.name }}</strong><span class="sm cc__st"><span class="cc__dot" :style="{ background: DOT[conn.state] }" aria-hidden="true" />{{ LABEL[conn.state] }}</span></div>
    <span class="sm mut">{{ conn.src }}</span>
    <span class="sm">{{ conn.note ?? `평균 ${conn.avgMs >= 1000 ? (conn.avgMs / 1000).toFixed(1) + '초' : conn.avgMs + 'ms'} · 오늘 ${conn.count}회` }}</span>
    <BaseButton v-if="conn.key === 'google' && conn.state !== 'ok'" size="sm" variant="primary" to="/settings" style="align-self: flex-start">다시 연결</BaseButton>
  </div>
</template>

<style scoped>
.cc { background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); padding: 14px; display: flex; flex-direction: column; gap: 4px; }
.cc__top { display: flex; justify-content: space-between; align-items: center; }
.cc__st { display: flex; gap: 6px; align-items: center; }
.cc__dot { width: 9px; height: 9px; border-radius: 50%; }
</style>
