<script setup>
// 07 오른쪽: Agent 일정 제안. 마감일에서 거꾸로 자소서 시작·마감을 잡고, 왜 그렇게 잡았는지 보여 준다
import { ref } from 'vue'
import BaseButton from '@/components/common/BaseButton.vue'
import { planApi } from '@/services'
import { mmdd } from '@/utils/date'

const props = defineProps({ postingId: String, planId: [Number, String], deadline: String })
const emit = defineEmits(['apply'])
const loading = ref(false)
const result = ref(null)
const error = ref('')

async function ask() {
  loading.value = true
  error.value = ''
  try {
    result.value = await planApi.suggest(props.postingId, props.planId)
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}
function apply() {
  emit('apply', result.value.steps)
  result.value = null
}
</script>

<template>
  <section class="ss">
    <h2>Agent 일정 제안</h2>
    <p class="sm mut">마감일({{ mmdd(deadline) }})에서 거꾸로 계산해서 자소서를 언제 시작하고 끝낼지 제안해요. 문항 수, 다른 계획, Google 일정도 함께 봐요.</p>
    <BaseButton v-if="!result" :loading="loading" @click="ask">마감일 기준으로 제안받기</BaseButton>
    <p v-if="error" class="sm err" role="alert">{{ error }}</p>
    <template v-if="result">
      <ol class="ss__steps">
        <li v-for="s in result.steps" :key="s.id"><strong>{{ s.name }}</strong> <span class="mut">{{ mmdd(s.start) }}{{ s.end !== s.start ? ` ~ ${mmdd(s.end)}` : '' }}</span></li>
      </ol>
      <div class="ss__why">
        <strong class="sm">이렇게 잡은 이유</strong>
        <ul class="sm"><li v-for="(r, i) in result.reasons" :key="i">{{ r }}</li></ul>
      </div>
      <div class="ss__act">
        <BaseButton variant="primary" @click="apply">이대로 적용</BaseButton>
        <BaseButton @click="result = null">닫기</BaseButton>
      </div>
      <p class="sm mut">적용하면 왼쪽 단계 표가 바뀌어요. 저장해야 확정돼요.</p>
    </template>
  </section>
</template>

<style scoped>
.ss { background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); padding: 16px; display: flex; flex-direction: column; gap: 10px; }
.ss h2 { font-size: 15px; }
.ss__steps { margin: 0; padding-left: 18px; display: flex; flex-direction: column; gap: 4px; }
.ss__why { background: var(--sf2); border-radius: var(--rs); padding: 10px 12px; }
.ss__why ul { margin: 6px 0 0; padding-left: 16px; display: flex; flex-direction: column; gap: 4px; }
.ss__act { display: flex; gap: 6px; }
.err { color: var(--ei); }
</style>
