<script setup>
// 헤더 오른쪽 '케이스 A · 정보통신 신입 ▾' — 지금 쓰는 검색 조건을 바꾼다
import { onMounted, ref } from 'vue'
import { storeToRefs } from 'pinia'
import { useCaseStore } from '@/store'

const store = useCaseStore()
const { cases, current } = storeToRefs(store)
const open = ref(false)

onMounted(() => store.load())

function pick(id) {
  store.select(id)
  open.value = false
}
</script>

<template>
  <div class="cs">
    <button type="button" class="cs__btn" :aria-expanded="open" aria-haspopup="listbox" @click="open = !open">
      {{ current ? current.name : '케이스 없음' }} ▾
    </button>
    <ul v-if="open" class="cs__menu" role="listbox" aria-label="조건 케이스">
      <li v-for="c in cases" :key="c.id">
        <button type="button" role="option" :aria-selected="c.id === current?.id" class="cs__opt" @click="pick(c.id)">{{ c.name }}</button>
      </li>
      <li><RouterLink to="/cases" class="cs__opt cs__manage" @click="open = false">케이스 관리</RouterLink></li>
    </ul>
  </div>
</template>

<style scoped>
.cs { position: relative; }
.cs__btn { border: 0; border-radius: 999px; padding: 5px 12px; background: var(--acs); color: var(--aci); cursor: pointer; font-size: 13px; }
.cs__menu { position: absolute; right: 0; top: calc(100% + 6px); z-index: 20; list-style: none; margin: 0; padding: 6px; min-width: 220px; background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); box-shadow: 0 10px 30px rgba(42, 38, 32, .15); }
.cs__opt { display: block; width: 100%; text-align: left; padding: 8px 10px; border: 0; background: transparent; border-radius: var(--rs); cursor: pointer; color: var(--ink); text-decoration: none; }
.cs__opt[aria-selected='true'] { background: var(--acs); color: var(--aci); font-weight: 700; }
.cs__manage { border-top: 1px solid var(--line); margin-top: 4px; color: var(--aci); }
</style>
