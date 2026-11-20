// 로딩·에러 상태를 함께 다루는 공통 로직
import { ref } from 'vue'

export function useAsync(fn, { immediate = false } = {}) {
  const data = ref(null)
  const loading = ref(false)
  const error = ref(null)

  async function run(...args) {
    loading.value = true
    error.value = null
    try {
      data.value = await fn(...args)
      return data.value
    } catch (e) {
      error.value = e
      return null
    } finally {
      loading.value = false
    }
  }

  if (immediate) run()
  return { data, loading, error, run }
}
