<script setup>
import { ref } from 'vue'
import BaseChip from '@/components/common/BaseChip.vue'
const props = defineProps({ question: Object })
const emit = defineEmits(['toggle-done', 'memo'])
const editing = ref(false)
const memo = ref(props.question.memo ?? '')
</script>

<template>
  <article class="iq">
    <div class="iq__top"><BaseChip tone="acc">예상 질문</BaseChip><BaseChip v-if="question.done" tone="ok">연습 완료</BaseChip></div>
    <h3>{{ question.q }}</h3>
    <p class="sm mut">근거 · {{ question.hint }}</p>
    <textarea v-if="editing" v-model="memo" class="input" rows="3" aria-label="답변 메모" @blur="emit('memo', memo)" />
    <div class="iq__act">
      <button type="button" @click="editing = !editing">{{ editing ? '메모 닫기' : '답변 메모' }}</button>
      <button type="button" @click="emit('toggle-done', question)">{{ question.done ? '다시 연습' : '연습 완료' }}</button>
    </div>
  </article>
</template>

<style scoped>
.iq { background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); padding: 16px; display: flex; flex-direction: column; gap: 8px; }
.iq h3 { font-size: 16px; }
.iq__top { display: flex; justify-content: space-between; }
.iq__act { display: flex; gap: 6px; margin-top: auto; }
.iq__act button { padding: 8px 12px; border: 1px solid var(--line); background: var(--sf); border-radius: var(--rs); cursor: pointer; }
</style>
