// Agent 실행 중 단계 표시. 실제로는 백엔드 이벤트(SSE)로 받을 수 있고, 지금은 시간에 맞춰 흉내 낸다.
import { onBeforeUnmount, ref, watch } from 'vue'

const STEPS = ['조건 확인', '공고 조회', '판정', '응답']

export function useAgentSteps(runningRef) {
  const steps = ref(STEPS.map((label) => ({ label, state: 'todo' })))
  let timer = null

  function reset() {
    steps.value = STEPS.map((label) => ({ label, state: 'todo' }))
  }

  watch(runningRef, (running) => {
    clearInterval(timer)
    if (!running) {
      steps.value.forEach((s) => (s.state = 'done'))
      return
    }
    reset()
    let i = 0
    steps.value[0].state = 'doing'
    timer = setInterval(() => {
      if (i < steps.value.length - 1) {
        steps.value[i].state = 'done'
        steps.value[++i].state = 'doing'
      }
    }, 350)
  })

  onBeforeUnmount(() => clearInterval(timer))
  return { steps }
}
