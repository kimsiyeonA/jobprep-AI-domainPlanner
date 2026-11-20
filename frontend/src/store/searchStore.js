import { deepClone } from '@/utils/clone'
// 공고 찾기 실행 결과. 마지막 조건을 기억해서(Memory) 04-1 에서 바뀐 조건만 다시 찾는다.
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { agentApi } from '@/services'

export const emptyConditions = () => ({ ncs: 'R600020', careers: ['R2010'], regions: [], hireTypes: [], minDays: 7, salary: null, keywords: [] })

export const useSearchStore = defineStore('search', () => {
  const conditions = ref(emptyConditions())
  const result = ref(null) // { runId, conditions, replans, postings, total, passed }
  const running = ref(false)
  const error = ref(null)

  const postings = computed(() => result.value?.postings ?? [])

  /** relax: 0건 팝업에서 넓히기로 고른 조건, relaxRegions: 지역을 넓힐 때 더할 지역, relaxMinDays: 마감 여유 목표
   *  (이번 한 번만 · 조건에는 남기지 않음 → Agent 가 원래 조건에서 재계획하고 실행 로그에 남긴다) */
  async function run(next = conditions.value, relax = [], relaxRegions = [], relaxMinDays = null) {
    conditions.value = deepClone(next)
    running.value = true
    error.value = null
    try {
      result.value = await agentApi.search(relax.length ? { ...conditions.value, relax, relaxRegions, relaxMinDays } : conditions.value)
    } catch (e) {
      error.value = e
    } finally {
      running.value = false
    }
  }

  /** 관심 저장 토글을 결과 목록에도 반영 */
  function markSaved(id, saved) {
    const p = postings.value.find((x) => x.id === id)
    if (p) p.saved = saved
  }

  return { conditions, result, running, error, postings, run, markSaved }
})
