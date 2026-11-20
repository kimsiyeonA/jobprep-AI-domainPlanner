import { deepClone } from '@/utils/clone'
// 검색 조건 ↔ 화면 표시
import { CAREER_OPTIONS, HIRE_TYPE_OPTIONS, NCS_OPTIONS } from './constants'

export const labelOf = (options, value) => options.find((o) => o.value === value)?.label ?? value

export function summarize(c) {
  if (!c) return ''
  const parts = [
    c.ncs ? labelOf(NCS_OPTIONS, c.ncs) : '전체 직무',
    c.careers?.length ? c.careers.map((v) => labelOf(CAREER_OPTIONS, v)).join('·') : '',
    c.regions?.length ? c.regions.join('·') : '전국',
    c.hireTypes?.length ? c.hireTypes.map((v) => labelOf(HIRE_TYPE_OPTIONS, v)).join('·') : '',
    c.minDays ? `${c.minDays}일+` : '',
  ]
  return parts.filter(Boolean).join(' · ')
}

/** 케이스 → 검색 조건 (케이스 이름·날짜 같은 필드는 뺀다) */
export function caseToConditions(c) {
  const { ncs, careers, regions, hireTypes, minDays, keywords, skills, education, salary } = c
  return deepClone({ ncs, careers, regions, hireTypes, minDays, keywords, skills, education, salary })
}
