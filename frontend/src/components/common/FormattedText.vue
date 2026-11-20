<script setup>
// 붙여서 온 원문을 줄로 나눠 보여 준다 (글자는 그대로). 길면 앞부분만 보이고 [전체 보기]
import { computed, ref } from 'vue'
import { formatLines } from '@/utils/formatText'

const props = defineProps({ text: String, max: { type: Number, default: 0 } })
const lines = computed(() => formatLines(props.text))
const all = ref(false)
const shown = computed(() => (props.max && !all.value ? lines.value.slice(0, props.max) : lines.value))
</script>

<template>
  <div class="ft">
    <p v-for="(l, i) in shown" :key="i" :class="`ft__${l.kind}`">{{ l.text }}</p>
    <p v-if="!lines.length" class="mut">—</p>
    <button v-if="max && lines.length > max" type="button" class="ft__more sm" @click="all = !all">
      {{ all ? '접기' : `전체 보기 (${lines.length - max}줄 더)` }}
    </button>
  </div>
</template>

<style scoped>
.ft { display: flex; flex-direction: column; gap: 2px; line-height: 1.6; }
.ft p { margin: 0; }
.ft__head { font-weight: 700; color: var(--ink); margin-top: 6px !important; }
.ft__head:first-child { margin-top: 0 !important; }
.ft__num { padding-left: 10px; }
.ft__item { padding-left: 20px; }
.ft__note { padding-left: 20px; font-size: .92em; color: var(--mut, #777); }
.ft__more { align-self: flex-start; border: 0; background: none; color: var(--aci); cursor: pointer; padding: 4px 0; }
</style>
