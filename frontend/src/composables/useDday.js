// 마감 표시
import { computed, unref } from 'vue'
import { ddayLabel, daysLeft } from '@/utils/date'

export function useDday(deadlineRef) {
  const label = computed(() => ddayLabel(unref(deadlineRef)))
  const left = computed(() => daysLeft(unref(deadlineRef)))
  const urgent = computed(() => left.value !== null && left.value <= 7)
  return { label, left, urgent }
}
