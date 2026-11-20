<script setup>
// 검토 결과를 본문 위에 표시: 맞춤법·띄어쓰기 = 빨간 물결 밑줄, 제안 = 노란 블록
// v-html 없이 문자열을 조각으로 나눠 그린다 (본문에 HTML 이 섞여도 안전)
import { computed } from 'vue'
const props = defineProps({
  text: { type: String, default: '' },
  marks: { type: Array, default: () => [] }, // [{ id, text, kind: 'fix' | 'suggest' }]
  activeId: [Number, String],
})
const emit = defineEmits(['pick'])

const segments = computed(() => {
  // 각 표시 대상의 첫 위치를 찾고, 겹치지 않게 앞에서부터 자른다
  const found = props.marks
    .filter((m) => m.text)
    .map((m) => ({ ...m, start: props.text.indexOf(m.text) }))
    .filter((m) => m.start >= 0)
    .sort((a, b) => a.start - b.start)
  const out = []
  let pos = 0
  for (const m of found) {
    if (m.start < pos) continue
    if (m.start > pos) out.push({ text: props.text.slice(pos, m.start) })
    out.push({ text: m.text, mark: m })
    pos = m.start + m.text.length
  }
  if (pos < props.text.length) out.push({ text: props.text.slice(pos) })
  return out
})
</script>

<template>
  <div class="mt serif">
    <template v-for="(s, i) in segments" :key="i">
      <button
        v-if="s.mark"
        type="button"
        class="mt__mark"
        :class="[`mt__mark--${s.mark.kind}`, { on: s.mark.id === activeId }]"
        :title="s.mark.kind === 'fix' ? '맞춤법·띄어쓰기' : '수정 제안'"
        @click="emit('pick', s.mark.id)"
      >{{ s.text }}</button>
      <span v-else>{{ s.text }}</span>
    </template>
  </div>
</template>

<style scoped>
.mt { white-space: pre-line; font-size: 16px; line-height: 2; padding: 18px 26px; min-height: 320px; }
.mt__mark { font: inherit; color: inherit; background: transparent; border: 0; padding: 0; cursor: pointer; }
.mt__mark--fix { text-decoration: underline wavy var(--ei); text-underline-offset: 4px; text-decoration-thickness: 1.5px; }
.mt__mark--suggest { background: var(--hl); border-bottom: 2px solid var(--wi); }
.mt__mark.on { outline: 2px solid var(--ac); outline-offset: 2px; border-radius: 2px; }
</style>
