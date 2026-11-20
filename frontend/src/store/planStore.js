// 지원 계획 (07 · 08 · 09). 캘린더와 간트는 같은 plans 를 다르게 그린다.
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { planApi } from '@/services'
import { overlaps } from '@/utils/date'

export const usePlanStore = defineStore('plan', () => {
  const plans = ref([])

  async function load() {
    plans.value = await planApi.list()
  }

  async function save(plan) {
    const saved = await planApi.save(plan)
    await load()
    return saved
  }

  async function remove(id) {
    await planApi.remove(id)
    plans.value = plans.value.filter((p) => p.id !== Number(id))
  }

  /** 모든 단계를 평평하게 (캘린더 표시용) */
  const allSteps = computed(() =>
    plans.value.flatMap((p) => p.steps.map((s) => ({ ...s, planId: p.id, org: p.org, deadline: p.deadline, status: p.status }))),
  )

  /** '자소서/초안' 단계끼리 기간이 겹치는 쌍 (코드 계산 — Tool 아님) */
  const conflicts = computed(() => {
    // 지원 완료 · 결과인 계획은 이미 끝났으니 겹침 경고에서 뺀다 (11/19)
    const writing = allSteps.value.filter((s) => /자소서|초안/.test(s.name) && !['지원 완료', '결과'].includes(s.status))
    const out = []
    for (let i = 0; i < writing.length; i++)
      for (let j = i + 1; j < writing.length; j++)
        if (writing[i].planId !== writing[j].planId && overlaps(writing[i].start, writing[i].end, writing[j].start, writing[j].end))
          out.push([writing[i], writing[j]])
    return out
  })

  return { plans, allSteps, conflicts, load, save, remove }
})
