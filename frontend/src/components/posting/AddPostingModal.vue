<script setup>
// 06-1 비교할 공고 추가 팝업: 관심 공고 / 최근 검색 결과에서 고른다
import { computed, ref, watch } from 'vue'
import BaseModal from '@/components/common/BaseModal.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseChip from '@/components/common/BaseChip.vue'
import DdayBadge from '@/components/common/DdayBadge.vue'
import { daysLeft } from '@/utils/date'
import { MAX_COMPARE } from '@/utils/constants'

const open = defineModel({ type: Boolean })
const props = defineProps({ saved: Array, recent: Array, current: Array }) // current = 이미 비교 중인 id
const emit = defineEmits(['add'])

const tab = ref('saved')
const keyword = ref('')
const picked = ref([])
watch(open, (v) => v && (picked.value = []))

const room = computed(() => MAX_COMPARE - props.current.length)
const list = computed(() =>
  (tab.value === 'saved' ? props.saved : props.recent).filter((p) => !keyword.value || `${p.org} ${p.title}`.includes(keyword.value)),
)
const state = (p) => (props.current.includes(p.id) ? 'in' : daysLeft(p.deadline) < 0 ? 'old' : 'free')
function toggle(id) {
  if (picked.value.includes(id)) picked.value = picked.value.filter((x) => x !== id)
  else if (picked.value.length < room.value) picked.value = [...picked.value, id]
}
function confirm() {
  emit('add', picked.value)
  open.value = false
}
</script>

<template>
  <BaseModal v-model="open" title="비교할 공고 추가">
    <div class="apm">
      <div class="apm__tabs" role="tablist">
        <button type="button" role="tab" :aria-selected="tab === 'saved'" class="apm__tab" :class="{ on: tab === 'saved' }" @click="tab = 'saved'">관심 공고 {{ saved.length }}</button>
        <button type="button" role="tab" :aria-selected="tab === 'recent'" class="apm__tab" :class="{ on: tab === 'recent' }" @click="tab = 'recent'">최근 검색 결과 {{ recent.length }}</button>
      </div>
      <label for="apm-q" class="sr-only">검색</label>
      <input id="apm-q" v-model="keyword" class="input" placeholder="기관명·공고명으로 찾기" />
      <ul class="apm__list">
        <li v-for="p in list" :key="p.id">
          <label class="apm__row" :class="{ dim: state(p) !== 'free', on: picked.includes(p.id) }">
            <input type="checkbox" :checked="state(p) === 'in' || picked.includes(p.id)" :disabled="state(p) !== 'free'" @change="toggle(p.id)" />
            <span class="apm__txt"><span class="sm mut">{{ p.org }}</span><br /><strong>{{ p.title }}</strong><br /><span class="sm mut">{{ p.region }} · {{ p.career }}</span></span>
            <BaseChip v-if="state(p) === 'in'">비교 중</BaseChip>
            <BaseChip v-if="state(p) === 'old'">마감</BaseChip>
            <DdayBadge :deadline="p.deadline" />
          </label>
        </li>
      </ul>
    </div>
    <template #footer>
      <span class="sm mut">한 번에 최대 {{ MAX_COMPARE }}건 · 지금 {{ current.length }}건 + 선택 {{ picked.length }}건</span>
      <BaseButton style="margin-left: auto" @click="open = false">취소</BaseButton>
      <BaseButton variant="primary" :disabled="!picked.length" @click="confirm">{{ picked.length }}건 추가</BaseButton>
    </template>
  </BaseModal>
</template>

<style scoped>
.apm { display: flex; flex-direction: column; gap: 10px; }
.apm__tabs { display: flex; gap: 4px; }
.apm__tab { padding: 6px 12px; border: 1px solid var(--line); border-radius: var(--rs); background: var(--sf); cursor: pointer; }
.apm__tab.on { background: var(--acs); border-color: var(--ac); color: var(--aci); font-weight: 700; }
.apm__list { list-style: none; margin: 0; padding: 0; }
.apm__row { display: flex; gap: 12px; align-items: center; padding: 12px 4px; border-top: 1px solid var(--line); cursor: pointer; }
.apm__row.dim { opacity: .55; }
.apm__row.on { background: var(--acs); }
.apm__txt { flex: 1; min-width: 0; }
</style>
