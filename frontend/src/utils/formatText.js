// 공고 원문(응시자격 · 우대사항)을 읽기 쉽게 줄로 나눈다. 글자는 바꾸지 않고 줄만 나눈다.
// API 는 한 문단으로 붙여서 주므로 □ ㅇ ○ - ※ * <제목> [제목] (1) 1. 같은 표시 앞에서 줄을 바꾼다 (11/19 피드백).
//   kind: head(□ <..> [..]) · num((1) 1.) · item(ㅇ ○ - •) · note(※ *) · text

const HEAD = /^([□■◆◇▶]|<[^<>]{1,40}>|\[[^\[\]]{1,40}\])/
const NUM = /^(\(\d{1,2}\)|\d{1,2}\.(?!\d)|[①-⑳]|[가-하]\.)\s?/
const ITEM = /^([ㅇ○●•·◦▪]|[-–])\s?/
const NOTE = /^[※*]/

/** 표시 앞에 줄바꿈을 넣는다 (날짜 '26. 12. 30. 같은 숫자는 건드리지 않음) */
function breakBefore(t) {
  return t
    .replace(/\r\n?/g, '\n')
    .replace(/\s+([□■◆◇▶])/g, '\n$1')
    .replace(/\s+(<[^<>\s][^<>]{0,38}>)/g, '\n$1')
    .replace(/\s+(\[[^\[\]\s][^\[\]]{0,38}\])(?=\s)/g, '\n$1')
    .replace(/\s+(ㅇ|○|●|•|◦|▪)\s/g, '\n$1 ')
    .replace(/(^|\s)[-–](?=\s?\S)/g, (m, sp) => (sp ? '\n-' : '-'))
    .replace(/\s+(※)/g, '\n$1')
    .replace(/\s+\*(?=\s?\S)/g, '\n*')
    .replace(/\s+(\(\d{1,2}\))\s/g, '\n$1 ')
    .replace(/(?<!\d\.)\s+(\d{1,2}\.)\s(?=\D)/g, '\n$1 ')
    .replace(/\s+([①-⑳])/g, '\n$1')
}

export function formatLines(text) {
  if (!text) return []
  return breakBefore(String(text))
    .split('\n')
    .map((s) => s.trim())
    .filter(Boolean)
    .map((s) => ({
      text: s,
      kind: HEAD.test(s) ? 'head' : NUM.test(s) ? 'num' : NOTE.test(s) ? 'note' : ITEM.test(s) ? 'item' : 'text',
    }))
}
