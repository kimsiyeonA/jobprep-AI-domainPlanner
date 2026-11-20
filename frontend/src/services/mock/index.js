import { deepClone } from '@/utils/clone'
// 백엔드 없이 화면을 돌리기 위한 가짜 API. 실제 API와 같은 모양의 데이터를 돌려준다.
import * as db from './data'
import { ApiError } from '../http'
import { addDays, daysLeft, todayYmd } from '@/utils/date'
import { HIRE_TYPE_OPTIONS } from '@/utils/constants'

const wait = (ms = 250) => new Promise((r) => setTimeout(r, ms))
const clone = (v) => deepClone(v)
let seq = 1000
const nextId = () => ++seq

const isSaved = (id) => db.saved.some((s) => s.postingId === id)
const planOf = (id) => db.plans.find((p) => p.postingId === id)
const withFlags = (p) => ({ ...p, saved: isSaved(p.id), hasPlan: !!planOf(p.id), planId: planOf(p.id)?.id ?? null })
const textOf = (p) => `${p.title} ${p.qualification ?? ''} ${p.pref ?? ''}`
const summary = ({ verdict, institution, competencies, explanation, ...rest }) => ({
  ...rest,
  score: { met: verdict.filter((v) => v.result === 'ok' || v.result === 'relaxed').length, total: verdict.filter((v) => v.result !== 'unknown').length },
})

export default {
  // ── 케이스 ─────────────────────────
  async listCases() { await wait(); return clone(db.cases) },
  async saveCase(c) {
    await wait()
    if (c.id) {
      const i = db.cases.findIndex((x) => x.id === c.id)
      db.cases[i] = { ...c, updatedAt: '방금' }
      return clone(db.cases[i])
    }
    if (db.cases.length >= 4) throw new ApiError({ code: 'INVALID_INPUT', message: '케이스는 4개까지 저장할 수 있어요.' })
    const created = { ...c, id: nextId(), updatedAt: '방금' }
    db.cases.push(created)
    return clone(created)
  },
  async deleteCase(id) { await wait(); db.cases.splice(db.cases.findIndex((x) => x.id === id), 1) },

  // ── Agent: 공고 찾기 ───────────────
  async parseConditions(text) {
    await wait(500)
    if (!text.trim()) throw new ApiError({ code: 'INVALID_INPUT' })
    return { ncs: 'R600020', careers: ['R2010', 'R2030'], regions: text.includes('경기') ? ['서울', '경기'] : ['서울'], hireTypes: [], minDays: 7, keywords: [] }
  },
  async runSearch(conditions) {
    await wait(1200)
    const fromApi = db.postings.filter((p) => p.source !== 'manual') // 직접 추가한 공고는 검색 결과에 섞지 않는다
    // 서울·경기로 찾으면 0건 → 지역을 넓히는 재계획 1회를 흉내 낸다
    const narrow = conditions.regions?.length && !conditions.regions.includes('전국')
    const replans = narrow ? [{ step: 1, relaxed: '지역', from: conditions.regions.join('·'), to: '전국' }] : []
    // 키워드 부분일치 (코드): 공고명·응시자격·우대사항에 하나라도 들어 있으면 남긴다
    let pool = fromApi
    const kws = conditions.keywords ?? []
    if (kws.length) {
      const hit = fromApi.filter((p) => kws.some((k) => textOf(p).includes(k)))
      if (hit.length) pool = hit
      else replans.push({ step: 'final', relaxed: '키워드', from: kws.join('·'), to: '해제' }) // ④ 마지막: 재조회 없이 거르기만 푼다 (횟수에 안 셈)
    }
    const list = pool.map((p) => withFlags(summary(p)))
    return {
      runId: 'run-1602',
      conditions,
      replans,
      postings: list,
      keywordFiltered: kws.length ? fromApi.length - list.length : 0,
      total: list.length,
      passed: list.filter((p) => p.status === 'pass').length,
    }
  },

  // ── 공고 ───────────────────────────
  async getPosting(id) {
    await wait()
    const p = db.postings.find((x) => x.id === id)
    if (!p) throw new ApiError({ code: 'NO_RESULT', message: '공고를 찾을 수 없어요.' })
    return withFlags(clone(p))
  },
  async listQa(id) { await wait(150); return clone(db.postingQa[id] ?? []) },
  async ask(id, q) {
    await wait(1200)
    const item = { id: nextId(), q, a: `[이 공고 근거로 만든 답] ${q}`, basis: '판정표 · 기관 사업 · 필요 역량' }
    ;(db.postingQa[id] ??= []).push(item)
    return clone(item)
  },
  async compare(ids) {
    await wait(800)
    const list = ids.map((id) => withFlags(clone(db.postings.find((p) => p.id === id)))).filter(Boolean)
    return { postings: list, advice: '마감이 가장 가까운 공고부터 준비하고, 키워드가 가장 잘 맞는 공고를 다음으로 두는 순서를 제안하는 자리' }
  },

  // ── 관심 공고 ──────────────────────
  async listSaved() {
    await wait()
    return db.saved.map((s) => ({ ...withFlags(summary(db.postings.find((p) => p.id === s.postingId))), memo: s.memo, savedAt: s.savedAt }))
  },
  async savePosting(id) { await wait(150); if (!isSaved(id)) db.saved.push({ postingId: id, memo: '', savedAt: todayYmd() }) },
  // 직접 추가한 공고 (API에 없는 공고). 저장하면 관심 공고에 바로 들어간다
  async saveManualPosting(form) {
    await wait(300)
    if (form.importSource !== 'pdf' && !/^https?:\/\//.test(form.srcUrl || '')) throw new ApiError({ code: 'INVALID_INPUT', message: '원문 링크는 http:// 또는 https:// 로 시작해야 해요.' })
    const left = daysLeft(form.deadline)
    const V = (label, value, result) => ({ label, value, result })
    // 판정은 '입력했는지'가 아니라 지금 고른 케이스 조건과 비교한다 (실제로는 백엔드 matching.py)
    const c = db.cases.find((x) => x.id === form.caseId) ?? db.cases[0]
    const careerLabel = { R2010: '신입', R2030: '신입+경력', R2020: '경력' }
    const hireLabel = Object.fromEntries(HIRE_TYPE_OPTIONS.map((o) => [o.value, o.label]))
    const judge = (has, ok) => (!has ? 'unknown' : ok ? 'ok' : 'fail')
    const text = `${form.title} ${form.qualification ?? ''}`
    const hits = (c.keywords ?? []).filter((k) => text.includes(k))
    const posting = {
      id: form.id ?? `M-${nextId()}`, source: 'manual', org: form.org, instCode: null, title: form.title,
      region: form.region, career: form.career, hireType: form.hireType, ncs: form.ncs, deadline: form.deadline,
      status: 'pass', statusLabel: '직접 추가', qualification: form.qualification || '—', srcUrl: form.srcUrl,
      verdict: [
        V('직무', form.ncsLabel || '입력 안 함', judge(form.ncs && c.ncs, form.ncs === c.ncs)),
        V('채용 구분', form.career || '입력 안 함', judge(form.career && c.careers.length, c.careers.map((v) => careerLabel[v]).includes(form.career))),
        V('지역', form.region || '입력 안 함', judge(form.region && c.regions.length, c.regions.includes(form.region) || form.region === '전국')),
        V('고용 형태', form.hireType || '입력 안 함', judge(form.hireType && c.hireTypes.length, c.hireTypes.map((v) => hireLabel[v]).includes(form.hireType))),
        V('마감 여유', `${left}일 (케이스 ${c.minDays}일+)`, left >= c.minDays ? 'ok' : 'fail'),
        V('키워드', `${hits.length} / ${(c.keywords ?? []).length}${hits.length ? ' — ' + hits.join(' · ') : ''}`, judge((c.keywords ?? []).length, hits.length > 0)),
        V('급여', '공고 데이터에 없음', 'unknown'),
      ],
      institution: { businesses: [] }, competencies: { knowledge: [], skills: [], attitudes: [] }, explanation: '',
    }
    const i = db.postings.findIndex((p) => p.id === posting.id)
    if (i >= 0) db.postings[i] = posting
    else db.postings.push(posting)
    if (!isSaved(posting.id)) db.saved.push({ postingId: posting.id, memo: '', savedAt: todayYmd() })
    return withFlags(clone(posting))
  },
  /** 공고 가져오기 (링크 · PDF) 목업 — jobkorea 링크는 '막힘'을 흉내 낸다 */
  async importPosting(kind, src) {
    await wait(700)
    if (kind === 'link' && /jobkorea/.test(src)) throw new ApiError({ code: 'FETCH_BLOCKED', message: '이 사이트는 외부에서 읽는 걸 막아 두었어요. 링크로는 읽을 수 없어요 — [직접 쓰기]나 [PDF로 채우기]를 써 주세요.' })
    return {
      source: kind, model: true, missing: [], filledBy: { org: 'ld', title: 'ld', deadline: 'ld', region: 'model', hireType: 'model', qualification: 'model' },
      form: { org: '(주)가나다소프트', title: '2026 백엔드 개발자 신입 채용', ncs: 'R600020', career: '신입', hireType: '정규직', region: '서울', deadline: addDays(todayYmd(), 14), qualification: 'Java · Spring 개발 경험\n정보처리기사 소지자', pref: 'AWS 운영 경험', srcUrl: kind === 'link' ? src : '' },
    }
  },
  async deleteManualPosting(id) {
    await wait(200)
    db.postings.splice(db.postings.findIndex((p) => p.id === id), 1)
    const s = db.saved.findIndex((x) => x.postingId === id)
    if (s >= 0) db.saved.splice(s, 1)
  },
  async unsavePosting(id) { await wait(150); const i = db.saved.findIndex((s) => s.postingId === id); if (i >= 0) db.saved.splice(i, 1) },
  async updateMemo(id, memo) { await wait(150); const s = db.saved.find((x) => x.postingId === id); if (s) s.memo = memo },

  // ── 지원 계획 ──────────────────────
  async listPlans() { await wait(); return clone(db.plans) },
  async getPlan(id) { await wait(); return clone(db.plans.find((p) => p.id === Number(id))) },
  async draftPlan(postingId) {
    // 마감일에서 거꾸로 계산한 초안 (실제로는 백엔드 코드가 계산)
    await wait(400)
    const p = db.postings.find((x) => x.id === postingId)
    const dl = p.deadline
    const left = daysLeft(dl)
    const s = todayYmd()
    return {
      postingId, org: p.org, title: p.title, deadline: dl, status: '준비 중', memo: '',
      steps: [
        { id: nextId(), name: '공고·기관 확인', start: s, end: s, state: '예정', synced: false },
        { id: nextId(), name: '자소서 초안', start: addDays(s, 1), end: addDays(s, Math.max(1, Math.floor(left / 2))), state: '예정', synced: false },
        { id: nextId(), name: '서류 제출', start: addDays(dl, -1), end: addDays(dl, -1), state: '예정', synced: false },
      ],
    }
  },
  /**
   * Agent 일정 제안 (실제: 코드가 역산·겹침을 계산하고, Agent가 근거를 모아 조정·설명)
   * 입력: 공고 마감일 · 자소서 문항 수 · 다른 계획 일정 · Google 일정
   */
  async suggestSchedule({ postingId, planId }) {
    await wait(1100)
    const p = db.postings.find((x) => x.id === postingId)
    const dl = p.deadline
    const today = todayYmd()
    const resume = db.resumes.find((r) => r.postingId === postingId)
    const n = resume?.items.length ?? 3
    const reasons = []
    const submit = addDays(dl, -1)
    reasons.push(`마감 ${dl.slice(5).replace('-', '/')} 하루 전(${submit.slice(5).replace('-', '/')})에 제출 — 마감 당일 접수 몰림·오류를 피해요.`)
    const reviewEnd = addDays(dl, -2)
    const reviewStart = addDays(dl, -3)
    reasons.push('제출 전 2일은 맞춤법·제안 반영과 최종 확인에 써요.')
    const draftEnd = addDays(dl, -4)
    let draftStart = addDays(draftEnd, -(n + 1))
    if (draftStart < today) { draftStart = today; reasons.push('남은 기간이 짧아 오늘부터 초안을 시작해요.') }
    else reasons.push(`문항 ${n}개 → 초안에 ${n + 1}일 (문항당 하루 + 여유 하루).`)
    // 다른 계획의 자소서 기간과 겹치는지 (코드 계산)
    const others = db.plans.filter((x) => x.id !== Number(planId)).flatMap((x) => x.steps.filter((s) => /자소서|초안/.test(s.name)).map((s) => ({ ...s, org: x.org })))
    const clash = others.find((s) => s.start <= draftEnd && draftStart <= s.end)
    if (clash) reasons.push(`${clash.org} 자소서(${clash.start.slice(5).replace('-', '/')}~${clash.end.slice(5).replace('-', '/')})와 겹쳐요. 마감이 먼저인 쪽을 오전, 다른 쪽을 오후로 나누는 걸 권해요.`)
    const g = db.googleEvents.filter((e) => e.date >= draftStart && e.date <= submit)
    if (g.length) reasons.push(`Google 일정 ${g.map((e) => `${e.date.slice(5).replace('-', '/')} ${e.title}`).join(', ')} — 그날은 분량을 줄였어요.`)
    return {
      steps: [
        { id: nextId(), name: '공고·기관 확인', start: draftStart, end: draftStart, state: '예정', synced: false },
        { id: nextId(), name: '자소서 초안', start: draftStart, end: draftEnd, state: '예정', synced: false },
        { id: nextId(), name: '맞춤법·제안 반영', start: reviewStart, end: reviewEnd, state: '예정', synced: false },
        { id: nextId(), name: '서류 제출', start: submit, end: submit, state: '예정', synced: false },
      ],
      reasons,
    }
  },
  async savePlan(plan) {
    await wait()
    if (plan.id) {
      const i = db.plans.findIndex((p) => p.id === plan.id)
      db.plans[i] = clone(plan)
    } else {
      plan = { ...plan, id: nextId() }
      db.plans.push(clone(plan))
      if (!isSaved(plan.postingId)) db.saved.push({ postingId: plan.postingId, memo: '', savedAt: todayYmd() }) // 규칙: 계획 → 관심 자동 저장
    }
    return clone(plan)
  },
  async deletePlan(id) { await wait(); db.plans.splice(db.plans.findIndex((p) => p.id === Number(id)), 1) },
  async syncPlan(id) {
    await wait(600)
    const p = db.plans.find((x) => x.id === Number(id))
    p.steps.forEach((s) => (s.synced = true))
    return clone(p)
  },
  async listGoogleEvents() { await wait(150); return clone(db.googleEvents) },

  // ── 할 일 ──────────────────────────
  async listTodos(date) { await wait(150); return clone(db.todos.filter((t) => !date || t.date === date)) },
  async deleteTodo(id) { await wait(100); db.todos.splice(db.todos.findIndex((x) => x.id === id), 1) },
  async saveTodo(t) {
    await wait(100)
    if (t.id) { Object.assign(db.todos.find((x) => x.id === t.id), t); return clone(t) }
    const created = { ...t, id: nextId() }; db.todos.push(created); return clone(created)
  },

  // ── 자소서 ─────────────────────────
  async listResumes() { await wait(); return clone(db.resumes) },
  async getResume(id) { await wait(); return clone(db.resumes.find((r) => r.id === Number(id))) },
  async createResume(postingId) {
    await wait()
    const p = db.postings.find((x) => x.id === postingId)
    const r = { id: nextId(), postingId, org: p.org, title: p.title, deadline: p.deadline, status: 'empty', updatedAt: '방금', items: [{ id: nextId(), no: 1, title: '지원동기', limit: 800, body: '', state: 'empty', version: 0 }] }
    db.resumes.push(r)
    return clone(r)
  },
  async saveItem(resumeId, item) {
    await wait(200)
    const r = db.resumes.find((x) => x.id === Number(resumeId))
    const i = r.items.findIndex((x) => x.id === item.id)
    if (i >= 0) r.items[i] = clone(item); else r.items.push({ ...clone(item), id: nextId() })
    r.updatedAt = '방금'
    return clone(r)
  },
  async review(itemId) {
    await wait(1500)
    return clone(db.reviews[itemId] ?? { items: [], keywords: [] })
  },
  async submitResume(id, submitted = true) {
    await wait()
    const r = db.resumes.find((x) => x.id === Number(id))
    r.status = submitted ? 'submitted' : 'writing'
    const plan = planOf(r.postingId)
    plan?.steps.filter((s) => s.name.includes('제출')).forEach((s) => (s.state = submitted ? '완료' : '예정'))
    return clone(r)
  },
  async getTalent(resumeId) {
    await wait(300)
    const r = db.resumes.find((x) => x.id === Number(resumeId))
    return clone(db.talent[r.postingId] ?? { wanted: [], mine: [] })
  },
  async saveMine(resumeId, mine) {
    await wait(150)
    const r = db.resumes.find((x) => x.id === Number(resumeId))
    ;(db.talent[r.postingId] ??= { wanted: [], mine: [] }).mine = mine
  },
  async getInterview(resumeId, refresh = false) {
    await wait(refresh ? 900 : 250)
    const d = db.interviews[resumeId] ?? { keywords: [], questions: [] }
    if (refresh) { d.keywords = [...d.keywords.slice(1), ...d.keywords.slice(0, 1)]; d.refreshedAt = todayYmd() }   // 목업: 순서만 바꿔 흉내
    return clone(d)
  },
  async saveInterviewQuestion(resumeId, qid, patch) {
    await wait(100)
    const q = (db.interviews[resumeId]?.questions ?? []).find((x) => x.id === qid)
    if (q) Object.assign(q, patch)
    return clone(q)
  },

  // ── 실행 로그 / 상태 / 설정 ────────
  async listRuns() { await wait(); return clone(db.runs.map(({ events, ...r }) => r)) },
  async getRun(id) { await wait(150); return clone(db.runs.find((r) => r.id === id) ?? null) },
  async deleteRun(id) { await wait(150); db.runs.splice(db.runs.findIndex((r) => r.id === id), 1) },
  async clearRuns() { await wait(200); db.runs.splice(0) },
  async getStatus() { await wait(); return clone(db.status) },
  async me() { await wait(50); return { id: 'mock', email: 'demo@example.com', name: '데모 사용자', picture: '', dev: true, calendar: true, googleConfigured: true } },
  async logout() { await wait(50); return { loggedOut: true } },
  async googleDisconnect() { await wait(150); db.settings.google = { ...db.settings.google, connected: false, account: '' }; return { connected: false } },
  async getSettings() { await wait(150); return clone(db.settings) },
  async saveSettings(s) { await wait(150); db.settings.google = { ...db.settings.google, ...s.google }; return clone(db.settings) },
}
