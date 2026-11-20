// 관심 공고 (04-2). 저장/해제는 검색 결과·상세·비교에서도 쓴다.
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { postingApi } from '@/services'
import { useSearchStore } from './searchStore'

export const useSavedStore = defineStore('saved', () => {
  const items = ref([])
  const compareIds = ref([])

  async function load() {
    items.value = await postingApi.listSaved()
  }

  async function toggle(id, nowSaved) {
    if (nowSaved) await postingApi.unsave(id)
    else await postingApi.save(id)
    useSearchStore().markSaved(id, !nowSaved)
    await load()
    return !nowSaved
  }

  async function updateMemo(id, memo) {
    await postingApi.updateMemo(id, memo)
    const it = items.value.find((x) => x.id === id)
    if (it) it.memo = memo
  }

  function toggleCompare(id) {
    compareIds.value = compareIds.value.includes(id) ? compareIds.value.filter((x) => x !== id) : [...compareIds.value, id]
  }

  return { items, compareIds, load, toggle, updateMemo, toggleCompare }
})
