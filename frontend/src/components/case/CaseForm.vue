<script setup>
// 02 케이스 편집 폼 (v-model = 케이스 객체)
import { ref } from 'vue'
import ToggleChips from '@/components/common/ToggleChips.vue'
import TagInput from '@/components/common/TagInput.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import { CAREER_OPTIONS, HIRE_TYPE_OPTIONS, NCS_OPTIONS, REGION_OPTIONS } from '@/utils/constants'

const model = defineModel({ type: Object, required: true })
defineProps({ saving: Boolean, mode: { type: String, default: 'edit' } }) // new | edit
const emit = defineEmits(['save', 'cancel', 'search', 'remove'])

const regionPick = ref('')
function addRegion() {
  if (regionPick.value && !model.value.regions.includes(regionPick.value)) model.value.regions.push(regionPick.value)
  regionPick.value = ''
}
</script>

<template>
  <form class="cf" @submit.prevent="emit('save')">
    <div class="cf__head">
      <h2>{{ mode === 'new' ? '새 케이스 추가' : '케이스 편집' }}</h2>
      <span v-if="model.updatedAt" class="sm mut">마지막 저장 {{ model.updatedAt }}</span>
    </div>
    <label class="cf__f"><span class="cf__l">이름</span><input v-model="model.name" class="input" required /></label>

    <div class="cf__grid">
      <label class="cf__f">
        <span class="cf__l">직무 (NCS 대분류)</span>
        <select v-model="model.ncs" class="input">
          <option value="">전체</option>
          <option v-for="o in NCS_OPTIONS" :key="o.value" :value="o.value">{{ o.label }}</option>
        </select>
      </label>
      <div class="cf__f">
        <span class="cf__l">채용 구분</span>
        <ToggleChips v-model="model.careers" :options="CAREER_OPTIONS" label="채용 구분" />
        <span class="sm mut">고른 것만 찾아요 · 여러 개 고를 수 있어요 · 안 고르면 상관없음</span>
      </div>
      <div class="cf__f">
        <label for="cf-region" class="cf__l">지역</label>
        <select id="cf-region" v-model="regionPick" class="input" @change="addRegion">
          <option value="">지역 추가…</option>
          <option v-for="r in REGION_OPTIONS" :key="r" :value="r">{{ r }}</option>
        </select>
        <div v-if="model.regions.length" class="cf__chips" aria-label="고른 지역">
          <span v-for="r in model.regions" :key="r" class="cf__chip">{{ r }}<button type="button" :aria-label="`${r} 삭제`" @click="model.regions = model.regions.filter((x) => x !== r)">✕</button></span>
        </div>
        <span v-else class="sm mut">안 고르면 전국</span>
      </div>
      <div class="cf__f">
        <span class="cf__l">고용 형태</span>
        <ToggleChips v-model="model.hireTypes" :options="HIRE_TYPE_OPTIONS" label="고용 형태" />
        <span class="sm mut">안 고르면 상관없음</span>
      </div>
      <label class="cf__f">
        <span class="cf__l">마감 여유</span>
        <span class="cf__inline"><input v-model.number="model.minDays" type="number" min="0" class="input cf__num" /> 일 이상 남은 공고</span>
      </label>
      <div class="cf__f">
        <span class="cf__l">관심 키워드</span>
        <TagInput v-model="model.keywords" label="관심 키워드" />
        <span class="sm mut">공고명·응시자격·우대사항에 하나라도 들어 있는 공고만 불러와요 (부분일치)</span>
      </div>
      <label class="cf__f">
        <span class="cf__l">희망 급여 <span class="sm mut">(선택)</span></span>
        <span class="cf__inline"><input v-model.number="model.salary" type="number" min="0" step="100" class="input cf__num" placeholder="3000" /> 만 원 이상</span>
        <span class="sm mut">공공기관 채용정보에 급여가 없어 판정에서는 빠져요. 공고 상세에 ‘확인 불가’로 함께 보여 줘요.</span>
      </label>
      <div class="cf__f">
        <span class="cf__l">보유 기술</span>
        <TagInput v-model="model.skills" label="보유 기술" />
        <span class="sm mut">직무기술서 지식·기술과 비교해요</span>
      </div>
      <label class="cf__f">
        <span class="cf__l">학력</span>
        <select v-model="model.education" class="input"><option>고졸</option><option>전문학사</option><option>학사</option></select>
      </label>
    </div>

    <p class="soft sm cf__note"><strong>결과가 0건이면</strong> <span class="mut">자동으로 넓히지 않고, 어떤 조건을 바꿀지 팝업으로 물어봐요 (직무 · 채용 구분 · 지역 · 고용 형태 · 마감 여유 · 키워드).</span></p>

    <div class="cf__act">
      <BaseButton type="submit" variant="primary" :loading="saving">{{ mode === 'new' ? '새 케이스 저장' : '저장' }}</BaseButton>
      <template v-if="mode === 'new'">
        <BaseButton @click="emit('cancel')">취소</BaseButton>
      </template>
      <template v-else>
        <BaseButton @click="emit('search')">이 조건으로 찾기</BaseButton>
        <BaseButton variant="danger" class="cf__del" @click="emit('remove')">케이스 삭제</BaseButton>
      </template>
    </div>
  </form>
</template>

<style scoped>
.cf { background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); padding: 24px; display: flex; flex-direction: column; gap: 18px; }
.cf__head { display: flex; justify-content: space-between; flex-wrap: wrap; gap: 8px; align-items: center; }
.cf__head h2 { font-size: 18px; }
.cf__grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 18px; }
.cf__f { display: flex; flex-direction: column; gap: 6px; }
.cf__l { font-weight: 700; }
.cf__inline { display: flex; gap: 8px; align-items: center; }
.cf__num { width: 90px; }
.cf__note { border-radius: var(--rs); padding: 12px 14px; }
.cf__act { display: flex; flex-wrap: wrap; gap: 8px; }
.cf__del { margin-left: auto; }
.cf__chips { display: flex; flex-wrap: wrap; gap: 6px; }
.cf__chip { display: inline-flex; align-items: center; gap: 2px; padding: 2px 4px 2px 10px; border-radius: 999px; background: var(--acs); color: var(--aci); font-size: 12px; }
.cf__chip button { border: 0; background: transparent; color: inherit; cursor: pointer; padding: 2px 6px; }
</style>
