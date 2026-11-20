// 날짜 관련 유틸. 날짜는 'YYYY-MM-DD' 문자열로 주고받는다.

export function toDate(ymd) {
  const [y, m, d] = ymd.split('-').map(Number)
  return new Date(y, m - 1, d)
}

export function toYmd(date) {
  const y = date.getFullYear()
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

export function todayYmd() {
  return toYmd(new Date())
}

export function addDays(ymd, n) {
  const d = toDate(ymd)
  d.setDate(d.getDate() + n)
  return toYmd(d)
}

/** 마감까지 남은 일수 (오늘 마감이면 0, 지났으면 음수) */
export function daysLeft(deadline, base = todayYmd()) {
  if (!deadline) return null
  return Math.round((toDate(deadline) - toDate(base)) / 86400000)
}

/** 'D-7' / 'D-DAY' / '마감' */
export function ddayLabel(deadline) {
  const n = daysLeft(deadline)
  if (n === null) return '마감일 없음'
  if (n < 0) return '마감'
  if (n === 0) return 'D-DAY'
  return `D-${n}`
}

/** '12/02' */
export function mmdd(ymd) {
  if (!ymd) return ''
  const [, m, d] = ymd.split('-')
  return `${m}/${d}`
}

/** '11월 18일 수요일' */
export function longKo(ymd) {
  const d = toDate(ymd)
  const wd = '일월화수목금토'[d.getDay()]
  return `${d.getMonth() + 1}월 ${d.getDate()}일 ${wd}요일`
}

/** 두 기간이 겹치는지 */
export function overlaps(aStart, aEnd, bStart, bEnd) {
  return aStart <= bEnd && bStart <= aEnd
}
