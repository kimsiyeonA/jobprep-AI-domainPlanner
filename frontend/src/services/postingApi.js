// 공고 상세 · 질문 · 비교 · 관심 공고 (05 · 05-Q · 06 · 04-2)
import http, { call } from './http'
import mock from './mock'

export const postingApi = {
  detail: (id) => call(() => http.get(`/postings/${id}`), () => mock.getPosting(id)),
  listQa: (id) => call(() => http.get(`/postings/${id}/qa`), () => mock.listQa(id)),
  ask: (id, question) => call(() => http.post(`/postings/${id}/qa`, { question }), () => mock.ask(id, question)),
  compare: (ids) => call(() => http.post('/postings/compare', { ids }), () => mock.compare(ids)),

  /** 직접 추가 (API에 없는 공고) — 저장하면 관심 공고에 들어간다 */
  /** 링크 · PDF 를 읽어 직접 추가 양식을 채운다 (저장은 안 함). 읽는 데 시간이 걸려 60초까지 기다린다 */
  importUrl: (url) => call(() => http.post('/postings/import/url', { url }, { timeout: 60000 }), () => mock.importPosting('link', url)),
  importPdf: (filename, data) => call(() => http.post('/postings/import/pdf', { filename, data }, { timeout: 60000 }), () => mock.importPosting('pdf', filename)),
  saveManual: (form) => call(() => (form.id ? http.put(`/postings/manual/${form.id}`, form) : http.post('/postings/manual', form)), () => mock.saveManualPosting(form)),
  removeManual: (id) => call(() => http.delete(`/postings/manual/${id}`), () => mock.deleteManualPosting(id)),

  listSaved: () => call(() => http.get('/saved'), () => mock.listSaved()),
  save: (id) => call(() => http.post('/saved', { postingId: id }), () => mock.savePosting(id)),
  unsave: (id) => call(() => http.delete(`/saved/${id}`), () => mock.unsavePosting(id)),
  updateMemo: (id, memo) => call(() => http.patch(`/saved/${id}`, { memo }), () => mock.updateMemo(id, memo)),
}
