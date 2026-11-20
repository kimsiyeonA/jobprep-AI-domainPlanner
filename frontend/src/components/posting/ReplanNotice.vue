<script setup>
// 넓힌 조건 안내 — 0건 팝업에서 사용자가 고른 조건만 넓힌다 (11/19 피드백: 자동으로 넓히지 않음)
defineProps({ replans: { type: Array, default: () => [] }, runId: String })
const josa = (w) => ({ 지역: '을', '고용 형태': '를', 고용형태: '를', '마감 여유': '를', 키워드: '를' }[w] ?? '을(를)')
</script>

<template>
  <div v-if="replans.length" class="rn sm" role="status">
    <strong>조건 넓힘</strong>
    <span v-for="r in replans" :key="r.step">
      <template v-if="r.to === '해제'">고른 대로 {{ r.relaxed }}({{ r.from }}){{ josa(r.relaxed) }} 빼고 보여 줘요 (다시 조회하지 않음).</template>
      <template v-else>고른 대로 {{ r.relaxed }}{{ josa(r.relaxed) }} 넓혀 다시 찾았어요 ({{ r.from }} → {{ r.to }}).</template>
    </span>
    <RouterLink v-if="runId" :to="{ name: 'logs', params: { runId } }" class="rn__link">실행 로그</RouterLink>
  </div>
</template>

<style scoped>
.rn { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; padding: 8px 10px; border-radius: var(--rs); background: var(--ws); color: var(--wi); }
.rn__link { margin-left: auto; }
</style>
