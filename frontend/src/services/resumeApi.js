// 자소서 (10-1 · 10-2 · 11 · 11-2 · 12)
import http, { call } from './http'
import mock from './mock'

export const resumeApi = {
  list: () => call(() => http.get('/resumes'), () => mock.listResumes()),
  get: (id) => call(() => http.get(`/resumes/${id}`), () => mock.getResume(id)),
  create: (postingId) => call(() => http.post('/resumes', { postingId }), () => mock.createResume(postingId)),
  saveItem: (resumeId, item) =>
    call(() => (item.id ? http.put(`/resumes/${resumeId}/items/${item.id}`, item) : http.post(`/resumes/${resumeId}/items`, item)), () => mock.saveItem(resumeId, item)),
  /** review_resume: 맞춤법(🔴) + 제안(🟡) + 근거 */
  review: (resumeId, itemId) => call(() => http.post(`/resumes/${resumeId}/items/${itemId}/review`), () => mock.review(itemId)),
  /** 제출 완료 표시 / 해제 (토글). 제출 완료면 자소서 작성이 잠긴다 */
  setSubmitted: (id, submitted) => call(() => http.post(`/resumes/${id}/submit`, { submitted }), () => mock.submitResume(id, submitted)),
  /** 인재상 키워드: 공고가 원하는 키워드(우대사항·응시자격·직무기술서 원문) + 내 키워드 */
  talent: (id) => call(() => http.get(`/resumes/${id}/talent`), () => mock.getTalent(id)),
  saveMine: (id, mine) => call(() => http.put(`/resumes/${id}/talent/mine`, { mine }), () => mock.saveMine(id, mine)),
  /** extract_interview_keywords */
  interview: (id, refresh = false) => call(() => http.get(`/resumes/${id}/interview`, { params: refresh ? { refresh: true } : {}, timeout: 60000 }), () => mock.getInterview(id, refresh)),
  /** 예상 질문의 연습 완료 · 답변 메모 저장 */
  saveQuestion: (id, qid, patch) => call(() => http.put(`/resumes/${id}/interview/questions/${qid}`, patch), () => mock.saveInterviewQuestion(id, qid, patch)),
}
