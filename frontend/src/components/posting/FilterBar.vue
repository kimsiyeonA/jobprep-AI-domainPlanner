<script setup>
// 04-1 위쪽 조건 줄: 클릭으로 조건을 바꾸고 [다시 찾기]
import { computed } from 'vue'
import FilterDropdown from './FilterDropdown.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import { CAREER_OPTIONS, DEADLINE_OPTIONS, HIRE_TYPE_OPTIONS, NCS_OPTIONS, REGION_OPTIONS } from '@/utils/constants'
import { labelOf } from '@/utils/conditions'

const model = defineModel({ type: Object, required: true })
defineProps({ relaxedRegion: Boolean, running: Boolean })
const emit = defineEmits(['rerun', 'reset'])

const set = (key) => (v) => (model.value = { ...model.value, [key]: v })
const ncsArr = computed({ get: () => (model.value.ncs ? [model.value.ncs] : []), set: (v) => set('ncs')(v.at(-1) ?? '') })
const sum = {
  ncs: computed(() => labelOf(NCS_OPTIONS, model.value.ncs) || '전체'),
  careers: computed(() => model.value.careers.map((v) => labelOf(CAREER_OPTIONS, v)).join('·') || '전체'),
  regions: computed(() => model.value.regions.join('·') || '전국'),
  hireTypes: computed(() => model.value.hireTypes.map((v) => labelOf(HIRE_TYPE_OPTIONS, v)).join('·') || '전체'),
}
</script>

<template>
  <div class="fb">
    <FilterDropdown v-model="ncsArr" label="직무" :options="NCS_OPTIONS" :summary="sum.ncs.value" />
    <FilterDropdown :model-value="model.careers" label="채용 구분" :options="CAREER_OPTIONS" :summary="sum.careers.value" @update:model-value="set('careers')($event)" />
    <FilterDropdown :model-value="model.regions" label="지역" :options="REGION_OPTIONS" :summary="sum.regions.value" :warn="relaxedRegion" @update:model-value="set('regions')($event)" />
    <FilterDropdown :model-value="model.hireTypes" label="고용 형태" :options="HIRE_TYPE_OPTIONS" :summary="sum.hireTypes.value" @update:model-value="set('hireTypes')($event)" />
    <FilterDropdown :model-value="model.minDays" single label="마감" :options="DEADLINE_OPTIONS.map((d) => ({ value: d, label: `${d}일 이상` }))" :summary="`${model.minDays}일+`" @update:model-value="set('minDays')($event)" />
    <BaseButton variant="ghost" @click="emit('reset')">초기화</BaseButton>
    <BaseButton variant="primary" :loading="running" @click="emit('rerun')">다시 찾기</BaseButton>
  </div>
</template>

<style scoped>
.fb { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
</style>
