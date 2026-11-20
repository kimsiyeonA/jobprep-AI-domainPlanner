<script setup>
defineProps({ checks: Array }) // [{label, ok, note}]
</script>

<template>
  <section class="sc">
    <h2>제출 전 확인</h2>
    <ul>
      <li v-for="c in checks" :key="c.label">
        <span class="sc__mark" :class="c.ok ? 'ok' : 'warn'" :aria-label="c.ok ? '완료' : '확인 필요'">{{ c.ok ? '✓' : '!' }}</span>
        <span class="sc__label">{{ c.label }}</span>
        <span class="sm mut">{{ c.note }}</span>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.sc { background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); padding: 16px; }
.sc h2 { font-size: 15px; margin-bottom: 6px; }
.sc ul { list-style: none; margin: 0; padding: 0; font-size: 12px; }
.sc li { display: flex; gap: 8px; align-items: center; padding: 7px 0; border-top: 1px solid var(--line); }
.sc__label { flex: 1; }
.sc__mark { padding: 2px 8px; border-radius: 999px; }
.sc__mark.ok { background: var(--oks); color: var(--oki); }
.sc__mark.warn { background: var(--ws); color: var(--wi); }
</style>
