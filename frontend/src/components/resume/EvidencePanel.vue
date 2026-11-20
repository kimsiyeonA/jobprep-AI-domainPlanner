<script setup>
// 검토 근거: 공고 응시자격 · 우대사항 · 기관 사업 · 직무 역량
// 11/19 피드백: 붙어 온 원문을 줄로 나누고, 역량은 지식·기술·태도로 묶어 앞 몇 개만 보인다.
import FormattedText from '@/components/common/FormattedText.vue'
import CompetencyGroups from '@/components/posting/CompetencyGroups.vue'
defineProps({ posting: Object })
</script>

<template>
  <section class="ep">
    <h2>근거</h2>
    <details class="ep__sec" open>
      <summary><strong>응시자격</strong> <span class="mut">· 공고</span></summary>
      <FormattedText :text="posting?.qualification" :max="8" />
    </details>
    <details v-if="posting?.pref" class="ep__sec" open>
      <summary><strong>우대사항</strong> <span class="mut">· 공고</span></summary>
      <FormattedText :text="posting.pref" :max="8" />
    </details>
    <details class="ep__sec" open>
      <summary><strong>기관 사업</strong> <span class="mut">· 공공기관 사업정보<template v-if="posting?.institution?.baseYear"> · {{ posting.institution.baseYear }}년 기준</template></span></summary>
      <ul v-if="posting?.institution?.businesses?.length" class="ep__list">
        <li v-for="b in posting.institution.businesses" :key="b">{{ b }}</li>
      </ul>
      <p v-else :class="posting?.institution?.failed ? 'ep__fail' : 'mut'">{{ posting?.institution?.note || '—' }}</p>
    </details>
    <details class="ep__sec" open>
      <summary><strong>직무 역량</strong> <span class="mut">· 고용24 표준직무기술서(한국고용정보원) · 원문 그대로</span></summary>
      <CompetencyGroups :competencies="posting?.competencies" :max="4" />
    </details>
  </section>
</template>

<style scoped>
.ep { background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); padding: 14px; display: flex; flex-direction: column; gap: 10px; font-size: 13px; }
.ep h2 { font-size: 15px; }
.ep__sec { border-top: 1px solid var(--line); padding-top: 8px; }
.ep__sec summary { cursor: pointer; margin-bottom: 6px; }
.ep__list { margin: 0; padding-left: 18px; display: flex; flex-direction: column; gap: 2px; line-height: 1.5; }
.ep__fail { color: var(--wi); background: var(--ws); padding: 6px 10px; border-radius: var(--rs); margin: 4px 0 0; }
</style>
