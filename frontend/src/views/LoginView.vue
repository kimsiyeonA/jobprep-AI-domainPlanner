<script setup>
// 로그인 (11/20) — Google 계정으로 시작. 로그인하면 캘린더 권한도 함께 받는다 (원하면 동의 화면에서 뺄 수 있음)
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { authApi } from '@/services'

const route = useRoute()
const next = computed(() => (typeof route.query.next === 'string' && route.query.next.startsWith('/') ? route.query.next : '/'))
const ERR = {
  NOT_CONFIGURED: '아직 Google 로그인 설정이 없어요. 관리자가 .env 에 GOOGLE_CLIENT_ID · GOOGLE_CLIENT_SECRET 을 넣어야 해요.',
  CANCELLED: 'Google 화면에서 로그인을 취소했어요.',
  INVALID_STATE: '로그인 요청이 만료됐어요. 다시 눌러 주세요.',
  GOOGLE_AUTH_FAILED: 'Google 로그인에 실패했어요. 다시 해 주세요.',
}
const error = computed(() => (route.query.error ? ERR[route.query.error] || '로그인하지 못했어요. 다시 해 주세요.' : ''))
const go = () => (window.location.href = authApi.googleLoginUrl(next.value))
</script>

<template>
  <div class="lg">
    <section class="lg__card">
      <p class="lg__eyebrow">공공기관 취업 준비</p>
      <h1 class="lg__title">취업준비 플래너</h1>
      <p class="lg__lead">조건에 맞는 공고를 찾아 판정하고, 지원 일정과 자소서 · 면접 준비까지 한곳에서.</p>

      <button type="button" class="lg__google" @click="go">
        <svg viewBox="0 0 48 48" width="20" height="20" aria-hidden="true">
          <path fill="#EA4335" d="M24 9.5c3.5 0 6.6 1.2 9.1 3.6l6.8-6.8C35.8 2.4 30.3 0 24 0 14.6 0 6.6 5.4 2.7 13.3l7.9 6.1C12.5 13.6 17.8 9.5 24 9.5z" />
          <path fill="#4285F4" d="M46.1 24.6c0-1.6-.1-3.1-.4-4.6H24v9h12.4c-.5 2.9-2.2 5.3-4.6 7l7.4 5.7c4.3-4 6.9-9.9 6.9-17.1z" />
          <path fill="#FBBC05" d="M10.6 28.6c-.5-1.4-.8-3-.8-4.6s.3-3.2.8-4.6l-7.9-6.1C1 16.6 0 20.2 0 24s1 7.4 2.7 10.7l7.9-6.1z" />
          <path fill="#34A853" d="M24 48c6.5 0 11.9-2.1 15.9-5.8l-7.4-5.7c-2.1 1.4-4.8 2.3-8.5 2.3-6.2 0-11.5-4.1-13.4-9.9l-7.9 6.1C6.6 42.6 14.6 48 24 48z" />
        </svg>
        Google 계정으로 시작하기
      </button>
      <p v-if="error" class="lg__err" role="alert">{{ error }}</p>

      <ul class="lg__notes">
        <li><strong>캘린더도 함께 연결돼요.</strong> 지원 계획의 일정을 Google 캘린더에 넣고, 내 일정과 겹치는지 볼 수 있어요. 동의 화면에서 캘린더 권한만 빼도 로그인은 돼요.</li>
        <li><strong>내 데이터는 나만 봐요.</strong> 케이스 · 관심 공고 · 계획 · 자소서 · 실행 로그는 계정마다 따로 저장돼요.</li>
        <li>로그인에는 이메일 · 이름 · 프로필 사진만 써요. 비밀번호는 받지 않아요.</li>
      </ul>
    </section>
    <p class="lg__src">공고: 공공데이터포털(재정경제부) · 직무: 고용24 표준직무기술서(한국고용정보원)</p>
  </div>
</template>

<style scoped>
.lg { min-height: 100vh; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 18px; padding: 32px 16px; background: var(--bg); }
.lg__card { width: 100%; max-width: 440px; background: var(--sf); border: 1px solid var(--line); border-radius: 16px; padding: 36px 32px; display: flex; flex-direction: column; gap: 16px; box-shadow: 0 10px 30px rgb(0 0 0 / 6%); }
.lg__eyebrow { margin: 0; font-size: 13px; font-weight: 700; color: var(--aci); letter-spacing: .02em; }
.lg__title { margin: 0; font-family: var(--font-head); font-size: 30px; }
.lg__lead { margin: 0 0 6px; color: var(--mut); line-height: 1.6; }
.lg__google { display: flex; align-items: center; justify-content: center; gap: 10px; height: 48px; border-radius: 10px; border: 1px solid var(--line); background: #fff; color: #1f1f1f; font-size: 15px; font-weight: 700; cursor: pointer; }
.lg__google:hover { border-color: var(--ac); box-shadow: 0 2px 8px rgb(0 0 0 / 8%); }
.lg__google:focus-visible { outline: 3px solid var(--acs); outline-offset: 2px; }
.lg__err { margin: 0; padding: 10px 12px; border-radius: var(--rs); background: var(--ws); color: var(--wi); font-size: 13px; }
.lg__notes { margin: 6px 0 0; padding: 14px 16px 14px 32px; border-radius: var(--rs); background: var(--sf2); display: flex; flex-direction: column; gap: 8px; font-size: 13px; color: var(--mut); line-height: 1.55; }
.lg__notes strong { color: var(--ink); }
.lg__src { margin: 0; font-size: 12px; color: var(--mut); text-align: center; }
</style>
