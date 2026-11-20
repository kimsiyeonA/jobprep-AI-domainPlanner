// 모달 열기/닫기
import { ref } from 'vue'

export function useModal(initial = false) {
  const isOpen = ref(initial)
  const open = () => (isOpen.value = true)
  const close = () => (isOpen.value = false)
  return { isOpen, open, close }
}
