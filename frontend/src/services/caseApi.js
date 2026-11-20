// 조건 케이스 (02) — cases 테이블
import http, { call } from './http'
import mock from './mock'

export const caseApi = {
  list: () => call(() => http.get('/cases'), () => mock.listCases()),
  save: (c) => call(() => (c.id ? http.put(`/cases/${c.id}`, c) : http.post('/cases', c)), () => mock.saveCase(c)),
  remove: (id) => call(() => http.delete(`/cases/${id}`), () => mock.deleteCase(id)),
}
