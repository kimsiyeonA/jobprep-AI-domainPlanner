// 로그인한 사용자 (11/20). 화면을 열 때 한 번 /auth/me 로 확인하고, 없으면 로그인 화면으로 보낸다
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { authApi } from '@/services'

export const useAuthStore = defineStore('auth', () => {
  const user = ref(null)
  const checked = ref(false)

  async function load(force = false) {
    if (checked.value && !force) return user.value
    try {
      user.value = await authApi.me()
    } catch {
      user.value = null
    }
    checked.value = true
    return user.value
  }

  async function logout() {
    try { await authApi.logout() } catch { /* 이미 끊긴 세션이어도 로그인 화면으로 */ }
    window.location.href = '/login'         // 새로고침 → 화면에 남은 이전 사용자 데이터를 모두 비운다
  }

  return { user, checked, load, logout }
})
