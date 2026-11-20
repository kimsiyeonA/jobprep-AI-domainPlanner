<script setup>
import EmptyState from '@/components/common/EmptyState.vue'
import BaseButton from '@/components/common/BaseButton.vue'
</script>

<template>
  <div class="page page--narrow">
    <EmptyState title="없는 페이지예요" desc="주소를 확인하거나 홈으로 돌아가 주세요."><BaseButton variant="primary" to="/">홈으로</BaseButton></EmptyState>
  </div>
</template>
