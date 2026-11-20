<script setup>
// 화면 제목 줄: 경로(breadcrumb) · 제목 · 보조 문구 · 오른쪽 버튼
defineProps({ title: String, sub: String, crumbs: { type: Array, default: () => [] } })
</script>

<template>
  <div class="ph">
    <nav v-if="crumbs.length" aria-label="경로" class="sm ph__crumbs">
      <template v-for="(c, i) in crumbs" :key="i">
        <RouterLink v-if="c.to" :to="c.to">{{ c.label }}</RouterLink>
        <span v-else>{{ c.label }}</span>
        <span v-if="i < crumbs.length - 1" class="mut"> › </span>
      </template>
    </nav>
    <div class="ph__row">
      <h1 class="ph__title">{{ title }} <span v-if="sub" class="mut ph__sub">{{ sub }}</span></h1>
      <div class="ph__actions"><slot name="actions" /></div>
    </div>
    <slot />
  </div>
</template>

<style scoped>
.ph { display: flex; flex-direction: column; gap: 8px; }
.ph__row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.ph__title { font-size: 21px; }
.ph__sub { font-size: 14px; font-weight: 400; font-family: var(--font-body); }
.ph__actions { margin-left: auto; display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
</style>
