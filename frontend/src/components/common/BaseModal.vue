<script setup>
// v-model 로 여닫는 모달. Esc · 바깥 클릭으로 닫힘
import { onBeforeUnmount, watch } from 'vue'
const props = defineProps({ modelValue: Boolean, title: String, width: { type: String, default: '620px' } })
const emit = defineEmits(['update:modelValue'])
const close = () => emit('update:modelValue', false)
const onKey = (e) => e.key === 'Escape' && close()

watch(() => props.modelValue, (open) => {
  if (open) window.addEventListener('keydown', onKey)
  else window.removeEventListener('keydown', onKey)
})
onBeforeUnmount(() => window.removeEventListener('keydown', onKey))
</script>

<template>
  <Teleport to="body">
    <div v-if="modelValue" class="dim" @click.self="close">
      <div class="modal" role="dialog" aria-modal="true" :aria-label="title" :style="{ width: `min(${width}, calc(100% - 32px))` }">
        <header class="modal__head">
          <h2>{{ title }}</h2>
          <button type="button" class="modal__x" aria-label="닫기" @click="close">✕</button>
        </header>
        <div class="modal__body"><slot /></div>
        <footer v-if="$slots.footer" class="modal__foot"><slot name="footer" /></footer>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.dim { position: fixed; inset: 0; background: rgba(42, 38, 32, .42); display: flex; justify-content: center; align-items: flex-start; padding-top: 90px; z-index: 50; }
.modal { background: var(--sf); border-radius: var(--r); box-shadow: 0 20px 60px rgba(42, 38, 32, .3); display: flex; flex-direction: column; max-height: calc(100vh - 140px); }
.modal__head { display: flex; justify-content: space-between; align-items: center; padding: 16px 18px 10px; }
.modal__head h2 { font-size: 18px; }
.modal__x { border: 1px solid var(--line); background: var(--sf); border-radius: var(--rs); padding: 6px 10px; cursor: pointer; }
.modal__body { overflow: auto; padding: 0 18px 12px; }
.modal__foot { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; padding: 14px 18px; border-top: 1px solid var(--line); }
</style>
