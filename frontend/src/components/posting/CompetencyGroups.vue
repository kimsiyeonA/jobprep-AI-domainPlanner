<script setup>
// 직무 역량을 지식 · 기술 · 태도로 나눠 보여 준다. 묶음마다 앞 몇 개만, 나머지는 [더보기]
// 공공누리 제4유형(출처표시·변경금지): 문구는 고치거나 요약하지 않고 그대로
import { computed, ref } from 'vue'

const props = defineProps({ competencies: Object, max: { type: Number, default: 5 } })
const groups = computed(() => [
  { key: 'knowledge', label: '지식', items: props.competencies?.knowledge ?? [] },
  { key: 'skills', label: '기술', items: props.competencies?.skills ?? [] },
  { key: 'attitudes', label: '태도', items: props.competencies?.attitudes ?? [] },
].filter((g) => g.items.length))
const open = ref({})
const shown = (g) => (open.value[g.key] ? g.items : g.items.slice(0, props.max))
</script>

<template>
  <div class="cg">
    <p v-if="!groups.length" :class="competencies?.failed ? 'cg__fail sm' : 'mut'" :role="competencies?.failed ? 'status' : undefined">{{ competencies?.note || '—' }}</p>
    <div v-for="g in groups" :key="g.key" class="cg__g">
      <span class="cg__lab">{{ g.label }} <span class="mut">{{ g.items.length }}</span></span>
      <ul class="cg__list">
        <li v-for="k in shown(g)" :key="k">{{ k }}</li>
      </ul>
      <button v-if="g.items.length > max" type="button" class="cg__more sm" @click="open[g.key] = !open[g.key]">
        {{ open[g.key] ? '접기' : `더보기 (${g.items.length - max}개)` }}
      </button>
    </div>
  </div>
</template>

<style scoped>
.cg { display: flex; flex-direction: column; gap: 10px; }
.cg__lab { font-weight: 700; font-size: 12px; color: var(--aci); }
.cg__list { margin: 4px 0 0; padding-left: 18px; display: flex; flex-direction: column; gap: 2px; line-height: 1.5; }
.cg__fail { color: var(--wi); background: var(--ws); padding: 6px 10px; border-radius: var(--rs); }
.cg__more { border: 0; background: none; color: var(--aci); cursor: pointer; padding: 2px 0; }
</style>
