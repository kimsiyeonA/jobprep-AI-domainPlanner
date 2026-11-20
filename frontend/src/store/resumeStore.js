// 자소서 (10-1 ~ 12)
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { resumeApi } from '@/services'

export const useResumeStore = defineStore('resume', () => {
  const list = ref([])
  const current = ref(null)

  const doneCount = computed(() => current.value?.items.filter((i) => i.state === 'done').length ?? 0)
  const allDone = computed(() => !!current.value && doneCount.value === current.value.items.length)
  /** 제출 완료면 자소서 작성 잠금 */
  const locked = computed(() => current.value?.status === 'submitted')

  async function loadList() {
    list.value = await resumeApi.list()
  }

  async function open(id) {
    if (current.value?.id !== Number(id)) current.value = await resumeApi.get(id)
    return current.value
  }

  async function saveItem(item) {
    current.value = await resumeApi.saveItem(current.value.id, item)
  }

  async function toggleSubmit() {
    current.value = await resumeApi.setSubmitted(current.value.id, !locked.value)
    const i = list.value.findIndex((r) => r.id === current.value.id)
    if (i >= 0) list.value[i] = current.value
  }

  return { list, current, doneCount, allDone, locked, loadList, open, saveItem, toggleSubmit }
})
