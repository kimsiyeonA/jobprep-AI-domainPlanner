// 조건 케이스: 헤더의 '케이스 ▾', 02 화면, 03 화면이 함께 쓴다
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { caseApi } from '@/services'

export const useCaseStore = defineStore('case', () => {
  const cases = ref([])
  const currentId = ref(null)
  const loaded = ref(false)

  const current = computed(() => cases.value.find((c) => c.id === currentId.value) ?? null)

  async function load(force = false) {
    if (loaded.value && !force) return
    cases.value = await caseApi.list()
    loaded.value = true
    if (!currentId.value && cases.value.length) currentId.value = cases.value[0].id
  }

  function select(id) {
    currentId.value = id
  }

  async function save(c) {
    const saved = await caseApi.save(c)
    const i = cases.value.findIndex((x) => x.id === saved.id)
    if (i >= 0) cases.value[i] = saved
    else cases.value.push(saved)
    return saved
  }

  async function remove(id) {
    await caseApi.remove(id)
    cases.value = cases.value.filter((c) => c.id !== id)
    if (currentId.value === id) currentId.value = cases.value[0]?.id ?? null
  }

  return { cases, currentId, current, load, select, save, remove }
})
