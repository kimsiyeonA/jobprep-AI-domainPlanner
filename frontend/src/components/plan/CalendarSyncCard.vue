<script setup>
// Google 캘린더 연결 상태 + 보내기 (07 · 08)
import BaseButton from '@/components/common/BaseButton.vue'
import BaseChip from '@/components/common/BaseChip.vue'
defineProps({ google: Object, synced: Number, unsynced: Number, syncing: Boolean, icsUrl: String, compact: Boolean, error: String, syncedAt: String, newPlan: Boolean })
const emit = defineEmits(['sync'])
</script>

<template>
  <section class="csc">
    <div class="csc__head"><h2>Google 캘린더</h2><BaseChip :tone="google?.connected ? 'ok' : 'warn'">{{ google?.connected ? '연결됨' : '연결 안 됨' }}</BaseChip></div>
    <template v-if="google?.connected">
      <p class="sm mut">{{ google.calendar }} 캘린더 · {{ google.account }}</p>
      <p v-if="!compact" class="soft sm csc__cnt">등록 {{ synced }} · 미등록 {{ unsynced }}</p>
      <BaseButton :variant="compact ? 'default' : 'primary'" :loading="syncing" @click="emit('sync')">{{ compact ? '동기화' : newPlan ? '저장하고 캘린더에 보내기' : '지금 캘린더에 보내기' }}</BaseButton>
      <p v-if="syncedAt && !error" class="sm mut">마지막 보내기 {{ syncedAt }}</p>
    </template>
    <BaseButton v-else to="/settings" variant="primary">Google 계정 연결</BaseButton>
    <p v-if="error" class="sm csc__err" role="alert">{{ error }}</p>
    <a v-if="icsUrl && !compact" :href="icsUrl" class="sm">.ics 파일 받기</a>
  </section>
</template>

<style scoped>
.csc { background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); padding: 16px; display: flex; flex-direction: column; gap: 10px; }
.csc__head { display: flex; justify-content: space-between; align-items: center; }
.csc__head h2 { font-size: 15px; }
.csc__err { margin: 0; padding: 8px 10px; border-radius: var(--rs); background: var(--ws); color: var(--wi); }
.csc__cnt { border-radius: var(--rs); padding: 10px; }
</style>
