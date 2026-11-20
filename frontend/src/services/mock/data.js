// 목업 데이터. 11/18 실제 API 조회 결과를 바탕으로 만든 예시 (백엔드 붙이면 쓰지 않음)

export const cases = [
  { id: 1, name: 'A · 정보통신 신입', ncs: 'R600020', careers: ['R2010', 'R2030'], regions: ['서울', '경기'], hireTypes: [], minDays: 7, salary: 3000, keywords: ['전산', '정보보호', '웹'], skills: ['Python', 'SQL', '정보처리기사'], education: '전문학사', updatedAt: '2026-11-18 16:02' },
  { id: 2, name: 'B · 전산 정규직', ncs: 'R600020', careers: ['R2010', 'R2030'], regions: ['서울'], hireTypes: ['R1010'], minDays: 7, salary: null, keywords: ['전산'], skills: ['Java'], education: '학사', updatedAt: '2026-11-17 21:05' },
  { id: 3, name: 'C · 청년인턴', ncs: '', careers: ['R2010'], regions: ['경기'], hireTypes: ['R1060'], minDays: 3, salary: null, keywords: [], skills: [], education: '전문학사', updatedAt: '2026-11-16 10:00' },
]

const V = (label, value, result) => ({ label, value, result })

export const postings = [
  {
    id: 'P2026-16', org: '한국청소년정책연구원', instCode: 'C0001', title: '[채용공고 2026-16호] 휴직 대체인력 채용 공고',
    region: '세종', career: '신입', hireType: '비정규직', deadline: '2026-12-02', status: 'pass', statusLabel: '통과',
    qualification: '행정원 · 전산(IT)·정보보호 관련 전문학사 이상, 또는 정보보안(산업)기사 등 자격 소지', pref: '정보보안 관련 자격 소지자 우대 · 공공기관 근무 경험자 우대',
    srcUrl: 'https://job.alio.go.kr',
    verdict: [V('직무', '정보통신', 'ok'), V('채용 구분', '신입', 'ok'), V('마감 여유', '14일 ≥ 7일', 'ok'), V('지역', '세종', 'relaxed'), V('키워드', '2 / 3 — 전산 · 정보보호', 'ok'), V('역량', '2 / 5', 'ok'), V('급여', '공고 데이터에 없음', 'unknown')],
    institution: { businesses: ['[사업정보 조회 결과 — 사업명 목록]'] },
    competencies: { knowledge: ['[지식]'], skills: ['[기술]'], attitudes: ['[태도]'] },
    explanation: '판정표를 바탕으로 부족한 점과 준비 방향을 정리하는 자리 (LLM)',
  },
  {
    id: 'KDN-ULSAN', org: '한전KDN', instCode: 'C0002', title: '울산지사 배전분야 일용원 모집',
    region: '울산', career: '신입+경력', hireType: '비정규직', deadline: '2026-12-01', status: 'mismatch', statusLabel: '키워드 불일치',
    qualification: '배전 관련 업무 보조', pref: '전기·전산 관련 자격 소지자 우대', srcUrl: '없음',
    verdict: [V('직무', '정보통신', 'ok'), V('채용 구분', '신입+경력', 'ok'), V('마감 여유', '13일', 'ok'), V('지역', '울산', 'relaxed'), V('키워드', '0 / 3', 'fail'), V('급여', '공고 데이터에 없음', 'unknown')],
    institution: { businesses: [], baseYear: '2021' }, competencies: { knowledge: [], skills: [], attitudes: [] }, explanation: '',
  },
  {
    id: 'KISED-3', org: '창업진흥원', instCode: 'C0003', title: '2026년 제3차 전문계약직', region: '서울 외', career: '경력', hireType: '비정규직',
    deadline: '2026-12-01', status: 'excluded', statusLabel: '제외 · 경력', qualification: '경력 3년 이상', pref: '창업지원 사업 경력 우대', srcUrl: 'https://job.alio.go.kr',
    verdict: [V('채용 구분', '경력', 'fail')], institution: { businesses: [], baseYear: '2021' }, competencies: { knowledge: [], skills: [], attitudes: [] }, explanation: '',
  },
  {
    id: 'POST-INTERN', org: '(재)우체국물류지원단', instCode: 'C0004', title: '2027년도 1분기 정기채용 (체험형 청년인턴)', region: '전국', career: '신입', hireType: '청년인턴',
    deadline: '2026-12-01', status: 'pass', statusLabel: '통과', qualification: '학력·경력 제한 없음', pref: '물류·유통 관련 전공자 우대', srcUrl: 'https://job.alio.go.kr',
    verdict: [V('직무', '사무', 'ok'), V('채용 구분', '신입', 'ok'), V('마감 여유', '13일', 'ok'), V('지역', '전국', 'ok'), V('키워드', '1 / 3', 'ok'), V('급여', '공고 데이터에 없음', 'unknown')],
    institution: { businesses: ['우편물류 지원'], baseYear: '2021' }, competencies: { knowledge: [], skills: [], attitudes: [] }, explanation: '',
  },
  {
    id: 'COMWEL-INTERN', org: '근로복지공단', instCode: 'B490001', title: '[경기요양병원] 하반기 청년(체험형)인턴', region: '경기', career: '신입', hireType: '청년인턴',
    deadline: '2026-11-25', status: 'pass', statusLabel: '통과', qualification: '사무원: 학력 및 경력 제한 없음 · 원서접수 마감일 기준 15세 이상 34세 이하', pref: 'OA·전산 활용 능력 우수자 우대 · 의료기관 행정 경험 우대', srcUrl: 'https://job.alio.go.kr',
    verdict: [V('직무', '사무', 'ok'), V('채용 구분', '신입', 'ok'), V('마감 여유', '7일', 'ok'), V('지역', '경기', 'ok'), V('키워드', '1 / 3', 'ok'), V('급여', '공고 데이터에 없음', 'unknown')],
    institution: { businesses: ['일자리안정자금 지원사업', '산업보건사업', '재활사업', '의료사업', '근로자신용보증지원사업'], baseYear: '2021' },
    competencies: { knowledge: ['[사무 지식]'], skills: ['[문서 작성]'], attitudes: ['[친절]'] }, explanation: '',
  },
]

export const saved = [
  { postingId: 'COMWEL-INTERN', memo: '요양병원 행정 — 재활사업 연결해서 쓰기', savedAt: '2026-11-16' },
  { postingId: 'P2026-16', memo: '정보보호 자격 강조', savedAt: '2026-11-18' },
  { postingId: 'POST-INTERN', memo: '', savedAt: '2026-11-17' },
]

export const postingQa = {
  'P2026-16': [
    { id: 1, q: '자소서에 뭘 강조하면 돼?', a: '응시자격의 ‘정보보안(산업)기사’와 겹치는 정보처리기사를 앞에 두고, 기관 사업과 연결해 보세요.', basis: '판정표 · 기관 사업 · 필요 역량' },
  ],
}

export const plans = [
  {
    id: 1, postingId: 'COMWEL-INTERN', org: '근로복지공단', title: '[경기요양병원] 청년(체험형)인턴', deadline: '2026-11-25', status: '준비 중',
    memo: '마감 하루 전 제출. 원문 공고의 제출 서류 다시 확인.',
    steps: [
      { id: 11, name: '공고·기관 확인', start: '2026-11-18', end: '2026-11-18', state: '완료', synced: true },
      { id: 12, name: '지원동기 초안', start: '2026-11-18', end: '2026-11-21', state: '진행 중', synced: true },
      { id: 13, name: '맞춤법·제안 반영', start: '2026-11-22', end: '2026-11-22', state: '예정', synced: true },
      { id: 14, name: '서류 제출', start: '2026-11-23', end: '2026-11-24', state: '예정', synced: false },
    ],
  },
  {
    id: 2, postingId: 'P2026-16', org: '한국청소년정책연구원', title: '휴직 대체인력 채용 공고', deadline: '2026-12-02', status: '준비 중', memo: '',
    steps: [
      { id: 21, name: '자소서 초안', start: '2026-11-18', end: '2026-11-22', state: '진행 중', synced: true },
      { id: 22, name: '검토', start: '2026-11-24', end: '2026-11-25', state: '예정', synced: true },
      { id: 23, name: '서류 제출', start: '2026-12-01', end: '2026-12-01', state: '예정', synced: true },
    ],
  },
  {
    id: 3, postingId: 'POST-INTERN', org: '(재)우체국물류지원단', title: '1분기 체험형 청년인턴', deadline: '2026-12-01', status: '관심', memo: '',
    steps: [
      { id: 31, name: '자소서', start: '2026-11-26', end: '2026-11-29', state: '예정', synced: false },
      { id: 32, name: '서류 제출', start: '2026-11-30', end: '2026-11-30', state: '예정', synced: false },
    ],
  },
]

export const googleEvents = [
  { id: 'g1', date: '2026-11-20', title: '스터디 19:00' },
  { id: 'g2', date: '2026-11-27', title: '스터디 19:00' },
]

export const todos = [
  { id: 1, date: '2026-11-18', text: '근로복지공단 기관 사업 확인', done: true, tag: '근로복지' },
  { id: 2, date: '2026-11-18', text: '지원동기 초안 쓰기', done: false, tag: '근로복지' },
  { id: 3, date: '2026-11-18', text: '청소년정책연 응시자격 확인', done: false, tag: '청소년정책연' },
  { id: 4, date: '2026-11-18', text: '예상 질문 3개 답변 메모', done: false, tag: '면접' },
]

const P1 = '저는 사람들이 일터로 안전하게 돌아갈 수 있도록 돕는 일에 관심을 가져 왔습니다. 대학 시절 학과 사무실에서 근로장학생으로 일하며 문서를 정리하고 민원 전화를 응대했고, 이 경험으로 공공기관 사무 업무에 관심이 생겼습니다.\n입사 후에는 맡은 업무를 정확하게 처리 할수 있도록 업무 매뉴얼을 먼저 익히겠습니다. 처음에는 부족한 점이 많겠지만 빠르게 배우면 충분히 잘 되요. 어떤 일이든 열심히 하겠습니다.'

export const resumes = [
  {
    id: 1, postingId: 'COMWEL-INTERN', org: '근로복지공단', title: '[경기요양병원] 청년(체험형)인턴 · 사무원', deadline: '2026-11-25', status: 'writing', updatedAt: '2026-11-18 16:55',
    items: [
      { id: 101, no: 1, title: '지원동기 및 입사 후 포부', limit: 800, body: P1, state: 'done', version: 2 },
      { id: 102, no: 2, title: '직무 관련 경험', limit: 800, body: '학과 사무실 근로장학생으로 1년간 일하며 하루 평균 20건의 민원 전화를 응대했습니다. 자주 묻는 질문을 정리해 안내 문서를 만들었고…', state: 'writing', version: 1 },
      { id: 103, no: 3, title: '갈등 해결 경험', limit: 600, body: '', state: 'empty', version: 0 },
    ],
  },
  { id: 2, postingId: 'P2026-16', org: '한국청소년정책연구원', title: '휴직 대체인력 · 행정원', deadline: '2026-12-02', status: 'writing', updatedAt: '2026-11-17 22:10',
    items: [{ id: 201, no: 1, title: '지원동기', limit: 800, body: '', state: 'empty', version: 0 }, { id: 202, no: 2, title: '직무 역량', limit: 800, body: '', state: 'empty', version: 0 }] },
  { id: 3, postingId: 'POST-INTERN', org: '(재)우체국물류지원단', title: '1분기 체험형 청년인턴', deadline: '2026-12-01', status: 'empty', updatedAt: '2026-11-17 09:00',
    items: [{ id: 301, no: 1, title: '지원동기', limit: 600, body: '', state: 'empty', version: 0 }] },
]

export const reviews = {
  101: {
    items: [
      { id: 1, kind: 'spacing', label: '띄어쓰기', from: '할수', to: '할 수', applied: false },
      { id: 2, kind: 'spelling', label: '맞춤법', from: '되요', to: '돼요', applied: false },
      { id: 3, kind: 'suggest', label: '제안', target: '공공기관 사무 업무에 관심이 생겼습니다', text: '지원동기에 공단 사업이 드러나지 않아요. 재활사업·산업보건사업과 경험을 이어 보세요.', applied: false },
      { id: 4, kind: 'suggest', label: '제안', target: '어떤 일이든 열심히 하겠습니다.', text: '“열심히 하겠습니다”는 근거가 없어요. 직무 역량 하나를 골라 구체 계획으로 바꿔 보세요.', applied: false },
    ],
    keywords: ['근로장학생 민원 응대', '문서 정리 경험', '재활사업 이해'],
  },
}

export const interviews = {
  1: {
    keywords: [
      { text: '근로장학생 민원 응대', src: '자소서 1문단' }, { text: '문서 정리 경험', src: '자소서 1문단' },
      { text: '재활사업 이해', src: '기관 사업정보' }, { text: '[직무 역량]', src: '표준직무기술서' },
    ],
    questions: [
      { id: 1, q: '민원 전화에서 어려웠던 상황과 대처는?', hint: '근로장학생 민원 응대', done: true, memo: '' },
      { id: 2, q: '우리 공단 사업 중 관심 있는 것은?', hint: '재활사업 · 산업보건사업', done: false, memo: '' },
      { id: 3, q: '업무 매뉴얼을 어떻게 익힐 건가요?', hint: '자소서 2문단', done: false, memo: '' },
      { id: 4, q: '문서 정리 기준을 어떻게 세웠나요?', hint: '문서 정리 경험', done: false, memo: '' },
      { id: 5, q: '요양병원 행정에서 중요한 태도는?', hint: '[직무기술서 태도]', done: false, memo: '' },
      { id: 6, q: '입사 후 첫 3개월 목표는?', hint: '입사 후 포부', done: false, memo: '' },
    ],
  },
}

export const runs = [
  {
    id: 'run-1602', at: '2026-11-18 16:02', title: '정보통신 신입 찾기', status: 'warn', statusLabel: '재계획 1', totalMs: 6900, toolCalls: 4, replans: 1, errors: 0,
    summary: '서울·경기 조건에서 0건이라 지역을 해제해 다시 조회했고, 3건 중 1건이 통과했어요. 오류는 없었어요.',
    events: [
      { at: '16:02:10.120', node: 'planner', step: '질문 분석', input: 'job=정보통신 · career=신입 · region=서울·경기 · deadline≥7', result: '—', ms: 412, tone: 'ok' },
      { at: '16:02:11.034', node: 'tool', step: 'search_job_postings', input: 'ncsCdLst=R600020 · workRgnLst=R3010,R3017 · serviceKey=****', result: '0건 · NO_RESULT', ms: 688, tone: 'warn' },
      { at: '16:02:12.001', node: 'replan', step: '재계획 1/3', input: '지역 조건 해제 (사용자가 말한 조건)', result: '—', ms: 3, tone: 'warn' },
      { at: '16:02:13.870', node: 'tool', step: 'search_job_postings', input: 'ncsCdLst=R600020 · serviceKey=****', result: '3건', ms: 721, tone: 'ok' },
      { at: '16:02:14.240', node: 'tool', step: 'get_institution_info', input: 'instCd=…', result: '사업 n건', ms: 402, tone: 'ok' },
      { at: '16:02:14.912', node: 'tool', step: 'get_job_competencies', input: 'jobCont=정보보호 관련 행정 · 대분류 _20', result: '5 단위', ms: 903, tone: 'ok' },
      { at: '16:02:15.330', node: 'judge', step: '매칭 계산', input: '3건 코드 판정', result: '통과 1 · 제외 2', ms: 18, tone: 'ok' },
      { at: '16:02:17.002', node: 'respond', step: '응답 생성', input: 'LLM', result: '312 tokens', ms: 1612, tone: 'ok' },
    ],
  },
  { id: 'run-1540', at: '2026-11-18 15:40', title: '근로복지공단 자소서 검토', status: 'ok', statusLabel: '성공', totalMs: 3100, toolCalls: 1, replans: 0, errors: 0, summary: '맞춤법 2건, 제안 2건을 찾았어요.', events: [] },
  { id: 'run-1531', at: '2026-11-18 15:31', title: '계획 → Google 캘린더 등록', status: 'ok', statusLabel: '성공', totalMs: 900, toolCalls: 1, replans: 0, errors: 0, summary: '일정 3개를 등록했어요.', events: [] },
  { id: 'run-1512', at: '2026-11-18 15:12', title: '경기 정규직 찾기', status: 'err', statusLabel: 'RATE_LIMIT', totalMs: 800, toolCalls: 1, replans: 0, errors: 1, summary: '조회 한도 초과로 멈췄어요. 재계획은 하지 않았어요.', events: [] },
]

export const status = {
  checkedAt: '17:03',
  connections: [
    { key: 'postings', name: '공고 조회', src: '재정경제부 채용정보', state: 'ok', avgMs: 702, count: 41 },
    { key: 'institution', name: '기관 사업', src: '재정경제부 사업정보', state: 'ok', avgMs: 410, count: 12 },
    { key: 'competency', name: '직무 역량', src: '고용24 표준직무기술서', state: 'ok', avgMs: 880, count: 9 },
    { key: 'llm', name: 'AI 응답', src: 'LLM (GMS)', state: 'ok', avgMs: 1600, count: 23 },
    { key: 'google', name: 'Google 캘린더', src: 'ssafy***@gmail.com', state: 'warn', avgMs: null, count: 0, note: '토큰 만료 · 등록 1건 대기' },
  ],
  usage: [{ name: '공고 조회', used: 41, limit: 1000 }, { name: '직무 역량', used: 9, limit: 1000 }],
  recentErrors: [
    { at: '15:12', code: 'RATE_LIMIT', tool: 'search_job_postings', desc: '경기 정규직 찾기 · 재계획 안 함', tone: 'err', runId: 'run-1512' },
    { at: '11/17 22:40', code: 'UPSTREAM_ERROR', tool: 'get_institution_info', desc: '응답 code 12 · 1회 재시도 후 성공', tone: 'warn' },
  ],
}

export const settings = {
  google: { connected: true, account: 'ssafy***@gmail.com', calendar: '취업준비', autoSync: true, showGoogleEvents: true, remindDayBefore: false },
}

// 10-2 인재상 키워드: 공고가 원하는 키워드(우대사항·응시자격·직무기술서 태도 원문에서 뽑음) + 내가 생각하는 키워드
export const talent = {
  'COMWEL-INTERN': {
    wanted: [
      { text: 'OA·전산 활용', src: '우대사항' },
      { text: '의료기관 행정 경험', src: '우대사항' },
      { text: '친절', src: '직무기술서 태도' },
      { text: '문서 작성', src: '직무기술서 기술' },
    ],
    mine: ['민원 응대', '문서 정리', '전산'],
  },
}
