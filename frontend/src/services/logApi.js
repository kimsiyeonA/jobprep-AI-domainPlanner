// 실행 로그 (13) · 서비스 상태 (15) · 설정 (14)
import http, { call } from './http'
import mock from './mock'

export const logApi = {
  list: () => call(() => http.get('/runs'), () => mock.listRuns()),
  get: (id) => call(() => http.get(`/runs/${id}`), () => mock.getRun(id)),
  /** F3014 실행 로그 삭제 (이벤트까지 함께) */
  remove: (id) => call(() => http.delete(`/runs/${id}`), () => mock.deleteRun(id)),
  clear: () => call(() => http.delete('/runs'), () => mock.clearRuns()),
}

export const statusApi = {
  get: () => call(() => http.get('/status'), () => mock.getStatus()),
}

export const settingsApi = {
  get: () => call(() => http.get('/settings'), () => mock.getSettings()),
  save: (s) => call(() => http.put('/settings', s), () => mock.saveSettings(s)),
  /** 연결 해제 — Google 쪽 권한을 거두고 저장된 토큰을 지운다 */
  googleDisconnect: () => call(() => http.post('/auth/google/disconnect'), () => mock.googleDisconnect()),
}
