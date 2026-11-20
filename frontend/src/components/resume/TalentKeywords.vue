<script setup>
// 10-2 오른쪽: 인재상 키워드
// - 공고가 원하는 키워드: 우대사항·응시자격·직무기술서 원문에서 뽑은 말 (원문 표현 그대로, 출처 표시)
// - 내 키워드: 내가 생각하는 나의 강점 (직접 입력)
// 겹치는 말은 표시하고, 11 자소서 검토의 근거로 함께 넘긴다
import { computed, onMounted, ref } from 'vue'
import { resumeApi } from '@/services'
import TagInput from '@/components/common/TagInput.vue'
import BaseChip from '@/components/common/BaseChip.vue'

const props = defineProps({ resumeId: [Number, String], locked: Boolean })
const wanted = ref([])
const mine = ref([])
const loaded = ref(false)

onMounted(async () => {
  const t = await resumeApi.talent(props.resumeId)
  wanted.value = t.wanted
  mine.value = t.mine
  loaded.value = true
})
async function updateMine(v) {
  mine.value = v
  await resumeApi.saveMine(props.resumeId, v)
}
// 부분일치로 겹침 판단 (예: '전산' ↔ 'OA·전산 활용')
const matched = (w) => mine.value.some((m) => w.text.includes(m) || m.includes(w.text))
const notCovered = computed(() => wanted.value.filter((w) => !matched(w)))
</script>

<template>
  <section class="tk" aria-label="인재상 키워드">
    <h2>인재상 키워드</h2>
    <div>
      <h3 class="sm">이 공고가 원하는 키워드</h3>
      <ul class="tk__list">
        <li v-for="w in wanted" :key="w.text">
          <BaseChip :tone="matched(w) ? 'ok' : 'neutral'">{{ matched(w) ? '✓ ' : '' }}{{ w.text }}</BaseChip>
          <span class="sm mut">{{ w.src }}</span>
        </li>
      </ul>
      <p class="sm mut">우대사항·응시자격·직무기술서 원문에서 뽑았어요. 기관이 따로 밝힌 ‘인재상’ 자료는 API에 없어요.</p>
    </div>
    <div>
      <h3 class="sm">내가 생각하는 키워드</h3>
      <TagInput v-if="!locked" :model-value="mine" label="내 키워드" placeholder="예: 민원 응대" @update:model-value="updateMine" />
      <div v-else class="tk__ro"><BaseChip v-for="m in mine" :key="m" tone="acc">{{ m }}</BaseChip></div>
    </div>
    <p v-if="loaded && notCovered.length" class="tk__tip sm">아직 안 드러난 키워드: <strong>{{ notCovered.map((w) => w.text).join(', ') }}</strong> — 본문에 경험으로 녹여 보세요. 검토 때 근거로 함께 봐요.</p>
  </section>
</template>

<style scoped>
.tk { background: var(--sf); border: 1px solid var(--line); border-radius: var(--r); padding: 16px; display: flex; flex-direction: column; gap: 12px; }
.tk h2 { font-size: 15px; }
.tk h3 { margin: 0 0 6px; font-family: var(--font-body); }
.tk__list { list-style: none; margin: 0 0 4px; padding: 0; display: flex; flex-direction: column; gap: 6px; }
.tk__list li { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.tk__ro { display: flex; flex-wrap: wrap; gap: 6px; }
.tk__tip { background: var(--ws); color: var(--wi); border-radius: var(--rs); padding: 10px 12px; }
</style>
