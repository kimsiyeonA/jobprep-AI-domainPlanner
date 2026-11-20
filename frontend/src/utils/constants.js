// 화면에서 쓰는 선택지. 코드값은 재정경제부 채용정보 코드 정의서 v1.2 와 같다 (backend/app/tools/data/codes.json).

export const NCS_OPTIONS = [
  { value: 'R600001', label: '사업관리' },
  { value: 'R600002', label: '경영·회계·사무' },
  { value: 'R600003', label: '금융·보험' },
  { value: 'R600004', label: '교육·자연·사회과학' },
  { value: 'R600005', label: '법률·경찰·소방·교도·국방' },
  { value: 'R600006', label: '보건·의료' },
  { value: 'R600007', label: '사회복지·종교' },
  { value: 'R600008', label: '문화·예술·디자인·방송' },
  { value: 'R600009', label: '운전·운송' },
  { value: 'R600010', label: '영업판매' },
  { value: 'R600011', label: '경비·청소' },
  { value: 'R600012', label: '이용·숙박·여행·오락·스포츠' },
  { value: 'R600013', label: '음식서비스' },
  { value: 'R600014', label: '건설' },
  { value: 'R600015', label: '기계' },
  { value: 'R600016', label: '재료' },
  { value: 'R600017', label: '화학' },
  { value: 'R600018', label: '섬유·의복' },
  { value: 'R600019', label: '전기·전자' },
  { value: 'R600020', label: '정보통신' },
  { value: 'R600021', label: '식품가공' },
  { value: 'R600022', label: '인쇄·목재·가구·공예' },
  { value: 'R600023', label: '환경·에너지·안전' },
  { value: 'R600024', label: '농림어업' },
  { value: 'R600025', label: '연구' },
]

export const CAREER_OPTIONS = [
  { value: 'R2010', label: '신입' },
  { value: 'R2030', label: '신입+경력' },
  { value: 'R2020', label: '경력' },
]

export const HIRE_TYPE_OPTIONS = [
  { value: 'R1010', label: '정규직' },
  { value: 'R1020', label: '계약직' },
  { value: 'R1030', label: '무기계약직' },
  { value: 'R1040', label: '비정규직' },
  { value: 'R1050', label: '청년인턴' },
  { value: 'R1060', label: '청년인턴(체험형)' },
  { value: 'R1070', label: '청년인턴(채용형)' },
]

// 이름으로 보낸다 (백엔드 codes.json 이 코드로 바꿈). '전국' = 지역 조건 없음
export const REGION_OPTIONS = [
  '전국', '서울', '인천', '대전', '대구', '부산', '광주', '울산', '경기', '강원', '충남', '충북', '경북', '경남', '전남', '전북', '제주', '세종', '해외',
]

export const DEADLINE_OPTIONS = [3, 7, 14]

export const MAX_CASES = 4
export const MAX_COMPARE = 4
export const MAX_REPLAN = 3

// 상단 메뉴 (section 값은 router meta.section 과 같다)
export const NAV_ITEMS = [
  { section: 'home', label: '홈', to: '/' },
  { section: 'postings', label: '공고', to: '/search' },
  { section: 'saved', label: '관심 공고', to: '/saved' },
  { section: 'plans', label: '지원 계획', to: '/calendar' },
  { section: 'resumes', label: '자소서', to: '/resumes' },
  { section: 'logs', label: '실행 로그', to: '/logs' },
  { section: 'status', label: '서비스 상태', to: '/status' },
]
