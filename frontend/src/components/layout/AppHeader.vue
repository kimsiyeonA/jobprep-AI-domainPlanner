<script setup>
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { NAV_ITEMS } from '@/utils/constants'
import { useAuthStore } from '@/store'
import CaseSwitcher from './CaseSwitcher.vue'

// 로그인한 사용자 (11/20) — 오른쪽 위 동그라미를 누르면 계정 · 설정 · 로그아웃
const auth = useAuthStore()
const menu = ref(false)
const initial = computed(() => (auth.user?.name || auth.user?.email || '?').trim().charAt(0).toUpperCase())

const route = useRoute()
// 케이스 추가(/cases?new=1)는 홈에서 들어오므로 '홈' 탭에 불을 켠다 (관리 화면과 구분)
const section = computed(() => (route.name === 'cases' && route.query.new ? 'home' : route.meta.section))
</script>

<template>
  <header class="hd">
    <RouterLink to="/" class="hd__logo">취업준비 플래너</RouterLink>
    <nav aria-label="주 메뉴" class="hd__nav">
      <RouterLink
        v-for="n in NAV_ITEMS"
        :key="n.section"
        :to="n.to"
        class="hd__link"
        :class="{ 'hd__link--on': section === n.section }"
        :aria-current="section === n.section ? 'page' : undefined"
      >
        {{ n.label }}
      </RouterLink>
    </nav>
    <div class="hd__right">
      <!-- 케이스는 검색 조건이라 홈·공고·관심 공고 화면에서만 보인다 -->
      <CaseSwitcher v-if="route.meta.showCase" />
      <div v-if="auth.user" class="hd__me" @keydown.esc="menu = false">
        <button type="button" class="hd__av" :class="{ 'hd__av--on': section === 'settings' }" :aria-expanded="menu" aria-haspopup="menu"
                :title="auth.user.email" @click="menu = !menu">
          <img v-if="auth.user.picture" :src="auth.user.picture" alt="" referrerpolicy="no-referrer" />
          <span v-else>{{ initial }}</span>
        </button>
        <div v-if="menu" class="hd__menu" role="menu" @click="menu = false">
          <div class="hd__who"><strong>{{ auth.user.name || '내 계정' }}</strong><span class="sm mut">{{ auth.user.email || (auth.user.dev ? '개발용 사용자 (DEV_USER)' : '') }}</span></div>
          <RouterLink to="/settings" role="menuitem" class="hd__mi">설정 · Google 캘린더</RouterLink>
          <button type="button" role="menuitem" class="hd__mi" @click="auth.logout()">로그아웃</button>
        </div>
      </div>
      <RouterLink v-else to="/settings" class="hd__set" :class="{ 'hd__set--on': section === 'settings' }">설정</RouterLink>
    </div>
  </header>
</template>

<style scoped>
.hd { display: flex; flex-wrap: wrap; align-items: center; gap: 16px; padding: 12px 24px; background: var(--sf); border-bottom: 1px solid var(--line); }
.hd__logo { font-family: var(--font-head); font-weight: 700; font-size: 18px; color: var(--ink); text-decoration: none; }
.hd__nav { display: flex; flex-wrap: wrap; gap: 2px; }
.hd__link { padding: 8px 12px; border-radius: var(--rs); color: var(--mut); text-decoration: none; }
.hd__link--on { color: var(--aci); font-weight: 700; box-shadow: inset 0 -2px 0 var(--ac); }
.hd__right { margin-left: auto; display: flex; gap: 8px; align-items: center; }
.hd__set { padding: 6px 10px; border: 1px solid var(--line); border-radius: var(--rs); color: var(--ink); text-decoration: none; }
.hd__set--on { border-color: var(--ac); color: var(--aci); }
.hd__me { position: relative; }
.hd__av { width: 36px; height: 36px; border-radius: 50%; border: 1px solid var(--line); background: var(--acs); color: var(--aci); font-weight: 700; cursor: pointer; display: grid; place-items: center; overflow: hidden; padding: 0; }
.hd__av img { width: 100%; height: 100%; object-fit: cover; }
.hd__av--on { border: 2px solid var(--ac); }
.hd__menu { position: absolute; right: 0; top: calc(100% + 8px); z-index: 30; min-width: 230px; background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); box-shadow: 0 8px 24px rgb(0 0 0 / 12%); padding: 6px; display: flex; flex-direction: column; }
.hd__who { display: flex; flex-direction: column; padding: 8px 10px 10px; border-bottom: 1px solid var(--line); margin-bottom: 4px; }
.hd__mi { text-align: left; padding: 9px 10px; border: 0; background: none; border-radius: var(--rs); color: var(--ink); text-decoration: none; cursor: pointer; font: inherit; }
.hd__mi:hover { background: var(--sf2); }
</style>
