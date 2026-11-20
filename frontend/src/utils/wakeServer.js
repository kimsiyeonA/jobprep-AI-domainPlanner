// 무료 서버(Render)는 15분 쉬면 잠든다 — 첫 접속에 깨어나는 데 1분쯤 걸리고, Netlify 프록시는 26초에 끊는다.
// 그래서 화면을 띄우기 전에 /api/health 를 될 때까지 다시 불러 서버를 깨운다 (VITE_WAKE_SERVER=true 일 때만 — 배포용).

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

async function ping(timeoutMs) {
  const ctl = new AbortController()
  const t = setTimeout(() => ctl.abort(), timeoutMs)
  try {
    const res = await fetch('/api/health', { signal: ctl.signal, cache: 'no-store' })
    return res.ok
  } catch {
    return false
  } finally {
    clearTimeout(t)
  }
}

/** 서버가 응답할 때까지 기다린다. onWait(초) 는 기다리는 동안 1번 이상 불린다. 끝내 안 되면 false */
export async function waitForServer({ onWait = () => {}, limitMs = 150_000 } = {}) {
  if (await ping(4000)) return true                // 깨어 있으면 바로
  const start = Date.now()
  while (Date.now() - start < limitMs) {
    onWait(Math.round((Date.now() - start) / 1000))
    if (await ping(25_000)) return true
    await sleep(2000)
  }
  return false
}

/** #app 자리에 간단한 안내 (Vue 를 띄우기 전이라 HTML 로) */
export function showWaking(el, sec, failed = false) {
  el.innerHTML = `
    <div style="min-height:100vh;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:12px;
                font-family:system-ui,sans-serif;color:#3b2a20;background:#f4efe6;text-align:center;padding:24px">
      <strong style="font-size:18px">${failed ? '서버에 연결하지 못했어요' : '서버를 깨우는 중이에요'}</strong>
      <span style="font-size:14px;color:#7a6a5c">${failed
        ? '잠시 뒤 새로고침해 주세요.'
        : `무료 서버라 한동안 쓰지 않으면 잠들어요. 1분쯤 걸려요 (${sec}초)`}</span>
      ${failed ? '<button onclick="location.reload()" style="padding:8px 16px;border-radius:8px;border:1px solid #8a3a1e;background:#8a3a1e;color:#fff">새로고침</button>' : ''}
    </div>`
}
