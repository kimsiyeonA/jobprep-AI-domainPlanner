import { createApp } from 'vue'
import { createPinia } from 'pinia'

import App from './App.vue'
import router from './router'
import { showWaking, waitForServer } from './utils/wakeServer'

import './assets/styles/tokens.css'
import './assets/styles/base.css'

async function start() {
  // 배포(Netlify + Render 무료)에서만: 잠든 서버를 먼저 깨운다
  if (import.meta.env.VITE_WAKE_SERVER === 'true') {
    const el = document.getElementById('app')
    const ok = await waitForServer({ onWait: (sec) => showWaking(el, sec) })
    if (!ok) return showWaking(el, 0, true)
    el.innerHTML = ''
  }
  const app = createApp(App)
  app.use(createPinia())
  app.use(router)
  app.mount('#app')
}

start()
