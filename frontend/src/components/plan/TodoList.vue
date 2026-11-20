<script setup>
// 할 일 목록. 지운 할 일은 숨겼다가 '지운 할 일 보기'에서 되살릴 수 있다 (deleted 표시만 하는 소프트 삭제)
import { computed, ref } from 'vue'
const props = defineProps({ todos: { type: Array, default: () => [] }, title: String })
const emit = defineEmits(['toggle', 'add', 'remove', 'restore', 'purge'])
const draft = ref('')
const showDeleted = ref(false)
const active = computed(() => props.todos.filter((t) => !t.deleted))
const deleted = computed(() => props.todos.filter((t) => t.deleted))

function add() {
  if (!draft.value.trim()) return
  emit('add', draft.value.trim())
  draft.value = ''
}
</script>

<template>
  <section class="td">
    <h2>{{ title }}</h2>
    <div v-for="t in active" :key="t.id" class="td__row">
      <label class="td__label">
        <input type="checkbox" :checked="t.done" @change="emit('toggle', t)" />
        <span class="td__txt" :class="{ done: t.done }">{{ t.text }}</span>
      </label>
      <span class="td__tag sm">{{ t.tag }}</span>
      <button type="button" class="td__x" :aria-label="`${t.text} 삭제`" @click="emit('remove', t)">✕</button>
    </div>
    <p v-if="!active.length" class="sm mut td__empty">할 일이 없어요.</p>
    <form class="td__add" @submit.prevent="add">
      <label for="todo-new" class="sr-only">할 일 추가</label>
      <input id="todo-new" v-model="draft" class="input" placeholder="할 일 입력" />
      <button type="submit" class="td__addbtn" :disabled="!draft.trim()">추가</button>
    </form>

    <template v-if="deleted.length">
      <button type="button" class="td__toggle sm" :aria-expanded="showDeleted" @click="showDeleted = !showDeleted">
        지운 할 일 {{ deleted.length }}개 {{ showDeleted ? '숨기기 ▴' : '보기 ▾' }}
      </button>
      <div v-if="showDeleted" class="td__deleted">
        <div v-for="t in deleted" :key="t.id" class="td__row">
          <span class="td__txt mut"><s>{{ t.text }}</s></span>
          <button type="button" class="td__restore sm" @click="emit('restore', t)">되살리기</button>
          <button type="button" class="td__purge sm" @click="emit('purge', t)">삭제</button>
        </div>
      </div>
    </template>
  </section>
</template>

<style scoped>
.td { background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); padding: 14px; }
.td h2 { font-size: 15px; margin-bottom: 4px; }
.td__row { display: flex; gap: 8px; align-items: center; padding: 6px 0; border-top: 1px solid var(--line); }
.td__label { flex: 1; display: flex; gap: 8px; align-items: center; min-width: 0; }
.td__txt { flex: 1; }
.td__txt.done { text-decoration: line-through; color: var(--mut); }
.td__tag { padding: 2px 8px; border-radius: 999px; background: var(--nt); }
.td__x { border: 0; background: transparent; color: var(--mut); cursor: pointer; padding: 4px 6px; border-radius: var(--rs); }
.td__x:hover { background: var(--es); color: var(--ei); }
.td__empty { padding: 8px 0; }
.td__add { margin-top: 8px; display: flex; gap: 6px; }
.td__addbtn { flex: none; padding: 8px 14px; border: 0; border-radius: var(--rs); background: var(--ac); color: var(--onac); font-weight: 700; cursor: pointer; }
.td__addbtn:disabled { opacity: .5; cursor: not-allowed; }
.td__purge { border: 1px solid #e9b8ae; background: var(--sf); color: var(--ei); border-radius: var(--rs); padding: 4px 10px; cursor: pointer; }
.td__toggle { margin-top: 10px; border: 0; background: transparent; color: var(--aci); cursor: pointer; padding: 0; text-decoration: underline; }
.td__deleted { margin-top: 4px; }
.td__restore { border: 1px solid var(--line); background: var(--sf); border-radius: var(--rs); padding: 4px 10px; cursor: pointer; }
</style>
