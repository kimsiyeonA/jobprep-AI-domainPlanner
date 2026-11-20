// Tool 공통 실패 코드 → 사용자 문구. (docs/Tool_정의서.md 의 코드와 같게 유지)

export const ERROR_MESSAGES = {
  NO_RESULT: { tone: 'warn', title: '조건에 맞는 공고가 없어요', desc: '조건을 넓혀 다시 찾아보세요.' },
  NO_RESULT_REPLAN_DONE: { tone: 'warn', title: '조건을 3번 넓혀도 0건이에요', desc: '지역 → 고용 형태 → 마감 3일까지 넓혔어요. 다음은 직접 골라 주세요.' },
  API_KEY_MISSING: { tone: 'err', title: '공고 서비스에 연결하지 못했어요', desc: '서버에 인증키가 설정되지 않았어요. .env 의 키를 확인해 주세요 (README 2장).' },
  API_KEY_INVALID: { tone: 'err', title: '공고 서비스에 연결하지 못했어요', desc: '서버 설정의 인증키를 확인해 주세요.' },
  RATE_LIMIT: { tone: 'err', title: '오늘 조회 한도를 넘었어요', desc: '재계획은 하지 않았어요. 저장된 공고는 계속 볼 수 있어요.' },
  UPSTREAM_ERROR: { tone: 'err', title: '서버 응답이 늦어요', desc: '잠시 후 다시 시도해 주세요.' },
  TIMEOUT: { tone: 'err', title: '서버 응답이 늦어요', desc: '잠시 후 다시 시도해 주세요.' },
  INVALID_INPUT: { tone: 'warn', title: '조건을 이해하지 못했어요', desc: '예: “정보통신 신입, 서울, 마감 일주일 이상”' },
  NO_MATCH_IN_FIELD: { tone: 'warn', title: '이 직무 분야에서 맞는 역량을 찾지 못했어요', desc: '직무 문장을 조금 바꿔 보세요.' },
  GOOGLE_EXPIRED: { tone: 'warn', title: 'Google 캘린더 연결이 끊겼어요', desc: '계획은 저장됐고, 캘린더 등록만 실패했어요.' },
}

export function errorInfo(code) {
  return ERROR_MESSAGES[code] ?? { tone: 'err', title: '문제가 생겼어요', desc: '잠시 후 다시 시도해 주세요.' }
}
