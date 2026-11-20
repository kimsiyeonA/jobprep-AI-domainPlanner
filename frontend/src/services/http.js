import axios from 'axios'

/** 목업 모드: 백엔드 없이 services/mock 의 데이터로 동작 */
export const USE_MOCK = import.meta.env.VITE_USE_MOCK !== 'false'

/** 백엔드 공통 실패 형식 {ok:false, error:{code,message}} 을 담는 에러 */
export class ApiError extends Error {
  constructor({ code = 'UPSTREAM_ERROR', message = '' } = {}) {
    super(message || code)
    this.code = code
  }
}

const http = axios.create({
  baseURL: import.meta.env.VITE_API_BASE || '/api',
  timeout: 30000,
})

// 백엔드 공통 응답 {ok, data, meta} → data 만 꺼내서 돌려준다
http.interceptors.response.use(
  (res) => {
    const body = res.data
    if (body && body.ok === false) return Promise.reject(new ApiError(body.error))
    return body && 'data' in body ? body.data : body
  },
  (err) => {
    const body = err.response?.data
    // 로그인이 풀렸으면(세션 만료 · 로그아웃) 로그인 화면으로 — 다시 로그인하면 보던 화면으로 돌아온다
    if (err.response?.status === 401 && body?.error?.code === 'AUTH_REQUIRED' && !err.config?.skipAuthRedirect && location.pathname !== '/login') {
      location.href = `/login?next=${encodeURIComponent(location.pathname + location.search)}`
    }
    if (body?.error) return Promise.reject(new ApiError(body.error))
    const code = err.code === 'ECONNABORTED' ? 'TIMEOUT' : 'UPSTREAM_ERROR'
    return Promise.reject(new ApiError({ code, message: err.message }))
  },
)

/**
 * 실제 호출과 목업 호출 중 하나를 고른다.
 * 각 도메인 api 파일에서 call(() => http.get(...), () => mock.xxx()) 형태로 쓴다.
 */
export function call(real, fake) {
  return USE_MOCK ? fake() : real()
}

export default http
