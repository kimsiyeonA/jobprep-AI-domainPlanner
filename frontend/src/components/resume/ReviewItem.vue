<script setup>
// 검토 의견 하나: 맞춤법·띄어쓰기(🔴) 또는 제안(🟡)
defineProps({ item: Object })
const emit = defineEmits(['apply', 'ignore'])
</script>

<template>
  <div class="ri" :class="item.kind === 'suggest' ? 'ri--warn' : 'ri--err'">
    <strong>{{ item.label }}</strong>
    <span v-if="item.from"> “{{ item.from }}” → <strong>“{{ item.to }}”</strong></span>
    <span v-else> {{ item.text }}</span>
    <div v-if="!item.applied && !item.ignored" class="ri__act">
      <button type="button" @click="emit('apply', item)">적용</button>
      <button type="button" @click="emit('ignore', item)">무시</button>
    </div>
    <div v-else class="sm mut">{{ item.applied ? '적용됨' : '무시함' }}</div>
  </div>
</template>

<style scoped>
.ri { border-radius: var(--rs); padding: 10px 12px; font-size: 13px; border: 1px solid; }
.ri--err { background: var(--es); color: var(--ei); border-color: #e9b8ae; }
.ri--warn { background: var(--ws); color: var(--wi); border-color: #e8c79a; }
.ri__act { display: flex; gap: 6px; margin-top: 6px; }
.ri__act button { padding: 4px 10px; border: 1px solid var(--line); background: var(--sf); border-radius: var(--rs); cursor: pointer; color: var(--ink); }
</style>
