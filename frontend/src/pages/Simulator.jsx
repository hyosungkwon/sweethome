import { useState, useEffect } from 'react'
import { useProfile } from '../context/ProfileContext'
import { api } from '../api/client'

const REGION_RULES = {
  "41131": { name: "성남시 수정구", type: "조정" },
  "41133": { name: "성남시 중원구", type: "조정" },
  "41135": { name: "성남시 분당구", type: "투기과열" },
  "41461": { name: "용인시 처인구", type: "일반" },
  "41463": { name: "용인시 기흥구", type: "일반" },
  "41465": { name: "용인시 수지구", type: "조정" },
}

const TYPE_COLOR = {
  "투기과열": "text-red-400 bg-red-900/30 border-red-800",
  "조정":     "text-orange-400 bg-orange-900/30 border-orange-800",
  "일반":     "text-green-400 bg-green-900/30 border-green-800",
}

function formatPrice(v) {
  if (!v && v !== 0) return '-'
  if (v >= 10000) {
    const eok = Math.floor(v / 10000)
    const rem = v % 10000
    return rem > 0 ? `${eok}억 ${rem.toLocaleString()}만` : `${eok}억`
  }
  return `${v.toLocaleString()}만`
}

function ResultCard({ label, value, sub, highlight }) {
  return (
    <div className={`rounded-xl p-4 border ${highlight ? 'bg-blue-900/20 border-blue-700' : 'bg-gray-800/60 border-gray-700'}`}>
      <p className="text-xs text-gray-500 mb-1">{label}</p>
      <p className={`text-lg font-bold ${highlight ? 'text-blue-400' : 'text-gray-100'}`}>{value}</p>
      {sub && <p className="text-xs text-gray-500 mt-0.5">{sub}</p>}
    </div>
  )
}

export default function Simulator() {
  const { profile } = useProfile()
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
    if (!isNaN(num)) {
      const manwon = String(val).includes('.') && num < 1000
        ? Math.round(num * 10000)
        : Math.round(num)
      setPropertyPrice(manwon)
    }
  }

  const sliderEok = propertyPrice / 10000
  const regionInfo = REGION_RULES[regionCode]

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-xl font-bold text-gray-100">대출 시뮬레이터</h1>
        <p className="text-sm text-gray-500 mt-0.5">LTV·DSR 기준 최대 대출 가능액을 계산합니다</p>
      </div>

      {!hasProfile && (
        <div className="flex items-center gap-3 px-4 py-3 bg-yellow-900/20 border border-yellow-700 rounded-xl">
          <svg className="w-5 h-5 text-yellow-500 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8}
              d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
          </svg>
          <p className="text-sm text-yellow-400">
            상단 우측 <strong>내 정보</strong> 버튼에서 연소득을 먼저 입력해 주세요.
          </p>
        </div>
      )}

      {/* 입력 패널 */}
      <div className="card space-y-5">
        {/* 매매가 */}
        <div>
          <div className="flex items-center justify-between mb-2">
            <label className="text-sm text-gray-300 font-medium">매매가</label>
            <div className="flex items-center gap-1">
              <input
                type="number"
                step="any"
                className="w-20 px-2 py-1 bg-gray-800 border border-gray-700 rounded-lg text-sm text-gray-100 text-right focus:outline-none focus:border-blue-500"
                value={priceInput}
                onChange={e => handlePriceInput(e.target.value)}
              />
              <span className="text-sm text-gray-500">억</span>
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
          <div className="flex justify-between text-xs text-gray-600 mt-0.5">
            <span>1억</span>
            <span className="text-blue-400 font-medium">{formatPrice(propertyPrice)}</span>
            <span>30억</span>
          </div>
        </div>

        {/* 지역 선택 */}
        <div>
          <label className="block text-sm text-gray-300 font-medium mb-2">규제 지역</label>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
            {Object.entries(REGION_RULES).map(([code, info]) => (
              <button
                key={code}
                onClick={() => setRegionCode(code)}
                className={`px-3 py-2.5 rounded-lg text-sm border transition-colors text-left ${
                  regionCode === code
                    ? 'bg-blue-600 border-blue-600 text-white'
                    : 'bg-gray-800 border-gray-700 text-gray-400 hover:border-gray-500'
                }`}
              >
                <p className="font-medium leading-tight">{info.name}</p>
                <p className={`text-xs mt-0.5 ${regionCode === code ? 'text-blue-200' : 'text-gray-600'}`}>
                  {info.type}
                </p>
              </button>
            ))}
          </div>
        </div>

        {/* 프로필 요약 */}
        {hasProfile && (
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 pt-1 border-t border-gray-800">
            <div>
              <p className="text-xs text-gray-600">자기자본</p>
              <p className="text-sm text-gray-300">{formatPrice(profile.cash)}</p>
            </div>
            <div>
              <p className="text-xs text-gray-600">연소득</p>
              <p className="text-sm text-gray-300">{formatPrice(profile.annual_income)}</p>
            </div>
            <div>
              <p className="text-xs text-gray-600">대출 조건</p>
              <p className="text-sm text-gray-300">{profile.interest_rate}% · {profile.loan_period}년 · {profile.is_no_home ? '무주택' : '1주택'}</p>
            </div>
          </div>
        )}

        <button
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
          <div className={`flex items-center gap-3 px-4 py-3 rounded-xl border ${
            result.is_feasible
              ? 'bg-green-900/20 border-green-700'
              : 'bg-red-900/20 border-red-700'
          }`}>
            <span className="text-2xl">{result.is_feasible ? '✅' : '❌'}</span>
            <div>
              <p className={`text-sm font-bold ${result.is_feasible ? 'text-green-400' : 'text-red-400'}`}>
                {result.is_feasible ? '매입 가능' : '매입 어려움'}
              </p>
              <p className="text-xs text-gray-500">
                {result.is_feasible
                  ? `자기자본 충분 · DSR ${result.dsr}%`
                  : result.cash_shortfall > 0
                    ? `자기자본 ${formatPrice(result.cash_shortfall)} 부족`
                    : `DSR ${result.dsr}% 초과 (한도 40%)`
                }
              </p>
            </div>
            <div className="ml-auto flex items-center gap-2">
              <span className={`px-2 py-0.5 text-xs rounded border ${TYPE_COLOR[result.region_type] ?? ''}`}>
                {result.region_type}
              </span>
              <span className="text-xs text-gray-500">LTV {result.ltv_pct}%</span>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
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

          <div className="text-xs text-gray-700 px-1">
            ※ 실제 대출 심사 결과와 다를 수 있습니다. 금리·규제는 변동될 수 있으며 참고용으로만 활용하세요.
          </div>
        </div>
      )}
    </div>
  )
}
