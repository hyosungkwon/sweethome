import { useState, useEffect } from 'react'
import { BrowserRouter, HashRouter, Routes, Route, NavLink, useLocation, useNavigate } from 'react-router-dom'
import { api, IS_STATIC_MODE } from './api/client'
import { ProfileProvider, useProfile } from './context/ProfileContext'
import ProfileModal from './components/ProfileModal'
import ErrorBoundary from './components/ErrorBoundary'
import Dashboard from './pages/Dashboard'
import Explorer from './pages/Explorer'
import ComplexDetail from './pages/ComplexDetail'
import Watchlist from './pages/Watchlist'
import Simulator from './pages/Simulator'
import Calculator from './pages/Calculator'
import News from './pages/News'
import Analysis from './pages/Analysis'
import AlertLog from './pages/AlertLog'
import Manual from './pages/Manual'
import DistrictCompare from './pages/DistrictCompare'
import ComplexCompare from './pages/ComplexCompare'
import HoldVsBuy from './pages/HoldVsBuy'
import CompareCost from './pages/CompareCost'
import Deals from './pages/Deals'
import Screener from './pages/Screener'
import { APP_VERSION } from './constants/appVersion'
import { useBackGuard, useBackGuardModal } from './hooks/useBackGuard'

const NAV_ITEMS = [
  {
    to: '/',
    label: '대시보드',
    shortLabel: '홈',
    icon: (
      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8}
          d="M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6" />
      </svg>
    ),
  },
  {
    to: '/explorer',
    label: '지역탐색',
    shortLabel: '탐색',
    icon: (
      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8}
          d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8}
          d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
      </svg>
    ),
  },
  {
    to: '/watchlist',
    label: '즐겨찾기',
    shortLabel: '관심',
    icon: (
      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8}
          d="M4.318 6.318a4.5 4.5 0 000 6.364L12 20.364l7.682-7.682a4.5 4.5 0 00-6.364-6.364L12 7.636l-1.318-1.318a4.5 4.5 0 00-6.364 0z" />
      </svg>
    ),
  },
  {
    to: '/calculator',
    label: '예산계산',
    shortLabel: '예산',
    icon: (
      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8}
          d="M3 10h18M7 15h1m4 0h1m-7 4h12a3 3 0 003-3V8a3 3 0 00-3-3H6a3 3 0 00-3 3v8a3 3 0 003 3z" />
      </svg>
    ),
  },
  {
    to: '/simulator',
    label: '대출계산',
    shortLabel: '대출',
    icon: (
      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8}
          d="M9 7h6m0 10v-3m-3 3h.01M9 17h.01M9 14h.01M12 14h.01M15 11h.01M12 11h.01M9 11h.01M7 21h10a2 2 0 002-2V5a2 2 0 00-2-2H7a2 2 0 00-2 2v14a2 2 0 002 2z" />
      </svg>
    ),
  },
  {
    to: '/hold-vs-buy',
    label: '손익분기',
    shortLabel: '손익분기',
    icon: (
      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8}
          d="M12 8c-1.657 0-3 .895-3 2s1.343 2 3 2 3 .895 3 2-1.343 2-3 2m0-8c1.11 0 2.08.402 2.599 1M12 8V7m0 1v8m0 0v1m0-1c-1.11 0-2.08-.402-2.599-1M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
      </svg>
    ),
  },
  {
    to: '/compare-cost',
    label: '비용비교',
    shortLabel: '비용비교',
    icon: (
      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8}
          d="M9 17v-2m3 2v-4m3 4v-6m2 10H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
      </svg>
    ),
  },
  {
    to: '/deals',
    label: '매물트래커',
    shortLabel: '매물',
    icon: (
      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8}
          d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 9l2 2 4-4" />
      </svg>
    ),
  },
  {
    to: '/news',
    label: '뉴스',
    shortLabel: '뉴스',
    icon: (
      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8}
          d="M19 20H5a2 2 0 01-2-2V6a2 2 0 012-2h10a2 2 0 012 2v1m2 13a2 2 0 01-2-2V7m2 13a2 2 0 002-2V9a2 2 0 00-2-2h-2m-4-3H9M7 16h6M7 8h6v4H7V8z" />
      </svg>
    ),
  },
  {
    to: '/side-compare',
    label: '단지비교',
    shortLabel: '단지비교',
    icon: (
      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8}
          d="M9 17V7m0 10a2 2 0 01-2 2H5a2 2 0 01-2-2V7a2 2 0 012-2h2a2 2 0 012 2m0 10a2 2 0 002 2h2a2 2 0 002-2M9 7a2 2 0 012-2h2a2 2 0 012 2m0 10V7m0 10a2 2 0 002 2h2a2 2 0 002-2V7a2 2 0 00-2-2h-2a2 2 0 00-2 2" />
      </svg>
    ),
  },
  {
    to: '/compare',
    label: '구별비교',
    shortLabel: '구별비교',
    icon: (
      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8}
          d="M3 6h18M3 12h18M3 18h18" />
      </svg>
    ),
  },
  {
    to: '/analysis',
    label: '수집현황',
    shortLabel: '현황',
    icon: (
      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8}
          d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
      </svg>
    ),
  },
  {
    to: '/alerts',
    label: '알림이력',
    shortLabel: '알림',
    icon: (
      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8}
          d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9" />
      </svg>
    ),
  },
]

const MOBILE_PRIMARY_PATHS = ['/', '/explorer', '/watchlist', '/calculator']
const MOBILE_MORE_PATHS = ['/compare-cost', '/simulator', '/hold-vs-buy', '/deals', '/side-compare', '/compare', '/news', '/analysis', '/alerts']

function BrandMark() {
  return (
    <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center flex-shrink-0">
      <svg className="w-4 h-4 text-white" fill="currentColor" viewBox="0 0 20 20">
        <path d="M10.707 2.293a1 1 0 00-1.414 0l-7 7a1 1 0 001.414 1.414L4 10.414V17a1 1 0 001 1h2a1 1 0 001-1v-2a1 1 0 011-1h2a1 1 0 011 1v2a1 1 0 001 1h2a1 1 0 001-1v-6.586l.293.293a1 1 0 001.414-1.414l-7-7z" />
      </svg>
    </div>
  )
}

function Sidebar({ collectStatus }) {
  return (
    <aside className="hidden lg:flex w-56 flex-shrink-0 bg-gray-900 border-r border-gray-800 flex-col">
      {/* 로고 */}
      <div className="px-5 py-5 border-b border-gray-800">
        <div className="flex items-center gap-2.5">
          <BrandMark />
          <div>
            <p className="text-sm font-bold text-gray-100">SweetHome</p>
            <p className="text-xs text-gray-400">부동산 AI 분석</p>
          </div>
        </div>
      </div>

      {/* 네비게이션 */}
      <nav className="flex-1 px-3 py-4 space-y-0.5 overflow-y-auto">
        {NAV_ITEMS.map(item => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === '/' || item.to === '/explorer'}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition-colors ${
                isActive
                  ? 'bg-blue-600/20 text-blue-400 font-medium'
                  : 'text-gray-400 hover:text-gray-200 hover:bg-gray-800'
              }`
            }
          >
            {item.icon}
            {item.label}
          </NavLink>
        ))}
      </nav>

      {/* 하단 */}
      <div className="px-4 py-4 border-t border-gray-800 space-y-2">
        <NavLink
          to="/manual"
          end
          className={({ isActive }) =>
            `flex items-center gap-2 px-2 py-1.5 rounded-lg text-xs transition-colors ${
              isActive
                ? 'bg-blue-600/20 text-blue-400 font-medium'
                : 'text-gray-400 hover:text-gray-200 hover:bg-gray-800'
            }`
          }
        >
          <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8}
              d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
          </svg>
          사용 매뉴얼
        </NavLink>
        <p className="text-xs text-gray-400">
          {APP_VERSION} · {IS_STATIC_MODE ? 'Live Demo' : 'Local API'}
        </p>
        {collectStatus?.last_collected_at ? (
          <p className="text-xs text-gray-400 leading-snug">
            마지막 수집<br />
            <span className="text-gray-300 tabular-nums">{collectStatus.last_collected_at}</span>
          </p>
        ) : (
          <p className="text-xs text-gray-400">수집 이력 없음</p>
        )}
      </div>
    </aside>
  )
}

function MobileMoreSheet({ open, onClose, collectStatus }) {
  const location = useLocation()
  const navigate = useNavigate()
  useBackGuardModal(open, onClose)

  if (!open) return null

  const moreItems = NAV_ITEMS.filter(item => MOBILE_MORE_PATHS.includes(item.to))

  function handleSelect(to) {
    navigate(to, { replace: true })
    onClose()
  }

  return (
    <div className="fixed inset-0 z-50 lg:hidden flex flex-col justify-end" onClick={onClose}>
      <div className="absolute inset-0 bg-black/65 backdrop-blur-sm" />
      <div
        className="relative z-10 bg-gray-900 border-t border-gray-800 rounded-t-2xl px-4 pt-3 pb-6 pb-safe max-h-[82dvh] overflow-y-auto shadow-2xl"
        onClick={e => e.stopPropagation()}
      >
        <div className="w-10 h-1 bg-gray-700 rounded-full mx-auto mb-4" />
        <div className="flex items-center justify-between mb-3 px-1">
          <p className="text-sm font-bold text-gray-100">전체 메뉴</p>
          <button
            onClick={onClose}
            className="w-8 h-8 flex items-center justify-center rounded-lg text-gray-400 hover:text-gray-200 hover:bg-gray-800"
            aria-label="메뉴 닫기"
          >
            ✕
          </button>
        </div>

        <div className="grid grid-cols-3 gap-2 mb-4">
          {moreItems.map(item => {
            const active = location.pathname === item.to
            return (
              <button
                key={item.to}
                onClick={() => handleSelect(item.to)}
                className={`flex flex-col items-center justify-center gap-1.5 py-3.5 px-2 rounded-xl border text-xs font-medium transition-colors ${
                  active
                    ? 'bg-blue-600/20 border-blue-600/60 text-blue-400'
                    : 'bg-gray-800/70 border-gray-800 text-gray-300 active:bg-gray-800'
                }`}
              >
                {item.icon}
                <span>{item.label}</span>
              </button>
            )
          })}
        </div>

        <button
          onClick={() => handleSelect('/manual')}
          className={`w-full flex items-center justify-between px-3.5 py-3 rounded-xl border text-xs font-medium transition-colors mb-3 ${
            location.pathname === '/manual'
              ? 'bg-blue-600/20 border-blue-600/60 text-blue-400'
              : 'bg-gray-800/50 border-gray-800 text-gray-300'
          }`}
        >
          <span className="flex items-center gap-2">
            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8}
                d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
            </svg>
            사용 매뉴얼 & 안내
          </span>
          <span className="text-gray-400">›</span>
        </button>

        <div className="flex items-center justify-between px-1 text-xs text-gray-400">
          <span>SweetHome {APP_VERSION} · {IS_STATIC_MODE ? 'Live Demo' : 'Local API'}</span>
          {collectStatus?.last_collected_at && (
            <span>갱신 {collectStatus.last_collected_at.slice(0, 10)}</span>
          )}
        </div>
      </div>
    </div>
  )
}

function MobileBottomNav({ onOpenMore }) {
  const location = useLocation()
  const primaryItems = MOBILE_PRIMARY_PATHS.map(p => NAV_ITEMS.find(n => n.to === p)).filter(Boolean)
  const isMoreActive = MOBILE_MORE_PATHS.includes(location.pathname) || location.pathname === '/manual'

  return (
    <nav
      className="fixed bottom-0 inset-x-0 z-30 lg:hidden bg-gray-900/95 backdrop-blur-md border-t border-gray-800 pb-safe"
      aria-label="모바일 하단 메뉴"
    >
      <div className="grid grid-cols-5 h-[60px]">
        {primaryItems.map(item => {
          const isCalcGroup = item.to === '/calculator' && location.pathname === '/simulator'
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/' || item.to === '/explorer'}
              className={({ isActive }) =>
                `flex flex-col items-center justify-center gap-0.5 py-2 min-h-[44px] text-xs font-medium transition-colors ${
                  isActive || isCalcGroup ? 'text-blue-400' : 'text-gray-400 active:text-gray-200'
                }`
              }
            >
              {item.icon}
              <span>{item.shortLabel}</span>
            </NavLink>
          )
        })}
        <button
          type="button"
          onClick={onOpenMore}
          className={`flex flex-col items-center justify-center gap-0.5 py-2 min-h-[44px] text-xs font-medium transition-colors ${
            isMoreActive ? 'text-blue-400' : 'text-gray-400 active:text-gray-200'
          }`}
        >
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8} d="M4 6h16M4 12h16M4 18h16" />
          </svg>
          <span>더보기</span>
        </button>
      </div>
    </nav>
  )
}

function ProfileButton() {
  const { profile, openProfileModal } = useProfile()
  const hasProfile = profile.annual_income > 0

  return (
    <button
      onClick={openProfileModal}
      className={`flex items-center gap-1.5 px-3 py-2 sm:py-1.5 min-h-[44px] sm:min-h-0 rounded-lg text-xs border transition-colors flex-shrink-0 ${
        hasProfile
          ? 'border-blue-700 text-blue-300 bg-blue-900/20 hover:bg-blue-900/40'
          : 'border-gray-700 text-gray-300 bg-gray-800 hover:bg-gray-700'
      }`}
    >
      <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8}
          d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
      </svg>
      내 정보
      {hasProfile && <span className="w-1.5 h-1.5 rounded-full bg-blue-400" />}
    </button>
  )
}

function AppShell() {
  const { profileModalOpen, closeProfileModal } = useProfile()
  const [collectStatus, setCollectStatus] = useState(null)
  const [moreOpen, setMoreOpen] = useState(false)
  const navigate = useNavigate()
  const { toastVisible, toastMessage } = useBackGuard({ isHashRouter: IS_STATIC_MODE })

  useEffect(() => {
    api.getCollectStatus()
      .then(setCollectStatus)
      .catch(() => {})
  }, [])

  return (
    <div className="flex h-[100dvh] w-full overflow-hidden bg-gray-950">
      <Sidebar collectStatus={collectStatus} />

      <main className="flex-1 min-w-0 flex flex-col overflow-hidden">
        {/* 상단 헤더 */}
        <header className="flex-shrink-0 min-h-[56px] sm:min-h-[48px] border-b border-gray-800 bg-gray-900/90 backdrop-blur-md flex items-center justify-between gap-2 px-3.5 py-1.5 lg:px-5">
          {/* 모바일: 로고 */}
          <button
            type="button"
            onClick={() => navigate('/')}
            className="flex lg:hidden items-center gap-2 min-w-0 min-h-[44px] text-left"
          >
            <BrandMark />
            <div className="min-w-0">
              <p className="text-sm font-bold text-gray-100 leading-none">SweetHome</p>
              <p className="text-xs text-gray-400 mt-0.5 truncate">
                {IS_STATIC_MODE
                  ? `스냅샷 · ${collectStatus?.last_collected_at?.slice(0, 10) || '성남·용인'}`
                  : 'Local API'}
              </p>
            </div>
          </button>

          {/* 데스크톱: 상태 표시 */}
          <div className="hidden lg:flex items-center gap-2 min-w-0">
            {IS_STATIC_MODE && (
              <span className="text-xs text-gray-400 truncate">
                <span className={`inline-block w-1.5 h-1.5 rounded-full mr-1.5 align-middle ${
                  (collectStatus?.data_stale_days ?? 0) > 30 ? 'bg-red-400' : 'bg-green-400'
                }`} />
                공개 스냅샷 데모
                {collectStatus?.data_latest_deal_date && (
                  <> · 거래 기준 {collectStatus.data_latest_deal_date} ({collectStatus.data_stale_days ?? 0}일 전)</>
                )}
              </span>
            )}
          </div>

          <div className="flex items-center gap-2 flex-shrink-0">
            <ProfileButton />
          </div>
        </header>

        {/* 콘텐츠 */}
        <div className="flex-1 overflow-y-auto overflow-x-hidden">
          <div className="p-4 sm:p-5 lg:p-6 pb-24 lg:pb-8">
            <ErrorBoundary>
              <Routes>
                <Route path="/" element={<Dashboard />} />
                <Route path="/explorer" element={<Explorer />} />
                <Route path="/screener" element={<Screener />} />
                <Route path="/complex/:id" element={<ComplexDetail />} />
                <Route path="/watchlist" element={<Watchlist />} />
                <Route path="/simulator" element={<Simulator />} />
                <Route path="/calculator" element={<Calculator />} />
                <Route path="/hold-vs-buy" element={<HoldVsBuy />} />
                <Route path="/compare-cost" element={<CompareCost />} />
                <Route path="/deals" element={<Deals />} />
                <Route path="/news" element={<News />} />
                <Route path="/side-compare" element={<ComplexCompare />} />
                <Route path="/compare" element={<DistrictCompare />} />
                <Route path="/analysis" element={<Analysis />} />
                <Route path="/alerts" element={<AlertLog />} />
                <Route path="/manual" element={<Manual />} />
              </Routes>

              {/* 공통 면책(P1) — 점수·할인율·예측은 참고 지표이며 투자 권유가 아니다. */}
              <footer className="mt-8 px-4 sm:px-6 pb-24 sm:pb-8 text-xs leading-relaxed text-gray-500 border-t border-gray-800/70 pt-4">
                본 화면의 실거래·호가·점수·예측은 공개 데이터를 자동 수집·분석한 참고 자료로,
                오류·누락·지연이 있을 수 있습니다. 표본이 적은 지표는 신뢰도가 낮고,
                예측가는 과거 패턴의 연장일 뿐입니다. 매매·대출 판단의 책임은 이용자에게 있으며
                이 화면은 투자 권유가 아닙니다.
                <span className="block mt-1 text-gray-600">
                  데이터: 국토교통부 실거래가 공개시스템 · 네이버 부동산 호가 · 네이버·구글 RSS 뉴스
                </span>
              </footer>
            </ErrorBoundary>
          </div>
        </div>
      </main>

      <MobileBottomNav onOpenMore={() => setMoreOpen(true)} />
      <MobileMoreSheet
        open={moreOpen}
        onClose={() => setMoreOpen(false)}
        collectStatus={collectStatus}
      />
      {profileModalOpen && <ProfileModal onClose={closeProfileModal} />}
      {toastVisible && (
        <div
          role="status"
          aria-live="polite"
          className="fixed inset-x-0 bottom-[76px] lg:bottom-6 z-50 flex justify-center px-4 pointer-events-none"
        >
          <span className="bg-gray-800/95 text-gray-100 border border-gray-700/80 text-xs sm:text-sm font-medium px-4 py-2.5 rounded-full shadow-lg backdrop-blur-md">
            {toastMessage}
          </span>
        </div>
      )}
    </div>
  )
}

export default function App() {
  const Router = IS_STATIC_MODE ? HashRouter : BrowserRouter

  return (
    <ProfileProvider>
      <Router>
        <AppShell />
      </Router>
    </ProfileProvider>
  )
}
