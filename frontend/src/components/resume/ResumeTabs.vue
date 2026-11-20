<script setup>
// 지원서 하나 안의 탭: 자소서 작성 | 최종 확인 | 면접 준비 (+ 경로)
import { computed } from 'vue'
import TabNav from '@/components/common/TabNav.vue'
import DdayBadge from '@/components/common/DdayBadge.vue'
const props = defineProps({ resume: Object, active: String })
const tabs = computed(() => [
  { key: 'write', label: '자소서 작성', to: { name: 'resume-write', params: { id: props.resume.id } } },
  { key: 'final', label: '최종 확인', to: { name: 'resume-final', params: { id: props.resume.id } } },
  { key: 'interview', label: '면접 준비', to: { name: 'interview', params: { id: props.resume.id } } },
].map((t) => ({
  ...t,
  active: t.key === props.active,
  // 제출 완료면 '자소서 작성'을 잠근다 (최종 확인에서 제출 완료를 해제하면 다시 열림)
  disabled: t.key === 'write' && props.resume.status === 'submitted',
  hint: '제출 완료된 자소서는 잠겨 있어요. 최종 확인에서 제출 완료를 해제하면 고칠 수 있어요.',
})))
</script>

<template>
  <div class="rt">
    <nav aria-label="경로" class="sm"><RouterLink to="/resumes">내 자소서</RouterLink> <span class="mut">›</span> {{ resume.org }} · {{ resume.title }}</nav>
    <DdayBadge :deadline="resume.deadline" chip />
    <TabNav :tabs="tabs" label="이 지원서" />
    <div class="rt__right"><slot /></div>
  </div>
</template>

<style scoped>
.rt { padding: 14px 24px; background: var(--sf); border-bottom: 1px solid var(--line); display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
.rt__right { margin-left: auto; display: flex; gap: 10px; align-items: center; }
</style>
