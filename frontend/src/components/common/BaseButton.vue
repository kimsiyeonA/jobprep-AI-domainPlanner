<script setup>
// to 가 있으면 RouterLink, 없으면 <button>
const props = defineProps({
  to: { type: [String, Object], default: null },
  variant: { type: String, default: 'default' }, // default | primary | dark | danger | ghost
  size: { type: String, default: 'md' }, // md | sm
  pill: Boolean,
  type: { type: String, default: 'button' },
  disabled: Boolean,
  loading: Boolean,
})
</script>

<template>
  <RouterLink v-if="props.to && !disabled" :to="props.to" class="btn" :class="[`btn--${variant}`, `btn--${size}`, { 'btn--pill': pill }]">
    <slot />
  </RouterLink>
  <button
    v-else
    :type="type"
    class="btn"
    :class="[`btn--${variant}`, `btn--${size}`, { 'btn--pill': pill }]"
    :disabled="disabled || loading"
    :aria-busy="loading || undefined"
  >
    <slot />
  </button>
</template>

<style scoped>
.btn {
  display: inline-flex; align-items: center; justify-content: center; gap: 6px;
  min-height: 40px; padding: 9px 14px;
  border-radius: var(--rs); border: 1px solid var(--line);
  background: var(--sf); color: var(--ink);
  text-decoration: none; cursor: pointer; white-space: nowrap;
}
.btn:disabled { opacity: .5; cursor: not-allowed; }
.btn--sm { min-height: 32px; padding: 5px 10px; font-size: 13px; }
.btn--pill { border-radius: 999px; }
.btn--primary { background: var(--ac); border-color: var(--ac); color: var(--onac); font-weight: 700; }
.btn--dark { background: var(--ink); border-color: var(--ink); color: var(--onac); }
.btn--danger { color: var(--ei); border-color: #e9b8ae; }
.btn--ghost { border-color: transparent; background: transparent; color: var(--mut); }
.btn--on { background: var(--acs); border-color: var(--ac); color: var(--aci); font-weight: 700; }
</style>
