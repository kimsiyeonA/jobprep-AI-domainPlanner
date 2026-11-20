<script setup>
// 키워드처럼 칩으로 쌓이는 입력. Enter(또는 [추가]) 로 추가, ✕ 로 삭제
// 11/19 피드백: 입력창은 한 줄을 다 쓰고 고정, 칩은 그 아래 줄에 쌓인다 (칩이 늘어도 입력창이 줄지 않게)
import { ref } from 'vue'
const props = defineProps({ modelValue: { type: Array, default: () => [] }, placeholder: { type: String, default: '입력 후 Enter' }, label: String })
const emit = defineEmits(['update:modelValue'])
const draft = ref('')

function add() {
  const v = draft.value.trim()
  if (v && !props.modelValue.includes(v)) emit('update:modelValue', [...props.modelValue, v])
  draft.value = ''
}
const remove = (v) => emit('update:modelValue', props.modelValue.filter((x) => x !== v))
</script>

<template>
  <div class="tags">
    <div class="tags__row">
      <input v-model="draft" class="input tags__in" :placeholder="placeholder" :aria-label="label || placeholder" @keydown.enter.prevent="add" />
      <button type="button" class="tags__add" :disabled="!draft.trim()" @click="add">추가</button>
    </div>
    <div v-if="modelValue.length" class="tags__list">
      <span v-for="t in modelValue" :key="t" class="tag">
        {{ t }}
        <button type="button" class="tag__x" :aria-label="`${t} 삭제`" @click="remove(t)">✕</button>
      </span>
    </div>
  </div>
</template>

<style scoped>
.tags { display: flex; flex-direction: column; gap: 8px; }
.tags__row { display: flex; gap: 6px; }
.tags__list { display: flex; flex-wrap: wrap; gap: 6px; }
.tags__add { flex: none; padding: 0 12px; border-radius: var(--rs, 8px); border: 1px solid var(--line); background: var(--sf); cursor: pointer; font-size: 13px; }
.tags__add:disabled { opacity: .5; cursor: default; }
.tag { display: inline-flex; align-items: center; gap: 2px; padding: 2px 4px 2px 10px; border-radius: 999px; background: var(--acs); color: var(--aci); font-size: 12px; }
.tag__x { border: 0; background: transparent; color: inherit; cursor: pointer; padding: 2px 6px; }
.tags__in { flex: 1 1 auto; min-width: 0; width: 100%; padding: 6px 10px; }
</style>
