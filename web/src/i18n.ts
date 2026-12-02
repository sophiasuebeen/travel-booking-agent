import { createContext, useContext } from 'react'

export type Lang = 'ko' | 'en'

const ko = {
  tagline: '유학생 입국 일정 플래너 · 인천 → 미국 캠퍼스',
  greeting:
    '안녕하세요! 학교 입주일에 맞춰 미국 도착 일정을 짜 드릴게요.\n' +
    '오른쪽에서 입주일을 고르거나, 여기에 "UCLA, 1월 18일 입주, 캐리어 2개"처럼 말해 주세요.',
  noReply: '(응답 없음)',
  busy: 'AI가 잠시 바빠요. 같은 메시지를 한 번 더 보내 주세요.',
  error: '문제가 생겼어요. 잠시 후 다시 시도해 주세요.',
  pickOption: (n: number) => `${n}번으로 할게요`,
  planTitle: '도착 플랜',
  hotelsTitle: '입주 전 호텔',
  flightsTitle: '항공편 후보',
  accessCode: '접속 코드를 입력해 주세요',
  confirm: '확인',
  // chat
  message: '메시지',
  chatPlaceholder: '예: UCLA, 1월 18일 오전 10시 입주, 캐리어 2개',
  send: '보내기',
  thinking: '찾아보는 중…',
  // flights
  nonstop: '직항',
  stops: (n: number, via: string) => `경유 ${n}회 · ${via}`,
  preferredTag: '선호 항공사',
  departs: (code: string) => `${code} 출발 (한국 시각)`,
  arrives: (code: string) => `${code} 도착 (현지 시각)`,
  ticketAndNights: (ticket: string, nights: number) => `항공권 ${ticket} · 호텔 ${nights}박`,
  estTotal: (total: string) => `예상 총 ${total}`,
  // hotels and ride
  walk: (min: number | null, rating: number | null) =>
    `학교까지 도보 ${min ?? '?'}분${rating ? ` · 평점 ${rating}` : ''}`,
  perNight: (nightly: string, nights: number) => `${nightly} × ${nights}박`,
  rideTitle: (vehicle: string) => `공항 이동 · ${vehicle}`,
  rideTime: (min: number, lateNight: boolean) => `약 ${min}분${lateNight ? ' · 심야 할증 가능' : ''}`,
  longTransfer: '학교까지 먼 거리예요. 공항 셔틀버스가 보통 훨씬 저렴해요.',
  rideEstimateNote: '실시간 요금이 아닌 추정 범위예요.',
  // plan
  landAt: (code: string) => `${code} 도착`,
  localTimeLabel: (t: string) => `${t} 현지 시각`,
  rideTo: (vehicle: string) => `${vehicle}로 이동`,
  rideToDetail: (where: string | null, range: string) => `${where ?? '학교'}까지 · ${range}`,
  minutesAbout: (min: number) => `약 ${min}분`,
  hotelNights: (nights: number, total: string) => `${nights}박 · ${total}`,
  moveIn: '기숙사 입주',
  estTotalCost: '예상 총비용',
  breakdown: (flight: string, hotel: string, ride: string) => `항공 ${flight} + 호텔 ${hotel} + 이동 ~${ride}`,
  viewFlight: '항공권 보기',
  viewHotel: '호텔 보기',
  openUber: 'Uber 열기',
  bookingNote: '예약은 각 판매처에서 직접 해요. 가격은 바뀔 수 있어요.',
  // confirm, my trips, calendar
  confirmPlan: '이 일정으로 확정',
  confirming: '저장하는 중…',
  confirmFailed: '저장하지 못했어요. 잠시 후 다시 눌러 주세요.',
  planNotSaved: '플랜이 서버에 저장되지 않아 확정할 수 없어요. 채팅에서 호텔을 다시 골라 주세요.',
  savedToast: '내 일정에 저장했어요!',
  myTrips: '내 일정',
  newPlan: '도착 플랜 만들기',
  loadingTrips: '일정을 불러오는 중…',
  moveInOn: (when: string) => `${when} 입주`,
  showPlan: '일정 자세히 보기',
  hidePlan: '접기',
  addToApple: 'Apple 캘린더',
  addToGoogle: 'Google 캘린더',
  calendarNote: 'Apple 캘린더 파일에는 항공편·이동·호텔·입주가 모두 들어가고, 출발 3시간 전과 입주 하루 전에 알림이 와요. Google 링크는 항공편 하나만 추가해요.',
  removeTrip: '목록에서 지우기',
  // nav and landing
  navHome: '홈',
  navNewPlan: '새 플랜',
  navAbout: '서비스 소개',
  heroEyebrow: '유학생 도착 플래너',
  heroTitle: '도착부터 move‑in까지,\n말만 하면 알아서.', // U+2011: never break inside move-in
  heroBody: '항공편, 호텔, 공항 이동까지.\n학교 일정에 맞춘 플랜 하나.',
  start: '시작하기',
  planCta: '플랜 만들기',
  editorialNote: '시험기간에도\n언제든',
  editorialTitle: '공항에서 기숙사 문 앞까지,\n일정 하나로.',
  editorialBody:
    '항공권만 싸게 찾는 게 아니에요. move-in 날짜와 캐리어 개수에 맞춰 호텔이 몇 박 필요한지, 공항에서 뭘 타야 하는지 총비용으로 한 번에 정리해드려요.',
  cardSchool: '기준은 항공편이\n아니라 학교 일정',
  cardBags: '캐리어 개수까지\n이동 계획에 넣어요',
  cardTotal: '총비용은\n얼마일까?',
  cardTotalExample: '예시',
  cardTotalBreakdown: '항공 + 호텔 1박 + 이동',
  cardFirstDay: '미국 첫날도\n헤매지 않게',
  ctaTitle: '곧 들어가요?\n지금 말해주세요.',
  ctaLabel: '어떻게 들어가는지 말해주세요',
  ctaPlaceholder: '1월 중순에 뉴욕 가. 기숙사는 17일부터',
  // route banner
  planEyebrow: '새 도착 플랜',
  term: (month: number, year: number) => `${month <= 5 ? '봄학기' : month <= 7 ? '여름학기' : '가을학기'} ${year}`,
  bannerAsk: '어디로, 언제 가요?',
  bannerSchoolOnly: (school: string) => `${school}로, 언제 가요?`,
  bannerTrip: (school: string, day: string) => `${school}로, ${day}`,
  bannerDone: (day: string, school: string) => `다 준비됐어요. ${day}, ${school}에서 만나요.`,
  bannerSub: '질문 4개에 답하면 공항부터 기숙사 문 앞까지 이어져요.',
  monthDay: (d: Date) => `${d.getMonth() + 1}월 ${d.getDate()}일`,
  editChip: (label: string) => `${label} 수정하기`,
  // step form
  stepOf: (n: number, total: number) => `${n} / ${total}`,
  questions: [
    { title: '어느 학교로 가요?', sub: '학교 위치로 공항에서 이동하는 시간을 계산해요.' },
    { title: '기숙사 입주는 언제예요?', sub: '입주일에 맞춰 도착하면 호텔비를 아낄 수 있어요.' },
    { title: '언제 출발할 수 있어요?', sub: '' },
    { title: '짐과 항공편 취향은요?', sub: '없으면 그대로 두세요. 총비용이 제일 싼 걸로 찾아요.' },
  ],
  next: '다음',
  nextWith: (label: string) => `${label} · 다음`,
  pickDateFirst: '날짜를 골라주세요',
  back: '← 이전',
  backToResults: '결과로 돌아가기',
  bagHint: (n: number, xl: boolean) =>
    xl ? `캐리어 ${n}개면 트렁크가 큰 UberXL로 계산해요.` : `캐리어 ${n}개면 일반 UberX로 충분해요.`,
  searchingTitle: '항공편 · 호텔 · 이동비를\n합쳐서 계산하는 중이에요',
  otherFlights: '다른 항공편',
  backToPlan: '플랜으로 돌아가기',
  // trip form
  loadingSchools: '학교 목록을 불러오는 중…',
  schoolSearch: '학교 검색',
  schoolSearchPlaceholder: '학교 이름 검색 (예: UCLA, 버클리)',
  schoolsSupported: (n: number) => `한국 유학생이 많은 미국 학교 ${n}곳을 지원해요.`,
  moveInTime: '입주 시작 시간',
  departureHint: (n: number) => `입주일까지 ${n}일을 기본으로 잡았어요. 다른 날을 눌러 다시 고를 수 있어요 (최대 ${n}일).`,
  days: (n: number) => `${n}일`,
  suitcases: '큰 캐리어',
  fewerBags: '캐리어 줄이기',
  moreBags: '캐리어 늘리기',
  bagCount: (n: number) => `${n}개`,
  preferredAirlines: '선호 항공사',
  nonstopBudget: '직항이면 총 얼마까지 더?',
  noPreference: '상관없음',
  findFlights: '항공편 찾기',
  chatHint: '채팅으로 말해도 돼요. 예: "UCLA, 1월 18일 입주, 캐리어 2개"',
  summary: {
    moveIn: (d: string, t: string) => `입주 ${d} ${t}`,
    depart: (a: string, b: string) => `출발 ${a}~${b}`,
    bags: (n: number) => `캐리어 ${n}개`,
    airlines: (list: string) => `선호: ${list}`,
    noAirlines: '선호 항공사 없음',
    budget: (n: number) => `직항이면 +$${n}까지`,
    noBudget: '직항 추가 예산 없음',
  },
  weekdays: '일월화수목금토',
}

type Strings = typeof ko

const en: Strings = {
  tagline: 'Arrival planner for international students · Seoul → US campus',
  greeting:
    "Hi! I'll plan your arrival in the US around your dorm move-in date.\n" +
    'Pick your move-in date on the right, or tell me here, e.g. "UCLA, move-in Jan 18, 2 suitcases".',
  noReply: '(no reply)',
  busy: 'The assistant is busy for a moment. Please send the same message again.',
  error: 'Something went wrong. Please try again in a moment.',
  pickOption: (n) => `I'll take option ${n}`,
  planTitle: 'Arrival plan',
  hotelsTitle: 'Hotels before move-in',
  flightsTitle: 'Flight options',
  accessCode: 'Enter the access code',
  confirm: 'OK',
  message: 'Message',
  chatPlaceholder: 'e.g. UCLA, move-in Jan 18 at 10am, 2 suitcases',
  send: 'Send',
  thinking: 'Searching…',
  nonstop: 'Nonstop',
  stops: (n, via) => `${n} stop${n > 1 ? 's' : ''} · ${via}`,
  preferredTag: 'Preferred airline',
  departs: (code) => `Departs ${code} (Korea time)`,
  arrives: (code) => `Arrives ${code} (local time)`,
  ticketAndNights: (ticket, nights) => `Ticket ${ticket} · ${nights} hotel night${nights === 1 ? '' : 's'}`,
  estTotal: (total) => `Est. total ${total}`,
  walk: (min, rating) => `${min ?? '?'} min walk to campus${rating ? ` · rated ${rating}` : ''}`,
  perNight: (nightly, nights) => `${nightly} × ${nights} night${nights === 1 ? '' : 's'}`,
  rideTitle: (vehicle) => `Airport ride · ${vehicle}`,
  rideTime: (min, lateNight) => `About ${min} min${lateNight ? ' · late-night pricing likely' : ''}`,
  longTransfer: 'Campus is far from the airport. An airport shuttle bus is usually much cheaper.',
  rideEstimateNote: 'An estimated range, not a live quote.',
  landAt: (code) => `Land at ${code}`,
  localTimeLabel: (t) => `${t} local time`,
  rideTo: (vehicle) => `${vehicle} ride`,
  rideToDetail: (where, range) => `To ${where ?? 'campus'} · ${range}`,
  minutesAbout: (min) => `about ${min} min`,
  hotelNights: (nights, total) => `${nights} night${nights === 1 ? '' : 's'} · ${total}`,
  moveIn: 'Dorm move-in',
  estTotalCost: 'Estimated total',
  breakdown: (flight, hotel, ride) => `Flight ${flight} + hotel ${hotel} + ride ~${ride}`,
  viewFlight: 'View flight',
  viewHotel: 'View hotel',
  openUber: 'Open Uber',
  bookingNote: 'Book directly with each seller. Prices can change.',
  confirmPlan: 'Confirm this plan',
  confirming: 'Saving…',
  confirmFailed: "Couldn't save. Please try again in a moment.",
  planNotSaved: "This plan wasn't saved on the server, so it can't be confirmed. Pick the hotel again in chat.",
  savedToast: 'Saved to My trips!',
  myTrips: 'My trips',
  newPlan: 'Plan an arrival',
  loadingTrips: 'Loading your trips…',
  moveInOn: (when) => `Move-in ${when}`,
  showPlan: 'Show the full plan',
  hidePlan: 'Hide',
  addToApple: 'Apple Calendar',
  addToGoogle: 'Google Calendar',
  calendarNote:
    'The Apple Calendar file has the flight, ride, hotel and move-in, with reminders 3 hours before departure and a day before move-in. The Google link adds the flight only.',
  removeTrip: 'Remove from list',
  navHome: 'Home',
  navNewPlan: 'New plan',
  navAbout: 'About',
  heroEyebrow: 'Arrival planner for international students',
  heroTitle: 'From landing to move‑in, just tell us.',
  heroBody: 'Flights, hotels and the airport ride.\nOne plan around your school dates.',
  start: 'Get started',
  planCta: 'Make a plan',
  editorialNote: 'Even during\nfinals week',
  editorialTitle: 'From the airport to your dorm door, in one plan.',
  editorialBody:
    "It's not just a cheap ticket. We match your move-in date and suitcases to how many hotel nights you need and what to take from the airport, and compare everything by total cost.",
  cardSchool: 'Built around your\nschool dates, not flights',
  cardBags: 'Your suitcases are\npart of the ride plan',
  cardTotal: "What's the\ntotal cost?",
  cardTotalExample: 'Example',
  cardTotalBreakdown: 'Flight + 1 hotel night + ride',
  cardFirstDay: 'No getting lost\non day one',
  ctaTitle: 'Moving in soon?\nTell us now.',
  ctaLabel: 'Tell us about your trip',
  ctaPlaceholder: 'Flying to New York mid-January, dorm opens on the 17th',
  planEyebrow: 'New arrival plan',
  term: (month, year) => `${month <= 5 ? 'Spring' : month <= 7 ? 'Summer' : 'Fall'} ${year}`,
  bannerAsk: 'Where to, and when?',
  bannerSchoolOnly: (school) => `To ${school}, but when?`,
  bannerTrip: (school, day) => `To ${school}, ${day}`,
  bannerDone: (day, school) => `All set. See you at ${school} on ${day}.`,
  bannerSub: 'Answer 4 questions and we connect the airport to your dorm door.',
  monthDay: (d) => d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
  editChip: (label) => `Edit ${label}`,
  stepOf: (n, total) => `${n} / ${total}`,
  questions: [
    { title: 'Which school?', sub: 'We use the campus location to time the airport ride.' },
    { title: 'When is dorm move-in?', sub: 'Landing close to move-in saves hotel nights.' },
    { title: 'When can you leave Seoul?', sub: '' },
    { title: 'Luggage and flight preferences?', sub: 'Skip if none. We find the lowest total cost.' },
  ],
  next: 'Next',
  nextWith: (label) => `${label} · Next`,
  pickDateFirst: 'Pick a date',
  back: '← Back',
  backToResults: 'Back to results',
  bagHint: (n, xl) =>
    xl
      ? `With ${n} large suitcases we plan an UberXL for the bigger trunk.`
      : `With ${n} large suitcase${n === 1 ? '' : 's'}, a regular UberX is enough.`,
  searchingTitle: 'Adding up flights,\nhotels and the ride',
  otherFlights: 'Other flights',
  backToPlan: 'Back to the plan',
  loadingSchools: 'Loading schools…',
  schoolSearch: 'Search schools',
  schoolSearchPlaceholder: 'Search by name (e.g. UCLA, Berkeley)',
  schoolsSupported: (n) => `${n} US campuses popular with Korean students are supported.`,
  moveInTime: 'Move-in starts at',
  departureHint: (n) => `We picked the ${n} days up to move-in. Tap another day to choose again (up to ${n} days).`,
  days: (n) => `${n} day${n === 1 ? '' : 's'}`,
  suitcases: 'Large suitcases',
  fewerBags: 'Fewer suitcases',
  moreBags: 'More suitcases',
  bagCount: (n) => `${n}`,
  preferredAirlines: 'Preferred airlines',
  nonstopBudget: 'Extra you would pay in total for nonstop',
  noPreference: 'None',
  findFlights: 'Find flights',
  chatHint: 'You can also just chat, e.g. "UCLA, move-in Jan 18, 2 suitcases".',
  summary: {
    moveIn: (d, t) => `Move-in ${d} ${t}`,
    depart: (a, b) => `Depart ${a}–${b}`,
    bags: (n) => `${n} suitcase${n === 1 ? '' : 's'}`,
    airlines: (list) => `Prefers ${list}`,
    noAirlines: 'No preferred airline',
    budget: (n) => `Up to +$${n} for nonstop`,
    noBudget: 'No nonstop budget',
  },
  weekdays: 'SMTWTFS',
}

export const STRINGS: Record<Lang, Strings> = { ko, en }

// Airline chips: label per language, value the backend understands in either language.
export const AIRLINE_CHOICES: { value: string; ko: string; en: string }[] = [
  { value: 'Korean Air', ko: '대한항공', en: 'Korean Air' },
  { value: 'Air Premia', ko: '에어프레미아', en: 'Air Premia' },
  { value: 'Asiana', ko: '아시아나', en: 'Asiana' },
]

const LANG_KEY = 'arrival-lang'

export function initialLang(): Lang {
  try {
    const saved = localStorage.getItem(LANG_KEY)
    if (saved === 'ko' || saved === 'en') return saved
  } catch {
    // storage blocked: fall through to the browser language
  }
  return navigator.language?.toLowerCase().startsWith('ko') ? 'ko' : 'en'
}

export function saveLang(lang: Lang) {
  try {
    localStorage.setItem(LANG_KEY, lang)
  } catch {
    // not remembered, that's fine
  }
}

export const LangContext = createContext<Lang>('ko')
export const useLang = () => useContext(LangContext)
export const useT = () => STRINGS[useLang()]
