<script setup>
// 15 서비스 상태: 외부 연결 점검 · 최근 오류 · 오늘 사용량 · 오류 안내 예시
import { onMounted, ref } from 'vue'
import { statusApi } from '@/services'
import ConnectionCard from '@/components/status/ConnectionCard.vue'
import StatusBlock from '@/components/common/StatusBlock.vue'
import BaseChip from '@/components/common/BaseChip.vue'
import ProgressBar from '@/components/common/ProgressBar.vue'
import LoadingBlock from '@/components/common/LoadingBlock.vue'

const s = ref(null)
const load = async () => (s.value = await statusApi.get())
onMounted(load)
</script>

<template>
  <div class="page">
    <div class="head"><h1>서비스 상태</h1><span v-if="s" class="sm mut">마지막 확인 {{ s.checkedAt }} · <button type="button" class="link" @click="load">지금 확인</button></span></div>
    <LoadingBlock v-if="!s" />
    <template v-else>
      <section>
        <h2 class="h">연결 상태</h2>
        <div class="conns"><ConnectionCard v-for="c in s.connections" :key="c.key" :conn="c" /></div>
        <p class="sm mut">인증키 값은 표시하지 않아요. 키 오류가 나면 여기서 ‘오류’로 바뀌어요.</p>
      </section>
      <div class="row">
        <section class="main-col box table-wrap">
          <div class="between"><h2 class="h">최근 오류</h2><RouterLink to="/logs" class="sm">실행 로그에서 보기 →</RouterLink></div>
          <table>
            <tbody>
              <tr v-for="e in s.recentErrors" :key="e.at" class="tr">
                <td class="mono">{{ e.at }}</td><td><BaseChip :tone="e.tone">{{ e.code }}</BaseChip></td><td><strong>{{ e.tool }}</strong></td>
                <td class="sm mut"><RouterLink v-if="e.runId" :to="{ name: 'logs', params: { runId: e.runId } }">{{ e.desc }}</RouterLink><span v-else>{{ e.desc }}</span></td>
              </tr>
            </tbody>
          </table>
        </section>
        <section class="side-col box">
          <h2 class="h">오늘 사용량</h2>
          <template v-for="u in s.usage" :key="u.name"><div class="sm">{{ u.name }} {{ u.used }} / {{ u.limit.toLocaleString() }}</div><ProgressBar :value="(u.used / u.limit) * 100" :label="u.name" /></template>
          <p class="sm mut">한도는 공공데이터포털 계정 기준이에요.</p>
        </section>
      </div>
      <section>
        <h2 class="h">오류가 나면 화면에 이렇게 보여요</h2>
        <div class="conns">
          <StatusBlock code="NO_RESULT_REPLAN_DONE" />
          <StatusBlock code="API_KEY_INVALID" />
          <StatusBlock code="RATE_LIMIT" />
          <StatusBlock code="GOOGLE_EXPIRED" />
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.head { display: flex; flex-wrap: wrap; gap: 8px; align-items: baseline; }
.head h1 { font-size: 21px; }
.h { font-size: 15px; margin-bottom: 8px; }
.conns { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 12px; }
.box { background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); padding: 16px; display: flex; flex-direction: column; gap: 8px; }
.between { display: flex; justify-content: space-between; }
.mono { font-family: monospace; font-size: 12px; padding: 10px 8px 10px 0; white-space: nowrap; }
td { padding: 8px 6px; }
.link { border: 0; background: transparent; color: var(--aci); text-decoration: underline; cursor: pointer; padding: 0; }
</style>
