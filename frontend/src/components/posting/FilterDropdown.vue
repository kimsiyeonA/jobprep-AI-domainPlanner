<script setup>
import { deepClone } from '@/utils/clone'
// 필터 버튼 하나: 누르면 체크박스 목록이 열리고 [적용]으로 반영
import { ref, watch } from 'vue'
const props = defineProps({
  label: String,
  options: Array, // [{value,label}] | ['문자열']
  modelValue: [Array, Number, String],
  single: Boolean,
  summary: String,
  warn: Boolean,
})
const emit = defineEmits(['update:modelValue'])
const open = ref(false)
const draft = ref(null)
const norm = (o) => (typeof o === 'object' ? o : { value: o, label: o })

watch(open, (v) => v && (draft.value = deepClone(props.modelValue)))

function toggle(v) {
  if (props.single) draft.value = v
  else draft.value = draft.value.includes(v) ? draft.value.filter((x) => x !== v) : [...draft.value, v]
}
function apply() {
  emit('update:modelValue', draft.value)
  open.value = false
}
</script>

<template>
  <div class="fd">
    <button type="button" class="fd__btn" :class="{ 'fd__btn--open': open, 'fd__btn--warn': warn }" aria-haspopup="true" :aria-expanded="open" @click="open = !open">
      <span class="sm fd__lab">{{ label }}</span> <strong>{{ summary }}</strong> ▾
    </button>
    <div v-if="open" class="fd__pop" role="dialog" :aria-label="`${label} 선택`">
      <div class="fd__grid">
        <label v-for="o in options.map(norm)" :key="o.value" class="fd__opt">
          <input :type="single ? 'radio' : 'checkbox'" :checked="single ? draft === o.value : draft.includes(o.value)" @change="toggle(o.value)" />
          {{ o.label }}
        </label>
      </div>
      <div class="fd__foot">
        <button type="button" class="fd__small" @click="open = false">취소</button>
        <button type="button" class="fd__small fd__small--p" @click="apply">적용</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.fd { position: relative; }
.fd__btn { padding: 8px 12px; border: 1px solid var(--line); border-radius: var(--rs); background: var(--sf); cursor: pointer; }
.fd__lab { color: var(--mut); }
.fd__btn--open { border-color: var(--ac); background: var(--acs); color: var(--aci); }
.fd__btn--warn { border-color: #e8c79a; background: var(--ws); color: var(--wi); }
.fd__pop { position: absolute; left: 0; top: calc(100% + 6px); z-index: 20; width: 300px; padding: 12px; background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); box-shadow: 0 10px 30px rgba(42, 38, 32, .15); }
.fd__grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 0 4px; font-size: 13px; }
.fd__opt { display: flex; gap: 6px; align-items: center; padding: 5px 4px; }
.fd__foot { display: flex; justify-content: flex-end; gap: 6px; margin-top: 8px; padding-top: 8px; border-top: 1px solid var(--line); }
.fd__small { padding: 6px 10px; border: 1px solid var(--line); border-radius: var(--rs); background: var(--sf); cursor: pointer; }
.fd__small--p { background: var(--ac); border-color: var(--ac); color: var(--onac); font-weight: 700; }
</style>
