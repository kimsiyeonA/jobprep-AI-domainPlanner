// Agent 실행 (03 · 04-1) — LangGraph: 조회 → 판정 → (0건이면 재계획 ≤3) → 응답
import http, { call } from './http'
import mock from './mock'

export const agentApi = {
  /** 문장 → 조건 (선택 기능) */
  parseConditions: (text) => call(() => http.post('/agent/parse-conditions', { text }), () => mock.parseConditions(text)),
  /** 조건으로 공고 찾기. 응답: { runId, conditions, replans[], postings[], total, passed } */
  search: (conditions) => call(() => http.post('/agent/search', conditions), () => mock.runSearch(conditions)),
}
