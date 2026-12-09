import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useProfile } from '../context/ProfileContext'
import { api } from '../api/client'
import { REGION_RULE_LIST, STRESS_DSR_ADD_RATE, formatPrice, getRegionRule, loanCap } from '../constants/regionRules'

const TYPE_COLOR = {
  '투기과열': 'text-red-400 bg-red-900/30 border-red-800',
  '조정':     'text-orange-400 bg-orange-900/30 border-orange-800',
  '일반':     'text-green-400 bg-green-900/30 border-green-800',
}

function ResultCard({ label, value, sub, highlight }) {
  return (
    <div className={`rounded-xl p-3.5 sm:p-4 border ${highlight ? 'bg-blue-900/20 border-blue-700' : 'bg-gray-800/60 border-gray-700'}`}>
      <p className="text-xs text-gray-400 mb-1">{label}</p>
      <p className={`text-base sm:text-lg font-bold tabular-nums ${highlight ? 'text-blue-400' : 'text-gray-100'}`}>{value}</p>
      {sub && <p className="text-xs text-gray-400 mt-0.5">{sub}</p>}
    </div>
  )
}

export default function Simulator() {
  const { profile, openProfileModal } = useProfile()
  const [propertyPrice, setPropertyPrice] = useState(97000)
  const [priceInput, setPriceInput] = useState('9.7')
  const [regionCode, setRegionCode] = useState('41463')
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const hasProfile = profile.annual_income > 0

  async function calculate() {
    if (!hasProfile) return
    setLoading(true)
    setError(null)
    try {
      const res = await api.simulate({
        property_price: propertyPrice,
        cash: profile.cash || 0,
        annual_income: profile.annual_income,
        existing_monthly: profile.existing_monthly || 0,
        is_no_home: profile.is_no_home,
        interest_rate: profile.interest_rate || 3.5,
        loan_period: profile.loan_period || 30,
        region_code: regionCode,
      })
      setResult(res)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  function handlePriceInput(val) {
    setPriceInput(val)
    const num = parseFloat(val)
    if (!isNaN(num) && num >= 0) {
      // 입력창 단위는 '억' (예: 9 → 9억 = 90000만원, 9.5 → 95000만원). 1000 이상은 만원 단위로 그대로 허용.
      const manwon = num < 1000 ? Math.round(num * 10000) : Math.round(num)
      setPropertyPrice(manwon)
    }
  }

  const sliderEok = Math.min(30, Math.max(1, propertyPrice / 10000))

  return (
    <div className="space-y-5 sm:space-y-6 max-w-3xl">
      {/* 모바일/공용 계산기 전환 탭 */}
      <div className="grid grid-cols-2 gap-1 p-1 bg-gray-900 border border-gray-800 rounded-xl sm:max-w-xs">
        <Link
          to="/calculator"
          className="flex items-center justify-center min-h-[44px] sm:min-h-0 py-2 sm:py-1.5 text-xs font-medium rounded-lg text-gray-300 hover:text-white transition-colors"
        >
          예산 역산 계산기
        </Link>
        <span className="flex items-center justify-center min-h-[44px] sm:min-h-0 py-2 sm:py-1.5 text-xs font-medium rounded-lg bg-blue-600 text-white">
          대출 시뮬레이터
        </span>
      </div>

      <div>
        <h1 className="text-lg sm:text-xl font-bold text-gray-100">대출 시뮬레이터</h1>
        <p className="text-xs sm:text-sm text-gray-400 mt-0.5">
          LTV · 수도권 스트레스 DSR(+{STRESS_DSR_ADD_RATE.toFixed(1)}%p) · 시가별 대출한도 캡 기준 최대 대출 가능액 계산
        </p>
      </div>

      {!hasProfile && (
        <div className="flex items-center justify-between gap-3 px-4 py-3 bg-yellow-900/20 border border-yellow-700 rounded-xl">
          <p className="text-xs sm:text-sm text-yellow-300">
            연소득과 보유 현금을 먼저 입력해 주세요.
          </p>
          <button
            type="button"
            onClick={openProfileModal}
            className="flex-shrink-0 min-h-[44px] sm:min-h-0 px-3 py-2 sm:py-1.5 bg-yellow-500 hover:bg-yellow-400 text-gray-950 font-semibold text-xs rounded-lg"
          >
            내 정보 입력
          </button>
        </div>
      )}

      {/* 입력 패널 */}
      <div className="card space-y-5">
        {/* 매매가 */}
        <div>
          <div className="flex items-center justify-between mb-2">
            <label className="text-sm text-gray-300 font-medium">매매가</label>
            <div className="flex items-center gap-1.5">
              <input
                type="number"
                inputMode="decimal"
                step="any"
                className="w-24 px-2.5 py-1.5 bg-gray-800 border border-gray-700 rounded-lg text-base sm:text-sm text-gray-100 text-right focus:outline-none focus:border-blue-500"
                value={priceInput}
                onChange={e => handlePriceInput(e.target.value)}
              />
              <span className="text-sm text-gray-400">억</span>
            </div>
          </div>
          <input
            type="range"
            min={1}
            max={30}
            step={0.5}
            className="w-full accent-blue-500"
            value={sliderEok}
            onChange={e => {
              const eok = parseFloat(e.target.value)
              setPropertyPrice(Math.round(eok * 10000))
              setPriceInput(String(eok))
            }}
          />
          <div className="flex justify-between text-xs text-gray-400 mt-1 tabular-nums">
            <span>1억</span>
            <span className="text-blue-400 font-semibold">{formatPrice(propertyPrice)}</span>
            <span>30억</span>
          </div>
        </div>

        {/* 지역 선택 */}
        <div>
          <label className="block text-sm text-gray-300 font-medium mb-2">규제 지역</label>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
            {REGION_RULE_LIST.map(info => (
              <button
                type="button"
                key={info.code}
                onClick={() => setRegionCode(info.code)}
                className={`min-h-[48px] px-3 py-2.5 rounded-lg text-sm border transition-colors text-left ${
                  regionCode === info.code
                    ? 'bg-blue-700 border-blue-500 text-white'
                    : 'bg-gray-800 border-gray-700 text-gray-200 hover:border-gray-500'
                }`}
              >
                <p className="font-medium leading-tight text-xs sm:text-sm">{info.name}</p>
                <p className={`text-xs mt-0.5 tabular-nums ${regionCode === info.code ? 'text-blue-100' : 'text-gray-400'}`}>
                  {info.type} · LTV {profile.is_no_home ? info.ltvNoHome : info.ltv1Home}%
                </p>
              </button>
            ))}
          </div>
        </div>

        {/* 프로필 요약 */}
        {hasProfile && (
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 pt-2 border-t border-gray-800">
            <div>
              <p className="text-xs text-gray-400">자기자본</p>
              <p className="text-sm text-gray-200 font-medium tabular-nums">{formatPrice(profile.cash)}</p>
            </div>
            <div>
              <p className="text-xs text-gray-400">연소득</p>
              <p className="text-sm text-gray-200 font-medium tabular-nums">{formatPrice(profile.annual_income)}</p>
            </div>
            <div className="col-span-2 sm:col-span-1">
              <p className="text-xs text-gray-400">대출 조건</p>
              <p className="text-sm text-gray-200 tabular-nums">{profile.interest_rate}% · {profile.loan_period}년 · {profile.is_no_home ? '무주택' : '1주택'}</p>
            </div>
          </div>
        )}

        <button
          type="button"
          onClick={calculate}
          disabled={!hasProfile || loading}
          className="w-full min-h-[44px] py-3 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed text-white font-medium rounded-xl transition-colors"
        >
          {loading ? '계산 중...' : '계산하기'}
        </button>
      </div>

      {error && (
        <p className="text-red-400 text-sm">{error}</p>
      )}

      {/* 결과 */}
      {result && (
        <div className="space-y-4">
          {/* 실현 가능 여부 */}
          <div className={`flex items-center justify-between gap-3 flex-wrap px-4 py-3 rounded-xl border ${
            result.is_feasible
              ? 'bg-green-900/20 border-green-700'
              : 'bg-red-900/20 border-red-700'
          }`}>
            <div className="flex items-center gap-3">
              <span className="text-2xl">{result.is_feasible ? '✅' : '❌'}</span>
              <div>
                <p className={`text-sm font-bold ${result.is_feasible ? 'text-green-400' : 'text-red-400'}`}>
                  {result.is_feasible ? '매입 가능' : '매입 어려움'}
                </p>
                <p className="text-xs text-gray-400">
                  {result.ltv_pct === 0
                    ? '규제지역 유주택자 주담대 제한(LTV 0%) — 전액 자기자본 필요'
                    : result.is_feasible
                      ? `자기자본 충분 · 심사 DSR ${result.stress_dsr ?? result.dsr}% (실제 ${result.dsr}%)`
                      : result.cash_shortfall > 0
                        ? `자기자본 ${formatPrice(result.cash_shortfall)} 부족`
                        : `심사 DSR ${result.stress_dsr ?? result.dsr}% 초과 (한도 40%)`
                  }
                </p>
              </div>
            </div>
            <div className="flex items-center gap-1.5 flex-wrap">
              <span className={`px-2 py-0.5 text-xs rounded border ${TYPE_COLOR[result.region_type] ?? ''}`}>
                {result.regulation_type || result.region_type}
              </span>
              <span className="px-2 py-0.5 text-xs rounded border border-gray-700 bg-gray-800 text-gray-300">
                규제 기준일 {result.effective_from || getRegionRule(regionCode).effectiveFrom} · {getRegionRule(regionCode).shortName} LTV {result.ltv_pct}% · 한도 {formatPrice(result.loan_cap ?? loanCap(propertyPrice))}
              </span>
              {result.verified === false && (
                <span className="px-2 py-0.5 text-xs rounded border border-yellow-700 bg-yellow-900/30 text-yellow-400">
                  규제 확인 필요
                </span>
              )}
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 sm:gap-3">
            <ResultCard
              label="최대 대출 가능액"
              value={formatPrice(result.max_loan)}
              sub={`제한: ${result.binding_factor === 'LIMIT' ? '시가별 한도 캡' : result.binding_factor}`}
              highlight
            />
            <ResultCard
              label="필요 자기자본"
              value={formatPrice(result.required_cash)}
              sub={`보유 ${formatPrice(profile.cash)} (+취득세 별도)`}
            />
            <ResultCard
              label="실제 월 납입금"
              value={`${result.monthly_payment.toFixed(0)}만원`}
              sub={`적용 금리 ${profile.interest_rate || 3.5}% 원리금균등`}
            />
            <ResultCard
              label={`심사 DSR (스트레스 +${STRESS_DSR_ADD_RATE.toFixed(1)}%p)`}
              value={`${result.stress_dsr ?? result.dsr}%`}
              sub={`실제 DSR ${result.dsr}% · 심사금리 ${result.stress_rate ?? ((profile.interest_rate || 3.5) + STRESS_DSR_ADD_RATE)}%`}
            />
            <ResultCard
              label="LTV / 대출 한도 캡"
              value={formatPrice(Math.min(result.ltv_limit, result.loan_cap ?? loanCap(propertyPrice)))}
              sub={`LTV ${formatPrice(result.ltv_limit)} · 캡 ${formatPrice(result.loan_cap ?? loanCap(propertyPrice))}`}
            />
            <ResultCard
              label="DSR 한도 대출 (스트레스)"
              value={formatPrice(result.dsr_limit)}
              sub={`심사금리 ${result.stress_rate ?? ((profile.interest_rate || 3.5) + STRESS_DSR_ADD_RATE)}% 기준`}
            />
          </div>

          <div className="text-xs text-gray-400 px-1">
            ※ 실제 대출 심사 결과와 다를 수 있습니다. 금리·규제는 변동될 수 있으며 참고용으로만 활용하세요.
          </div>
        </div>
      )}
    </div>
  )
}
