import { useState, useMemo } from 'react'
import { useNavigate } from 'react-router-dom'
import { useProfile } from '../context/ProfileContext'
import { IS_STATIC_MODE } from '../api/client'
import { REGION_RULES, calcBudgetForRule, formatPrice } from '../constants/regionRules'
import { useBackGuardModal } from '../hooks/useBackGuard'

function UnitMoneyInput({ value, onChange, defaultUnit = 'eok', placeholder }) {
  const [unit, setUnit] = useState(defaultUnit) // 'eok' | 'man'

  const displayVal = useMemo(() => {
    if (!value) return ''
    return unit === 'eok' ? String(Number((value / 10000).toFixed(2))) : String(Math.round(value))
  }, [value, unit])

  function handleChange(e) {
    const raw = e.target.value
    if (raw === '') {
      onChange(0)
      return
    }
    const num = parseFloat(raw)
    if (isNaN(num) || num < 0) return
    onChange(unit === 'eok' ? Math.round(num * 10000) : Math.round(num))
  }

  return (
    <div className="space-y-1.5">
      <div className="flex items-center gap-2">
        <input
          type="number"
          inputMode="decimal"
          step={unit === 'eok' ? '0.1' : '100'}
          min="0"
          className="flex-1 px-3 py-2.5 sm:py-2 bg-gray-800 border border-gray-700 rounded-lg text-base sm:text-sm text-gray-100 focus:outline-none focus:border-blue-500 placeholder-gray-600"
          value={displayVal}
          placeholder={placeholder}
          onChange={handleChange}
        />
        <div className="grid grid-cols-2 p-0.5 bg-gray-800 border border-gray-700 rounded-lg flex-shrink-0">
          <button
            type="button"
            onClick={() => setUnit('eok')}
            className={`px-2.5 py-1.5 text-xs rounded-md transition-colors ${
              unit === 'eok' ? 'bg-blue-600 text-white font-medium' : 'text-gray-400 hover:text-gray-200'
            }`}
          >
            억
          </button>
          <button
            type="button"
            onClick={() => setUnit('man')}
            className={`px-2.5 py-1.5 text-xs rounded-md transition-colors ${
              unit === 'man' ? 'bg-blue-600 text-white font-medium' : 'text-gray-400 hover:text-gray-200'
            }`}
          >
            만원
          </button>
        </div>
      </div>
      <div className="flex items-center justify-between text-xs">
        <span className="text-gray-500">환산 금액</span>
        <span className="font-semibold text-blue-400">
          {value > 0 ? `${formatPrice(value)} (${value.toLocaleString()}만원)` : '0원'}
        </span>
      </div>
    </div>
  )
}

export default function ProfileModal({ onClose }) {
  useBackGuardModal(true, onClose)
  const navigate = useNavigate()
  const { profile, updateProfile, exportSyncData, importSyncData } = useProfile()
  const [draft, setDraft] = useState({
    ...profile,
    interest_rate: profile.interest_rate || 5.0,
    loan_period: profile.loan_period || 30,
    is_no_home: profile.is_no_home ?? true,
    is_couple_income: profile.is_couple_income ?? true,
  })
  const [tab, setTab] = useState('profile') // 'profile' | 'sync'
  const [step, setStep] = useState(1) // 1 | 2 | 3 | 4(완료 피드백)
  const [syncText, setSyncText] = useState('')
  const [syncMsg, setSyncMsg] = useState(null)

  function set(key, val) {
    setDraft(prev => ({ ...prev, [key]: val }))
  }

  // 기흥구(LTV 40%) 기준 예상 최대 매수가 즉시 계산
  const giheungBudget = useMemo(() => {
    if (!draft.annual_income) return null
    return calcBudgetForRule({
      cash: draft.cash || 0,
      annualIncome: draft.annual_income || 0,
      existingMonthly: draft.existing_monthly || 0,
      isNoHome: draft.is_no_home ?? true,
      interestRate: draft.interest_rate || 5.0,
      loanPeriod: draft.loan_period || 30,
      rule: REGION_RULES['41463'],
      dsrCap: 0.40,
      includeClosingCost: true,
    })
  }, [draft])

  function handleComplete() {
    updateProfile(draft)
    setStep(4)
  }

  function handleSaveAndClose() {
    updateProfile(draft)
    onClose()
  }

  async function handleCopyExport() {
    const json = exportSyncData()
    setSyncText(json)
    try {
      await navigator.clipboard.writeText(json)
      setSyncMsg({ ok: true, text: '클립보드에 복사되었습니다. 다른 기기에서 붙여넣기하세요.' })
    } catch {
      setSyncMsg({ ok: true, text: '아래 JSON 텍스트를 전체 선택해 복사하세요.' })
    }
  }

  function handleDownloadExport() {
    const json = exportSyncData()
    const blob = new Blob([json], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `sweethome-backup-${new Date().toISOString().slice(0, 10)}.json`
    a.click()
    URL.revokeObjectURL(url)
    setSyncMsg({ ok: true, text: '백업 파일이 다운로드되었습니다.' })
  }

  function handleImport() {
    if (!syncText.trim()) {
      setSyncMsg({ ok: false, text: '복원할 JSON 데이터를 입력해 주세요.' })
      return
    }
    try {
      const res = importSyncData(syncText)
      setSyncMsg({
        ok: true,
        text: `복원 완료 (프로필 ${res.hasProfile ? '적용' : '없음'} · 관심단지 ${res.watchlistCount}개 · 매물 ${res.dealsCount || 0}개). 새로고침합니다.`,
      })
      setTimeout(() => window.location.reload(), 900)
    } catch (e) {
      setSyncMsg({ ok: false, text: `복원 실패: ${e.message}` })
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/65 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="bg-gray-900 border-t sm:border border-gray-700 rounded-t-2xl sm:rounded-xl shadow-2xl w-full sm:max-w-md sm:mx-4 max-h-[90dvh] overflow-y-auto p-5 sm:p-6 pb-safe space-y-5"
        onClick={e => e.stopPropagation()}
      >
        <div className="w-10 h-1 bg-gray-700 rounded-full mx-auto sm:hidden -mt-1 mb-2" />

        <div className="flex items-center justify-between">
          <h2 className="text-base font-bold text-gray-100">내 재무 프로필</h2>
          <button
            className="w-8 h-8 flex items-center justify-center rounded-lg text-gray-400 hover:text-gray-200 hover:bg-gray-800"
            onClick={onClose}
            aria-label="닫기"
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        {/* 탭 전환 */}
        <div className="grid grid-cols-2 gap-1 p-1 bg-gray-800/80 rounded-lg">
          <button
            type="button"
            onClick={() => setTab('profile')}
            className={`py-2 text-xs font-medium rounded-md transition-colors ${
              tab === 'profile' ? 'bg-blue-600 text-white' : 'text-gray-400 hover:text-gray-200'
            }`}
          >
            재무 정보 (3단계)
          </button>
          <button
            type="button"
            onClick={() => { setTab('sync'); setSyncMsg(null) }}
            className={`py-2 text-xs font-medium rounded-md transition-colors ${
              tab === 'sync' ? 'bg-blue-600 text-white' : 'text-gray-400 hover:text-gray-200'
            }`}
          >
            백업 · 기기 동기화
          </button>
        </div>

        {tab === 'profile' ? (
          <>
            {/* 3단계 진행 표시기 */}
            {step <= 3 && (
              <div className="grid grid-cols-3 gap-1.5">
                {[
                  { n: 1, title: '① 자기자본' },
                  { n: 2, title: '② 연소득' },
                  { n: 3, title: '③ 대출조건' },
                ].map(s => (
                  <button
                    key={s.n}
                    type="button"
                    onClick={() => setStep(s.n)}
                    className={`py-1.5 text-xs rounded-lg border transition-colors ${
                      step === s.n
                        ? 'bg-blue-600/20 border-blue-500 text-blue-300 font-semibold'
                        : step > s.n
                          ? 'bg-green-900/20 border-green-800 text-green-400'
                          : 'bg-gray-800/60 border-gray-800 text-gray-500'
                    }`}
                  >
                    {s.title}
                  </button>
                ))}
              </div>
            )}

            {/* Step 1: 자기자본 */}
            {step === 1 && (
              <div className="space-y-4">
                <div>
                  <label className="block text-xs font-medium text-gray-300 mb-1.5">
                    매수에 투입할 수 있는 자기자본 (현금 + 예금 + 전세보증금)
                  </label>
                  <UnitMoneyInput
                    value={draft.cash}
                    onChange={v => set('cash', v)}
                    defaultUnit="eok"
                    placeholder="예: 4.5"
                  />
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {[20000, 30000, 45000, 60000, 80000].map(preset => (
                    <button
                      key={preset}
                      type="button"
                      onClick={() => set('cash', preset)}
                      className="px-2.5 py-1 text-xs rounded-md bg-gray-800 hover:bg-gray-700 text-gray-300 border border-gray-700"
                    >
                      {formatPrice(preset)}
                    </button>
                  ))}
                </div>
                <div className="flex gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => setStep(2)}
                    className="flex-1 py-2.5 bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium rounded-lg"
                  >
                    다음 (연소득) →
                  </button>
                  <button
                    type="button"
                    onClick={handleSaveAndClose}
                    className="px-3.5 py-2.5 bg-gray-800 hover:bg-gray-700 text-gray-300 text-xs rounded-lg"
                  >
                    바로 저장
                  </button>
                </div>
              </div>
            )}

            {/* Step 2: 연소득 + 기존 월납입 */}
            {step === 2 && (
              <div className="space-y-4">
                <div>
                  <div className="flex items-center justify-between mb-1.5">
                    <label className="text-xs font-medium text-gray-300">세전 연소득</label>
                    <label className="inline-flex items-center gap-1.5 text-xs text-gray-400 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={Boolean(draft.is_couple_income)}
                        onChange={e => set('is_couple_income', e.target.checked)}
                        className="w-3.5 h-3.5 rounded bg-gray-800 border-gray-600"
                      />
                      부부합산
                    </label>
                  </div>
                  <UnitMoneyInput
                    value={draft.annual_income}
                    onChange={v => set('annual_income', v)}
                    defaultUnit="eok"
                    placeholder="예: 2.0"
                  />
                </div>

                <div>
                  <label className="block text-xs font-medium text-gray-300 mb-1.5">
                    기존 대출 월 상환액 (없으면 0)
                  </label>
                  <UnitMoneyInput
                    value={draft.existing_monthly}
                    onChange={v => set('existing_monthly', v)}
                    defaultUnit="man"
                    placeholder="0"
                  />
                </div>

                <div className="flex gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => setStep(1)}
                    className="px-3.5 py-2.5 bg-gray-800 hover:bg-gray-700 text-gray-300 text-sm rounded-lg"
                  >
                    ← 이전
                  </button>
                  <button
                    type="button"
                    onClick={() => setStep(3)}
                    className="flex-1 py-2.5 bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium rounded-lg"
                  >
                    다음 (대출 조건) →
                  </button>
                </div>
              </div>
            )}

            {/* Step 3: 대출 조건 */}
            {step === 3 && (
              <div className="space-y-4">
                <div>
                  <label className="block text-xs text-gray-400 mb-1">주택 보유 여부 (규제지역 무주택 LTV 40% / 1주택 0%)</label>
                  <div className="grid grid-cols-2 gap-2">
                    {[
                      { val: true, label: '무주택 (기본)' },
                      { val: false, label: '1주택' },
                    ].map(opt => (
                      <button
                        type="button"
                        key={String(opt.val)}
                        onClick={() => set('is_no_home', opt.val)}
                        className={`py-2 rounded-lg text-xs border transition-colors ${
                          draft.is_no_home === opt.val
                            ? 'bg-blue-600 border-blue-600 text-white font-medium'
                            : 'bg-gray-800 border-gray-700 text-gray-400'
                        }`}
                      >
                        {opt.label}
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <div className="flex justify-between text-xs mb-1">
                    <span className="text-gray-400">예상 주담대 금리</span>
                    <span className="text-blue-400 font-semibold">{Number(draft.interest_rate).toFixed(1)}%</span>
                  </div>
                  <input
                    type="range"
                    min={2.5}
                    max={7.5}
                    step={0.1}
                    value={draft.interest_rate}
                    onChange={e => set('interest_rate', parseFloat(e.target.value))}
                    className="w-full accent-blue-500"
                  />
                  <div className="flex justify-between text-[11px] text-gray-500">
                    <span>2.5%</span>
                    <span>기본 5.0%</span>
                    <span>7.5%</span>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs text-gray-400 mb-1">대출 기간</label>
                    <select
                      className="w-full px-3 py-2 bg-gray-800 border border-gray-700 rounded-lg text-sm text-gray-100"
                      value={draft.loan_period}
                      onChange={e => set('loan_period', Number(e.target.value))}
                    >
                      {[10, 15, 20, 25, 30, 35, 40].map(y => (
                        <option key={y} value={y}>{y}년</option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs text-gray-400 mb-1">투자 목적</label>
                    <select
                      className="w-full px-3 py-2 bg-gray-800 border border-gray-700 rounded-lg text-sm text-gray-100"
                      value={draft.user_type || 'buyer'}
                      onChange={e => set('user_type', e.target.value)}
                    >
                      <option value="buyer">실거주 매수 예정</option>
                      <option value="holder">현재 보유 중</option>
                    </select>
                  </div>
                </div>

                <div className="flex gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => setStep(2)}
                    className="px-3.5 py-2.5 bg-gray-800 hover:bg-gray-700 text-gray-300 text-sm rounded-lg"
                  >
                    ← 이전
                  </button>
                  <button
                    type="button"
                    onClick={handleComplete}
                    className="flex-1 py-2.5 bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold rounded-lg"
                  >
                    완료 및 예산 확인
                  </button>
                </div>
              </div>
            )}

            {/* Step 4: 완료 피드백 */}
            {step === 4 && (
              <div className="space-y-4 py-2">
                <div className="p-4 rounded-xl bg-blue-950/30 border border-blue-700/70 space-y-2">
                  <p className="text-xs font-semibold text-blue-300">✅ 재무 프로필이 저장되었습니다</p>
                  {giheungBudget ? (
                    <>
                      <p className="text-sm text-gray-200 leading-relaxed">
                        이 조건으로 <strong>기흥구(LTV {giheungBudget.ltvPct}%)</strong> 기준 최대{' '}
                        <strong className="text-blue-400 text-base">{formatPrice(giheungBudget.maxPrice)}</strong>까지 가능합니다.
                      </p>
                      <p className="text-[11px] text-gray-400">
                        대출 {formatPrice(giheungBudget.maxLoan)} · 월 {giheungBudget.monthlyPayment.toLocaleString()}만 · 제한 {giheungBudget.bindingFactor} (취득세·중개보수 3.5% 버퍼 반영)
                      </p>
                    </>
                  ) : (
                    <p className="text-xs text-gray-400">연소득을 입력하면 구별 최대 매수 가능가가 자동 계산됩니다.</p>
                  )}
                </div>

                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      navigate('/explorer?ltv=auto&lawd=41463', { replace: true })
                      onClose()
                    }}
                    className="flex-1 py-2.5 bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium rounded-lg"
                  >
                    내 예산 단지 보기 →
                  </button>
                  <button
                    type="button"
                    onClick={onClose}
                    className="px-4 py-2.5 bg-gray-800 hover:bg-gray-700 text-gray-300 text-sm rounded-lg"
                  >
                    닫기
                  </button>
                </div>
              </div>
            )}
          </>
        ) : (
          <div className="space-y-4">
            <p className="text-xs text-gray-400 leading-relaxed">
              내 재무 프로필{IS_STATIC_MODE ? '·관심 단지·매물 트래커(deals)' : '·매물 트래커'}을 JSON으로 내보내 PC와 모바일 간에 간편하게 옮길 수 있습니다.
            </p>

            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={handleCopyExport}
                className="py-2.5 px-3 bg-gray-800 hover:bg-gray-700 border border-gray-700 text-xs font-medium text-gray-200 rounded-lg transition-colors"
              >
                📋 설정 복사
              </button>
              <button
                type="button"
                onClick={handleDownloadExport}
                className="py-2.5 px-3 bg-gray-800 hover:bg-gray-700 border border-gray-700 text-xs font-medium text-gray-200 rounded-lg transition-colors"
              >
                ⬇️ JSON 파일 저장
              </button>
            </div>

            <div>
              <label className="block text-xs text-gray-400 mb-1.5">백업 데이터 붙여넣기 (복원용)</label>
              <textarea
                rows={5}
                value={syncText}
                onChange={e => setSyncText(e.target.value)}
                placeholder='{"app":"SweetHome","profile":{...},"watchlist":[...],"deals":[...]}'
                className="w-full px-3 py-2 bg-gray-800 border border-gray-700 rounded-lg text-xs font-mono text-gray-200 focus:outline-none focus:border-blue-500"
              />
            </div>

            {syncMsg && (
              <div className={`px-3 py-2 rounded-lg text-xs border ${
                syncMsg.ok
                  ? 'bg-green-900/20 border-green-800 text-green-400'
                  : 'bg-red-900/20 border-red-800 text-red-400'
              }`}>
                {syncMsg.text}
              </div>
            )}

            <button
              type="button"
              onClick={handleImport}
              className="w-full py-3 sm:py-2.5 bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium rounded-lg transition-colors"
            >
              백업 데이터 복원하기
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
