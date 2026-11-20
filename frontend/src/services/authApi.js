// 로그인 (11/20) — Google 로그인 · 내 정보 · 로그아웃. 로그인 쿠키(sid)는 브라우저가 알아서 보낸다 (스크립트는 못 읽음)
import http, { call } from './http'
import mock from './mock'

const base = import.meta.env.VITE_API_BASE || '/api'

export const authApi = {
  /** 지금 로그인한 사용자 (없으면 401 AUTH_REQUIRED) */
  me: () => call(() => http.get('/auth/me', { skipAuthRedirect: true }), () => mock.me()),
  logout: () => call(() => http.post('/auth/logout'), () => mock.logout()),
  /** Google 로그인 시작 주소 — 로그인 뒤 next 화면으로 돌아온다. 캘린더 권한도 이때 함께 받는다 */
  googleLoginUrl: (next = '/') => `${base}/auth/google/start?next=${encodeURIComponent(next)}`,
}
