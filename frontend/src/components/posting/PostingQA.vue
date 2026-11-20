<script setup>
// 05 공고 상세 아래 질문/답. 챗봇 창 없이 입력창 위에 Q/A 카드가 쌓인다.
import { computed, ref } from 'vue'
import BaseButton from '@/components/common/BaseButton.vue'
const props = defineProps({ items: { type: Array, default: () => [] }, asking: Boolean, pending: String })
const emit = defineEmits(['ask'])
const q = ref('')
const showAll = ref(false)
const VISIBLE = 2
const hidden = computed(() => Math.max(0, props.items.length - VISIBLE))
const shown = computed(() => (showAll.value ? props.items : props.items.slice(-VISIBLE)))

function submit() {
  if (!q.value.trim() || props.asking) return
  emit('ask', q.value.trim())
  q.value = ''
}
</script>

<template>
  <section class="qa" aria-label="이 공고에 대해 묻기">
    <div class="qa__head">
      <strong class="sm">이 공고 Q&amp;A {{ items.length }}</strong>
      <button v-if="hidden && !showAll" type="button" class="qa__more sm" @click="showAll = true">이전 질문 {{ hidden }}개 보기 ▾</button>
    </div>
    <div v-for="it in shown" :key="it.id" class="qa__card">
      <div class="sm mut">Q. {{ it.q }}</div>
      <div class="qa__a">{{ it.a }}</div>
      <div class="sm mut">근거 · {{ it.basis }}</div>
    </div>
    <div v-if="asking" class="qa__card" role="status">
      <div class="sm mut">Q. {{ pending }}</div>
      <div class="sm">판정표 읽기 ✓ · 기관 사업 확인 ✓ · <strong>답 작성 중…</strong></div>
    </div>
    <form class="qa__form" @submit.prevent="submit">
      <label for="qa-input" class="sr-only">질문</label>
      <input id="qa-input" v-model="q" class="input" placeholder="이 공고에 대해 묻기 — 예: 자소서에 뭘 강조하면 돼?" :disabled="asking" />
      <BaseButton type="submit" variant="dark" :loading="asking">보내기</BaseButton>
    </form>
  </section>
</template>

<style scoped>
.qa { display: flex; flex-direction: column; gap: 8px; }
.qa__head { display: flex; justify-content: space-between; align-items: center; }
.qa__more { border: 0; background: transparent; color: var(--aci); cursor: pointer; text-decoration: underline; }
.qa__card { background: var(--sf2); border-left: 3px solid var(--ac); border-radius: var(--rs); padding: 10px 12px; font-size: 13px; display: flex; flex-direction: column; gap: 4px; }
.qa__form { display: flex; gap: 8px; }
</style>
