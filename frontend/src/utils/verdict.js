// 매칭 판정 결과 → 화면 표시. 판정 자체는 백엔드 코드가 계산하고, 여기서는 보여 주기만 한다.

export const RESULT_TONE = { ok: 'ok', relaxed: 'warn', fail: 'err', unknown: 'neutral' }
export const RESULT_LABEL = { ok: '충족', relaxed: '넓힌 조건으로 통과', fail: '불충족', unknown: '확인 불가' }

export const STATUS_TONE = { pass: 'ok', mismatch: 'warn', excluded: 'neutral' }

/** 충족 n / 판단 가능 m (확인 불가는 분모에서 뺀다) */
export function scoreOf(verdict = []) {
  const judged = verdict.filter((v) => v.result !== 'unknown')
  const met = judged.filter((v) => v.result === 'ok' || v.result === 'relaxed').length
  return { met, total: judged.length }
}

/** 카드의 ●●●○○ 표시용 (5칸 기준) */
export function dots(met, total, size = 5) {
  if (!total) return '○'.repeat(size)
  const filled = Math.round((met / total) * size)
  return '●'.repeat(filled) + '○'.repeat(size - filled)
}
