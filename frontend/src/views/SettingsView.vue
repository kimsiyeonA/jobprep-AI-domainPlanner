<script setup>
// 14 설정 · Google 캘린더 연결
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { authApi, settingsApi } from '@/services'
import { useAuthStore } from '@/store'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseChip from '@/components/common/BaseChip.vue'
import LoadingBlock from '@/components/common/LoadingBlock.vue'

const settings = ref(null)
const msg = ref('')
const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const notice = ref(null) // { tone, text }
onMounted(async () => {
  settings.value = await settingsApi.get()
  await auth.load(true)
  if (route.query.reconnected) {
    notice.value = settings.value.google.connected
      ? { tone: 'ok', text: '캘린더를 연결했어요. 아래에서 일정을 넣을 캘린더와 동기화 방식을 고르세요.' }
      : { tone: 'err', text: '캘린더 권한을 받지 못했어요. Google 동의 화면에서 캘린더 항목을 체크해 주세요.' }
    router.replace({ query: {} })
  }
})

async function save() {
  settings.value = await settingsApi.save(settings.value)
  msg.value = '저장했어요.'
}
async function disconnect() {
  if (!confirm('Google 캘린더 연결을 해제할까요? 로그인은 그대로이고, 이미 보낸 일정은 Google 캘린더에 남아요.')) return
  await settingsApi.googleDisconnect()
  settings.value = await settingsApi.get()
  notice.value = { tone: 'ok', text: '연결을 해제했어요.' }
}
// 캘린더 다시 연결 = Google 로그인을 한 번 더 (같은 계정이면 데이터는 그대로, 권한만 다시 받음)
const connect = () => (window.location.href = authApi.googleLoginUrl('/settings?reconnected=1'))
</script>

<template>
  <div class="page page--narrow">
    <h1 class="t">설정</h1>
    <LoadingBlock v-if="!settings" />
    <template v-else>
      <section class="box">
        <p v-if="notice" class="notice sm" :class="`notice--${notice.tone}`" role="status">{{ notice.text }}</p>
        <div class="head"><h2>Google 캘린더 연동</h2><BaseChip :tone="settings.google.connected ? 'ok' : 'warn'">{{ settings.google.connected ? '연결됨' : '연결 안 됨' }}</BaseChip></div>
        <template v-if="settings.google.connected">
          <div class="acct"><span class="avatar" aria-hidden="true">G</span><div><strong>{{ settings.google.account }}</strong><div class="sm mut">로그인한 계정 · 권한: 캘린더 일정 보기·만들기</div></div><BaseButton variant="danger" class="ml" @click="disconnect">캘린더 연결 해제</BaseButton></div>
          <label class="f"><strong>일정을 넣을 캘린더</strong>
            <select v-model="settings.google.calendar" class="input"><option>취업준비</option><option>기본 캘린더</option></select>
            <span class="sm mut">기본 캘린더와 섞이지 않게 따로 만드는 걸 권해요</span>
          </label>
          <fieldset class="f fs"><legend><strong>동기화</strong></legend>
            <label><input v-model="settings.google.autoSync" type="checkbox" /> 계획을 저장하면 자동으로 일정 등록 (register_schedule)</label>
            <label><input v-model="settings.google.showGoogleEvents" type="checkbox" /> 캘린더 화면에서 Google 일정도 함께 보기 (list_schedule)</label>
            <label><input v-model="settings.google.remindDayBefore" type="checkbox" /> 마감 하루 전 알림 추가</label>
          </fieldset>
          <div class="act"><BaseButton variant="primary" @click="save">저장</BaseButton><span class="sm mut" role="status">{{ msg }}</span></div>
        </template>
        <template v-else>
          <p class="mut">계획 일정을 Google 캘린더에 넣고, 캘린더 화면에서 내 다른 일정과 겹치는지 함께 볼 수 있어요.</p>
          <p v-if="auth.user && !auth.user.dev" class="sm mut">로그인할 때 캘린더 권한을 빼셨거나 연결을 해제했어요. 다시 연결하면 Google 동의 화면이 한 번 더 떠요.</p>
          <BaseButton variant="primary" :disabled="settings.google.configured === false" @click="connect">{{ auth.user?.dev ? 'Google 계정으로 연결' : '캘린더 다시 연결' }}</BaseButton>
          <p v-if="settings.google.configured === false" class="sm warnbox">
            아직 연결 설정이 없어요. Google Cloud 콘솔에서 OAuth 클라이언트를 만든 뒤 <code>.env</code> 에 <code>GOOGLE_CLIENT_ID</code> · <code>GOOGLE_CLIENT_SECRET</code> 을 넣고 백엔드를 다시 켜 주세요.
          </p>
          <p class="sm mut">연결하지 않아도 .ics 파일로 내보낼 수 있어요.</p>
        </template>
      </section>
      <section class="box">
        <h2>데이터 출처</h2>
        <p class="sm mut">공공기관 채용정보·사업정보: 재정경제부(공공데이터포털) · 직무 정보: 고용24 표준직무기술서(한국고용정보원, 공공누리 제4유형)</p>
      </section>
    </template>
  </div>
</template>

<style scoped>
.t { font-size: 23px; }
.box { background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); padding: 22px; display: flex; flex-direction: column; gap: 14px; }
.box h2 { font-size: 17px; }
.head { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.acct { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }
.avatar { width: 40px; height: 40px; border-radius: 50%; background: var(--nt); display: grid; place-items: center; font-weight: 700; }
.ml { margin-left: auto; }
.f { display: flex; flex-direction: column; gap: 6px; }
.fs { border: 0; padding: 0; margin: 0; }
.act { display: flex; gap: 10px; align-items: center; }
.notice { margin: 0; padding: 10px 12px; border-radius: var(--rs); }
.notice--ok { background: var(--oks); color: var(--oki); }
.notice--err, .warnbox { background: var(--ws); color: var(--wi); }
.warnbox { margin: 0; padding: 10px 12px; border-radius: var(--rs); }
</style>
