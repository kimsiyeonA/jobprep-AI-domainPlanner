// 지원 계획 CRUD · 캘린더 · 할 일 (07 · 08 · 09)
import http, { call } from './http'
import mock from './mock'

export const planApi = {
  list: () => call(() => http.get('/plans'), () => mock.listPlans()),
  get: (id) => call(() => http.get(`/plans/${id}`), () => mock.getPlan(id)),
  /** 마감일에서 거꾸로 계산한 초안 (저장 전) */
  draft: (postingId) => call(() => http.post('/plans/draft', { postingId }), () => mock.draftPlan(postingId)),
  /** Agent 일정 제안: 마감일 기준으로 자소서 시작·마감을 거꾸로 잡고 이유를 붙인다 */
  suggest: (postingId, planId) => call(() => http.post('/plans/suggest', { postingId, planId }), () => mock.suggestSchedule({ postingId, planId })),
  save: (plan) => call(() => (plan.id ? http.put(`/plans/${plan.id}`, plan) : http.post('/plans', plan)), () => mock.savePlan(plan)),
  remove: (id) => call(() => http.delete(`/plans/${id}`), () => mock.deletePlan(id)),
  /** register_schedule → Google 캘린더 */
  syncCalendar: (id) => call(() => http.post(`/plans/${id}/calendar-sync`), () => mock.syncPlan(id)),
  icsUrl: (id) => `${import.meta.env.VITE_API_BASE || '/api'}/plans/${id}/ics`,
}

export const calendarApi = {
  /** list_schedule ← Google */
  googleEvents: (month) => call(() => http.get('/calendar/google-events', { params: { month } }), () => mock.listGoogleEvents()),
}

export const todoApi = {
  list: (date) => call(() => http.get('/todos', { params: { date } }), () => mock.listTodos(date)),
  save: (t) => call(() => (t.id ? http.patch(`/todos/${t.id}`, t) : http.post('/todos', t)), () => mock.saveTodo(t)),
  /** 완전 삭제 (지운 할 일 목록에서) — 보통 삭제는 save({...t, deleted:true}) */
  remove: (id) => call(() => http.delete(`/todos/${id}`), () => mock.deleteTodo(id)),
}
