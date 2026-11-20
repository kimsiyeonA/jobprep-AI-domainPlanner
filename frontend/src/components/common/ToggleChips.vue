<script setup>
// 여러 개(또는 하나) 고르는 둥근 버튼 묶음. v-model = 고른 value 배열 (single 이면 값 하나)
const props = defineProps({
  options: { type: Array, required: true }, // [{value,label}] 또는 ['문자열']
  modelValue: { type: [Array, String, Number], default: () => [] },
  single: Boolean,
  label: { type: String, default: '' },
})
const emit = defineEmits(['update:modelValue'])

const norm = (o) => (typeof o === 'object' ? o : { value: o, label: o })
const isOn = (v) => (props.single ? props.modelValue === v : props.modelValue.includes(v))

function toggle(v) {
  if (props.single) return emit('update:modelValue', v)
  const next = isOn(v) ? props.modelValue.filter((x) => x !== v) : [...props.modelValue, v]
  emit('update:modelValue', next)
}
</script>

<template>
  <div class="chips" role="group" :aria-label="label || undefined">
    <button
      v-for="o in options.map(norm)"
      :key="o.value"
      type="button"
      class="tc"
      :class="{ 'tc--on': isOn(o.value) }"
      :aria-pressed="isOn(o.value)"
      @click="toggle(o.value)"
    >
      {{ o.label }}
    </button>
  </div>
</template>

<style scoped>
.chips { display: flex; flex-wrap: wrap; gap: 6px; }
.tc { padding: 7px 12px; border-radius: 999px; border: 1px solid var(--line); background: var(--sf); cursor: pointer; }
.tc--on { background: var(--acs); border-color: var(--ac); color: var(--aci); font-weight: 700; }
</style>
