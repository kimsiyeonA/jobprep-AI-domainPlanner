<script setup>
import BaseChip from '@/components/common/BaseChip.vue'
defineProps({ events: Array })
const nodeTone = (n) => (n === 'tool' ? 'acc' : n === 'replan' ? 'warn' : 'neutral')
</script>

<template>
  <div class="table-wrap ret">
    <table>
      <thead><tr class="soft"><th class="pad">시각</th><th>노드</th><th>단계</th><th>입력</th><th>결과</th><th class="num">ms</th></tr></thead>
      <tbody>
        <tr v-for="e in events" :key="e.at" class="tr">
          <td class="pad mono">{{ e.at }}</td>
          <td><BaseChip :tone="nodeTone(e.node)">{{ e.node }}</BaseChip></td>
          <td><strong>{{ e.step }}</strong></td>
          <td class="sm mut in">{{ e.input }}</td>
          <td><BaseChip :tone="e.tone">{{ e.result }}</BaseChip></td>
          <td class="num mono">{{ e.ms != null ? e.ms.toLocaleString() : '—' }}</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.ret { background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); }
.ret table { min-width: 760px; }
.pad { padding: 8px 12px; }
.mono { font-family: monospace; font-size: 12px; }
.num { text-align: right; padding-right: 12px; }
.in { max-width: 300px; }
</style>
