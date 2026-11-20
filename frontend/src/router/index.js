import { createRouter, createWebHistory } from 'vue-router'

// meta.section: 상단 메뉴에서 어떤 항목을 켤지 (AppHeader 가 사용)
// meta.showCase: 헤더 오른쪽 '케이스 ▾' 표시 여부 (검색 관련 화면만)
// 화면 번호는 목업 보드 번호와 같다
const routes = [
  { path: '/login', name: 'login', component: () => import('@/views/LoginView.vue'), meta: { layout: 'blank', public: true, title: '로그인' } },
  { path: '/', name: 'home', component: () => import('@/views/HomeView.vue'), meta: { section: 'home', showCase: true, title: '홈' } }, // 01

  // 공고
  { path: '/cases', name: 'cases', component: () => import('@/views/CaseView.vue'), meta: { section: 'postings', showCase: true, title: '조건 케이스' } }, // 02
  { path: '/search', name: 'search', component: () => import('@/views/SearchView.vue'), meta: { section: 'postings', showCase: true, title: '공고 찾기' } }, // 03
  { path: '/postings', name: 'search-result', component: () => import('@/views/SearchResultView.vue'), meta: { section: 'postings', showCase: true, title: '검색 결과' } }, // 04-1
  { path: '/postings/:id', name: 'posting-detail', component: () => import('@/views/PostingDetailView.vue'), props: true, meta: { section: 'postings', showCase: true, title: '공고 상세' } }, // 05

  // 관심 공고
  { path: '/saved', name: 'saved', component: () => import('@/views/SavedPostingsView.vue'), meta: { section: 'saved', showCase: true, title: '관심 공고' } }, // 04-2
  { path: '/compare', name: 'compare', component: () => import('@/views/CompareView.vue'), meta: { section: 'saved', showCase: true, title: '공고 비교' } }, // 06 (+06-1 팝업)

  // 지원 계획
  { path: '/calendar', name: 'calendar', component: () => import('@/views/CalendarView.vue'), meta: { section: 'plans', title: '캘린더' } }, // 08
  { path: '/calendar/gantt', name: 'gantt', component: () => import('@/views/GanttView.vue'), meta: { section: 'plans', title: '간트 일정' } }, // 09
  { path: '/plans/new', name: 'plan-new', component: () => import('@/views/PlanEditView.vue'), meta: { section: 'plans', title: '새 지원 계획' } }, // 07
  { path: '/plans/:id', name: 'plan-edit', component: () => import('@/views/PlanEditView.vue'), props: true, meta: { section: 'plans', title: '지원 계획 편집' } }, // 07

  // 자소서
  { path: '/resumes', name: 'resumes', component: () => import('@/views/ResumeListView.vue'), meta: { section: 'resumes', title: '내 자소서' } }, // 10-1
  { path: '/resumes/:id', name: 'resume-write', component: () => import('@/views/ResumeWriteView.vue'), props: true, meta: { section: 'resumes', title: '문항별 작성' } }, // 10-2
  { path: '/resumes/:id/items/:itemId/review', name: 'resume-review', component: () => import('@/views/ResumeReviewView.vue'), props: true, meta: { section: 'resumes', title: '자소서 검토' } }, // 11
  { path: '/resumes/:id/final', name: 'resume-final', component: () => import('@/views/ResumeFinalView.vue'), props: true, meta: { section: 'resumes', title: '최종 확인' } }, // 11-2
  { path: '/resumes/:id/interview', name: 'interview', component: () => import('@/views/InterviewView.vue'), props: true, meta: { section: 'resumes', title: '면접 준비' } }, // 12

  // 공통
  { path: '/logs/:runId?', name: 'logs', component: () => import('@/views/RunLogView.vue'), props: true, meta: { section: 'logs', title: '실행 로그' } }, // 13
  { path: '/settings', name: 'settings', component: () => import('@/views/SettingsView.vue'), meta: { section: 'settings', title: '설정' } }, // 14
  { path: '/status', name: 'status', component: () => import('@/views/ServiceStatusView.vue'), meta: { section: 'status', title: '서비스 상태' } }, // 15

  { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('@/views/NotFoundView.vue'), meta: { title: '없는 페이지' } },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 }),
})

// 로그인한 사람만 (11/20) — 처음 한 번 /auth/me 로 확인하고, 아니면 로그인 화면으로 (보던 주소는 next 로)
router.beforeEach(async (to) => {
  const { useAuthStore } = await import('@/store')
  const auth = useAuthStore()
  const user = await auth.load()
  if (to.meta.public) return user && to.name === 'login' ? (to.query.next || '/') : true
  if (!user) return { name: 'login', query: { next: to.fullPath } }
  return true
})

router.afterEach((to) => {
  document.title = to.meta.title ? `${to.meta.title} · 취업준비 플래너` : '취업준비 플래너'
})

export default router
