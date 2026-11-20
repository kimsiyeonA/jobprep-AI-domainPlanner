<script setup>
// 04-3 공고 직접 추가: API에 없는 공고(잡코리아 · 사람인 · 기관 홈페이지 등)를 넣는다 → 저장(관심 공고에 추가)
// 탭: [직접 쓰기] [링크로 채우기] [PDF로 채우기] — 링크 · PDF 는 읽어서 칸을 채운 뒤 [직접 쓰기]로 돌아와 확인 · 수정 후 저장 (11/19)
import { computed, ref, watch } from 'vue'
import BaseModal from '@/components/common/BaseModal.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import { postingApi } from '@/services'
import { useCaseStore } from '@/store'
import { CAREER_OPTIONS, HIRE_TYPE_OPTIONS, NCS_OPTIONS, REGION_OPTIONS } from '@/utils/constants'
import { labelOf } from '@/utils/conditions'
import { todayYmd } from '@/utils/date'
import { deepClone } from '@/utils/clone'

const open = defineModel({ type: Boolean })
const props = defineProps({ posting: { type: Object, default: null } }) // 있으면 수정
const emit = defineEmits(['saved'])
const caseStore = useCaseStore()

const empty = () => ({ org: '', title: '', ncs: '', career: '신입', hireType: '', region: '', deadline: '', qualification: '', pref: '', srcUrl: '', importSource: '' })
const form = ref(empty())
const errors = ref({})
const saving = ref(false)
const serverError = ref('')

const tab = ref('write') // write | link | pdf
const link = ref('')
const reading = ref(false)
const importError = ref(null) // { code, message }
const imported = ref(null) // { source, filledBy, missing }

watch(open, (v) => {
  if (!v) return
  form.value = props.posting ? { ...empty(), ...deepClone(props.posting) } : empty()
  errors.value = {}
  serverError.value = ''
  tab.value = 'write'
  link.value = ''
  importError.value = null
  imported.value = null
})

const FIELD = { org: '기관명', title: '공고명', deadline: '마감일', region: '지역', career: '채용 구분', hireType: '고용 형태', ncs: '직무', qualification: '응시자격', pref: '우대사항' }
const auto = (k) => !!imported.value?.filledBy?.[k]

function applyImport(d) {
  const keep = form.value
  form.value = { ...empty(), ...Object.fromEntries(Object.entries(d.form).filter(([, v]) => v)), importSource: d.source }
  if (!form.value.srcUrl && keep.srcUrl) form.value.srcUrl = keep.srcUrl
  imported.value = d
  errors.value = {}
  tab.value = 'write'
}
async function readLink() {
  importError.value = null
  if (!/^https?:\/\//.test(link.value.trim())) return (importError.value = { code: 'BAD_URL', message: 'http:// 또는 https:// 로 시작하는 공고 주소를 넣어 주세요.' })
  reading.value = true
  try {
    applyImport(await postingApi.importUrl(link.value.trim()))
  } catch (e) {
    importError.value = { code: e.code, message: e.message }
  } finally {
    reading.value = false
  }
}
async function readPdf(ev) {
  const file = ev.target.files?.[0]
  ev.target.value = ''
  importError.value = null
  if (!file) return
  if (!/\.pdf$/i.test(file.name) || file.size > 10 * 1024 * 1024) return (importError.value = { code: 'BAD_FILE', message: 'PDF 파일만 올릴 수 있어요 (10MB 이하).' })
  reading.value = true
  try {
    const data = await new Promise((ok, bad) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = bad; r.readAsDataURL(file) })
    applyImport(await postingApi.importPdf(file.name, data))
  } catch (e) {
    importError.value = { code: e.code, message: e.message || '파일을 읽지 못했어요.' }
  } finally {
    reading.value = false
  }
}

const isEdit = computed(() => !!props.posting?.id)
// 한 번 저장을 눌러 오류가 보인 뒤에는, 고치는 즉시 오류 문구를 다시 계산한다
watch(form, () => Object.keys(errors.value).length && validate(), { deep: true })

function validate() {
  const f = form.value
  const e = {}
  if (!f.org.trim()) e.org = '기관명을 적어 주세요.'
  if (!f.title.trim()) e.title = '공고명을 적어 주세요.'
  if (!f.deadline) e.deadline = '마감일을 골라 주세요.'
  if (!f.srcUrl.trim()) { if (f.importSource !== 'pdf') e.srcUrl = '원문 공고 링크를 넣어 주세요. 나중에 다시 확인할 때 써요.' }
  else if (!/^https?:\/\//.test(f.srcUrl.trim())) e.srcUrl = 'http:// 또는 https:// 로 시작하는 주소를 넣어 주세요.'
  errors.value = e
  return !Object.keys(e).length
}

async function save() {
  if (!validate()) return
  saving.value = true
  serverError.value = ''
  try {
    const saved = await postingApi.saveManual({ ...form.value, srcUrl: form.value.srcUrl.trim(), ncsLabel: labelOf(NCS_OPTIONS, form.value.ncs), caseId: caseStore.current?.id })
    emit('saved', saved)
    open.value = false
  } catch (err) {
    serverError.value = err.message
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <BaseModal v-model="open" :title="isEdit ? '직접 추가한 공고 수정' : '공고 직접 추가'" width="680px">
    <div v-if="!isEdit" class="mf__tabs" role="tablist" aria-label="추가 방법">
      <button v-for="t in [{ k: 'write', l: '직접 쓰기' }, { k: 'link', l: '링크로 채우기' }, { k: 'pdf', l: 'PDF로 채우기' }]" :key="t.k" type="button" role="tab"
              :aria-selected="tab === t.k" class="mf__tab" :class="{ on: tab === t.k }" :disabled="reading" @click="tab = t.k; importError = null">{{ t.l }}</button>
    </div>

    <!-- 링크 · PDF: 읽어서 칸을 채운 뒤 [직접 쓰기] 탭에서 확인 -->
    <section v-if="tab === 'link' || tab === 'pdf'" class="mf__imp">
      <template v-if="tab === 'link'">
        <p class="sm mut">잡코리아 · 사람인 · 기관 채용 페이지의 공고 주소를 넣으면 내용을 읽어 칸을 채워요. 사이트가 외부에서 읽는 걸 막아 두었으면 읽을 수 없어요.</p>
        <div class="mf__row">
          <label for="mf-link" class="sr-only">공고 링크</label>
          <input id="mf-link" v-model="link" type="url" class="input" placeholder="https://www.saramin.co.kr/..." inputmode="url" :disabled="reading" @keydown.enter.prevent="readLink" />
          <BaseButton variant="primary" :loading="reading" @click="readLink">읽어서 채우기</BaseButton>
        </div>
      </template>
      <template v-else>
        <p class="sm mut">공고문 PDF(10MB 이하)를 올리면 글자를 읽어 칸을 채워요. 스캔한 이미지 PDF는 글자를 읽을 수 없어요.</p>
        <label class="mf__drop" :class="{ busy: reading }">
          <input type="file" accept="application/pdf,.pdf" class="sr-only" :disabled="reading" @change="readPdf" />
          <strong>PDF 파일 고르기</strong><span class="sm mut">눌러서 파일을 고르세요</span>
        </label>
      </template>
      <div v-if="reading" class="mf__reading" role="status"><span class="mf__spin" aria-hidden="true" /> 공고를 읽고 칸을 채우는 중이에요… (10초쯤)</div>
      <div v-if="importError" class="mf__fail" role="alert">
        <strong>{{ tab === 'link' ? '링크로는 읽을 수 없어요' : 'PDF를 읽을 수 없어요' }}</strong>
        <span>{{ importError.message }}</span>
        <span class="mf__failbtn">
          <BaseButton size="sm" @click="tab = 'write'; importError = null">직접 쓰기</BaseButton>
          <BaseButton v-if="tab === 'link'" size="sm" @click="tab = 'pdf'; importError = null">PDF로 채우기</BaseButton>
          <BaseButton v-else size="sm" @click="tab = 'link'; importError = null">링크로 채우기</BaseButton>
        </span>
      </div>
    </section>

    <form v-show="tab === 'write'" id="manual-form" class="mf" novalidate @submit.prevent="save">
      <p v-if="imported" class="mf__done sm" role="status">
        <strong>{{ imported.source === 'pdf' ? 'PDF' : '링크' }}에서 칸 {{ Object.keys(imported.filledBy).length }}개를 채웠어요.</strong>
        <span><span class="auto">자동</span> 표시 칸은 원문과 다를 수 있으니 확인하고 저장하세요.</span>
        <span v-if="imported.missing.length">못 찾은 칸: {{ imported.missing.map((k) => FIELD[k]).join(' · ') }} — 직접 채워 주세요.</span>
      </p>
      <p v-else class="sm mut">검색에 안 나오는 공고를 직접 넣어요. 저장하면 관심 공고에 들어가고, 계획·자소서를 똑같이 만들 수 있어요.</p>
      <p v-for="n in imported?.notes || []" :key="n" class="mf__warn sm" role="status">{{ n }}</p>

      <div class="mf__grid">
        <label class="f" :class="{ bad: errors.org }"><span>기관명 * <i v-if="auto('org')" class="auto">자동</i></span><input v-model="form.org" class="input" placeholder="예: 한국○○공단" /><small v-if="errors.org">{{ errors.org }}</small></label>
        <label class="f mf__wide" :class="{ bad: errors.title }"><span>공고명 * <i v-if="auto('title')" class="auto">자동</i></span><input v-model="form.title" class="input" placeholder="예: 2026년 하반기 체험형 인턴" /><small v-if="errors.title">{{ errors.title }}</small></label>
        <label class="f"><span>직무 <i v-if="auto('ncs')" class="auto">자동</i></span><select v-model="form.ncs" class="input"><option value="">선택 안 함</option><option v-for="o in NCS_OPTIONS" :key="o.value" :value="o.value">{{ o.label }}</option></select></label>
        <label class="f"><span>채용 구분 <i v-if="auto('career')" class="auto">자동</i></span><select v-model="form.career" class="input"><option v-for="o in CAREER_OPTIONS" :key="o.value">{{ o.label }}</option></select></label>
        <label class="f"><span>고용 형태 <i v-if="auto('hireType')" class="auto">자동</i></span><select v-model="form.hireType" class="input"><option value="">선택 안 함</option><option v-for="o in HIRE_TYPE_OPTIONS" :key="o.value">{{ o.label }}</option></select></label>
        <label class="f"><span>지역 <i v-if="auto('region')" class="auto">자동</i></span><select v-model="form.region" class="input"><option value="">선택 안 함</option><option v-for="r in REGION_OPTIONS" :key="r">{{ r }}</option></select></label>
        <label class="f" :class="{ bad: errors.deadline }"><span>마감일 * <i v-if="auto('deadline')" class="auto">자동</i></span><input v-model="form.deadline" type="date" class="input" :min="isEdit ? undefined : todayYmd()" /><small v-if="errors.deadline">{{ errors.deadline }}</small></label>
        <label class="f mf__wide"><span>응시자격 · 메모 <i v-if="auto('qualification')" class="auto">자동</i></span><textarea v-model="form.qualification" class="input" rows="4" placeholder="공고에 적힌 자격 요건, 제출 서류 등" /></label>
        <label class="f mf__wide"><span>우대사항 <i v-if="auto('pref')" class="auto">자동</i></span><textarea v-model="form.pref" class="input" rows="3" placeholder="공고에 적힌 우대 조건" /></label>
      </div>

      <!-- 원문 링크는 맨 아래: 다 적고 나서 출처를 붙이고 저장 -->
      <div class="mf__link" :class="{ bad: errors.srcUrl }">
        <label for="mf-url"><strong>원문 공고 링크 {{ form.importSource === 'pdf' ? '(없으면 비워도 돼요)' : '*' }}</strong></label>
        <input id="mf-url" v-model="form.srcUrl" type="url" class="input" placeholder="https://" inputmode="url" />
        <small v-if="errors.srcUrl">{{ errors.srcUrl }}</small>
        <span v-else class="sm mut">상세 화면의 [원문 보기]가 이 주소로 열려요.</span>
      </div>
      <p v-if="serverError" class="mf__err sm" role="alert">{{ serverError }}</p>
    </form>
    <template #footer>
      <span class="sm mut">* 필수 · 판정은 지금 고른 케이스와 비교해요</span>
      <BaseButton style="margin-left: auto" @click="open = false">취소</BaseButton>
      <BaseButton v-if="tab === 'write'" type="submit" form="manual-form" variant="primary" :loading="saving">{{ isEdit ? '수정 저장' : '저장 (관심 공고에 추가)' }}</BaseButton>
    </template>
  </BaseModal>
</template>

<style scoped>
.mf { display: flex; flex-direction: column; gap: 14px; }
.mf__grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; }
.mf__wide { grid-column: 1 / -1; }
.f { display: flex; flex-direction: column; gap: 6px; min-width: 0; }
.f > span { font-size: 12px; font-weight: 700; }
.mf__link { display: flex; flex-direction: column; gap: 6px; padding: 14px; border-radius: var(--rs); background: var(--sf2); border: 1px solid var(--line); }
.bad .input { border-color: var(--ei); }
.bad small, .mf__err { color: var(--ei); }
small { font-size: 12px; }
.mf__tabs { display: flex; gap: 4px; border-bottom: 1px solid var(--line); margin-bottom: 14px; }
.mf__tab { border: 0; background: none; padding: 10px 14px; cursor: pointer; color: var(--mut); border-bottom: 3px solid transparent; margin-bottom: -1px; font-weight: 700; }
.mf__tab.on { color: var(--aci); border-bottom-color: var(--ac); }
.mf__imp { display: flex; flex-direction: column; gap: 12px; }
.mf__row { display: flex; gap: 8px; }
.mf__row .input { flex: 1; min-width: 0; }
.mf__drop { display: flex; flex-direction: column; align-items: center; gap: 4px; padding: 28px; border: 2px dashed var(--line); border-radius: var(--r); cursor: pointer; background: var(--sf2); }
.mf__drop:hover { border-color: var(--ac); }
.mf__drop.busy { opacity: .6; cursor: progress; }
.mf__reading { display: flex; align-items: center; gap: 10px; color: var(--aci); font-weight: 700; }
.mf__spin { width: 20px; height: 20px; border-radius: 50%; border: 3px solid var(--acs); border-top-color: var(--ac); animation: mfspin .9s linear infinite; }
@keyframes mfspin { to { transform: rotate(360deg); } }
.mf__fail { display: flex; flex-direction: column; gap: 6px; padding: 12px 14px; border-radius: var(--rs); background: var(--ws); color: var(--wi); }
.mf__failbtn { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 4px; }
.mf__done { display: flex; flex-direction: column; gap: 2px; margin: 0; padding: 10px 12px; border-radius: var(--rs); background: var(--oks); color: var(--oki); }
.mf__warn { margin: 0; padding: 10px 12px; border-radius: var(--rs); background: var(--ws); color: var(--wi); }
.auto { font-style: normal; font-size: 10px; font-weight: 700; padding: 1px 6px; margin-left: 4px; border-radius: 999px; background: var(--acs); color: var(--aci); vertical-align: middle; }
</style>
