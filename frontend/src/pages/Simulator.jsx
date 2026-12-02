import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useProfile } from '../context/ProfileContext'
import { api } from '../api/client'
import { REGION_RULE_LIST, formatPrice } from '../constants/regionRules'

const TYPE_COLOR = {
  '투기과열': 'text-red-400 bg-red-900/30 border-red-800',
  '조정':     'text-orange-400 bg-orange-900/30 border-orange-800',
  '일반':     'text-green-400 bg-green-900/30 border-green-800',
}

function ResultCard({ label, value, sub, highlight }) {
  return (
    <div className={`rounded-xl p-3.5 sm:p-4 border ${highlight ? 'bg-blue-900/20 border-blue-700' : 'bg-gray-800/60 border-gray-700'}`}>
      <p className="text-xs text-gray-500 mb-1">{label}</p>
      <p className={`text-base sm:text-lg font-bold ${highlight ? 'text-blue-400' : 'text-gray-100'}`}>{value}</p>
      {sub && <p className="text-xs text-gray-500 mt-0.5">{sub}</p>}
    </div>
  )
}

export default function Simulator() {
  const { profile, openProfileModal } = useProfile()
  const [propertyPrice, setPropertyPrice] = useState(80000)
  const [priceInput, setPriceInput] = useState('8')
  const [regionCode, setRegionCode] = useState('41135')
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
          className="text-center py-2 sm:py-1.5 text-xs font-medium rounded-lg text-gray-400 hover:text-gray-200 transition-colors"
        >
          예산 역산 계산기
        </Link>
        <span className="text-center py-2 sm:py-1.5 text-xs font-medium rounded-lg bg-blue-600 text-white">
          대출 시뮬레이터
        </span>
      </div>

      <div>
        <h1 className="text-lg sm:text-xl font-bold text-gray-100">대출 시뮬레이터</h1>
        <p className="text-xs sm:text-sm text-gray-500 mt-0.5">LTV·DSR 기준 최대 대출 가능액을 계산합니다</p>
      </div>

      {!hasProfile && (
        <div className="flex items-center justify-between gap-3 px-4 py-3 bg-yellow-900/20 border border-yellow-700 rounded-xl">
          <p className="text-xs sm:text-sm text-yellow-400">
            연소득과 보유 현금을 먼저 입력해 주세요.
          </p>
          <button
            type="button"
            onClick={openProfileModal}
            className="flex-shrink-0 px-3 py-1.5 bg-yellow-600 hover:bg-yellow-500 text-gray-950 font-semibold text-xs rounded-lg"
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
          <div className="flex justify-between text-xs text-gray-500 mt-1">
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
                className={`px-3 py-2.5 rounded-lg text-sm border transition-colors text-left ${
                  regionCode === info.code
                    ? 'bg-blue-600 border-blue-600 text-white'
                    : 'bg-gray-800 border-gray-700 text-gray-300 hover:border-gray-500'
                }`}
              >
                <p className="font-medium leading-tight text-xs sm:text-sm">{info.name}</p>
                <p className={`text-xs mt-0.5 ${regionCode === info.code ? 'text-blue-200' : 'text-gray-500'}`}>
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
              <p className="text-xs text-gray-500">자기자본</p>
              <p className="text-sm text-gray-200 font-medium">{formatPrice(profile.cash)}</p>
            </div>
            <div>
              <p className="text-xs text-gray-500">연소득</p>
              <p className="text-sm text-gray-200 font-medium">{formatPrice(profile.annual_income)}</p>
            </div>
            <div className="col-span-2 sm:col-span-1">
              <p className="text-xs text-gray-500">대출 조건</p>
              <p className="text-sm text-gray-200">{profile.interest_rate}% · {profile.loan_period}년 · {profile.is_no_home ? '무주택' : '1주택'}</p>
            </div>
          </div>
        )}

        <button
          type="button"
          onClick={calculate}
          disabled={!hasProfile || loading}
          className="w-full py-3 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-700 disabled:text-gray-500 text-white font-medium rounded-xl transition-colors"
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
                  {result.is_feasible
                    ? `자기자본 충분 · DSR ${result.dsr}%`
                    : result.cash_shortfall > 0
                      ? `자기자본 ${formatPrice(result.cash_shortfall)} 부족`
                      : `DSR ${result.dsr}% 초과 (한도 40%)`
                  }
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <span className={`px-2 py-0.5 text-xs rounded border ${TYPE_COLOR[result.region_type] ?? ''}`}>
                {result.region_type}
              </span>
              <span className="text-xs text-gray-400">LTV {result.ltv_pct}%</span>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 sm:gap-3">
            <ResultCard
              label="최대 대출 가능액"
              value={formatPrice(result.max_loan)}
              sub={`제한: ${result.binding_factor}`}
              highlight
            />
            <ResultCard
              label="필요 자기자본"
              value={formatPrice(result.required_cash)}
              sub={`보유 ${formatPrice(profile.cash)}`}
            />
            <ResultCard
              label="월 납입금"
              value={`${result.monthly_payment.toFixed(0)}만원`}
              sub="원리금균등상환"
            />
            <ResultCard
              label="DSR"
              value={`${result.dsr}%`}
              sub="40% 이내 권장"
            />
            <ResultCard
              label="LTV 한도"
              value={formatPrice(result.ltv_limit)}
              sub={`매매가 × ${result.ltv_pct}%`}
            />
            <ResultCard
              label="DSR 한도 대출"
              value={formatPrice(result.dsr_limit)}
              sub="소득 기준 최대"
            />
          </div>

          <div className="text-xs text-gray-600 px-1">
            ※ 실제 대출 심사 결과와 다를 수 있습니다. 금리·규제는 변동될 수 있으며 참고용으로만 활용하세요.
          </div>
        </div>
      )}
    </div>
  )
}
