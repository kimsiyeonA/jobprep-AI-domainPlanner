// Vue 반응형 객체(Proxy)는 structuredClone 이 안 되므로 JSON 으로 깊은 복사한다 (날짜는 문자열로 다루므로 충분)
export const deepClone = (v) => (v === undefined ? v : JSON.parse(JSON.stringify(v)))
