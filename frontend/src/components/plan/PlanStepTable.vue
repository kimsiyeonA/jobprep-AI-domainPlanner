<script setup>
// 07 단계 표: 추가·삭제·수정 (CRUD 의 U 를 이 화면에서)
const steps = defineModel({ type: Array, required: true })
const STATES = ['예정', '진행 중', '완료']
let tmp = -1
const add = () => steps.value.push({ id: tmp--, name: '', start: '', end: '', state: '예정', synced: false })
const remove = (id) => (steps.value = steps.value.filter((s) => s.id !== id))
</script>

<template>
  <div class="table-wrap">
    <table class="pst">
      <thead><tr><th>단계</th><th>시작</th><th>끝</th><th>상태</th><th class="c">캘린더</th><th /></tr></thead>
      <tbody>
        <tr v-for="s in steps" :key="s.id" class="tr">
          <td><input v-model="s.name" class="input" aria-label="단계 이름" /></td>
          <td><input v-model="s.start" type="date" class="input" aria-label="시작일" /></td>
          <td><input v-model="s.end" type="date" class="input" aria-label="종료일" /></td>
          <td><select v-model="s.state" class="input" aria-label="상태"><option v-for="o in STATES" :key="o">{{ o }}</option></select></td>
          <td class="c"><span class="sync" :class="{ on: s.synced }" :title="s.synced ? 'Google 캘린더에 등록됨' : '미등록'">{{ s.synced ? 'G ✓' : '—' }}</span></td>
          <td><button type="button" class="x" :aria-label="`${s.name || '단계'} 삭제`" @click="remove(s.id)">✕</button></td>
        </tr>
      </tbody>
    </table>
    <button type="button" class="add" @click="add">+ 단계 추가</button>
  </div>
</template>

<style scoped>
.pst { min-width: 640px; }
.pst th, .pst td { padding: 6px; }
.c { text-align: center; }
.sync { font-size: 12px; padding: 3px 8px; border-radius: 999px; background: var(--nt); }
.sync.on { background: var(--oks); color: var(--oki); }
.x, .add { border: 1px solid var(--line); background: var(--sf); border-radius: var(--rs); padding: 8px 12px; cursor: pointer; }
.add { margin-top: 8px; border-style: dashed; }
</style>
