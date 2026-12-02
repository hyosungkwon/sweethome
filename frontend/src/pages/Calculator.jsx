import { useState, useMemo, useEffect } from 'react'
import { Link } from 'react-router-dom'
import { useProfile } from '../context/ProfileContext'

const REGION_RULES = [
  { code: '41135', name: '성남시 분당구', shortName: '분당구', reg: '투기과열', ltvNoHome: 50, ltv1Home: 30 },
  { code: '41131', name: '성남시 수정구', shortName: '수정구', reg: '조정지역', ltvNoHome: 70, ltv1Home: 50 },
  { code: '41133', name: '성남시 중원구', shortName: '중원구', reg: '조정지역', ltvNoHome: 70, ltv1Home: 50 },
  { code: '41465', name: '용인시 수지구', shortName: '수지구', reg: '조정지역', ltvNoHome: 70, ltv1Home: 50 },
  { code: '41463', name: '용인시 기흥구', shortName: '기흥구', reg: '일반',     ltvNoHome: 70, ltv1Home: 60 },
  { code: '41461', name: '용인시 처인구', shortName: '처인구', reg: '일반',     ltvNoHome: 80, ltv1Home: 70 },
]

const REG_BADGE = {
  '투기과열': 'text-red-400 bg-red-900/30 border-red-800',
  '조정지역': 'text-yellow-400 bg-yellow-900/30 border-yellow-800',
  '일반':     'text-green-400 bg-green-900/30 border-green-800',
}

function fmtPrice(manwon) {
  if (manwon == null || isNaN(manwon)) return '-'
  const v = Math.round(manwon)
  if (v >= 10000) {
    const eok = Math.floor(v / 10000)
    const rem = v % 10000
    return rem > 0 ? `${eok}억 ${rem.toLocaleString()}만` : `${eok}억`
  }
  return `${v.toLocaleString()}만`
}

function calcMaxLoanFromMonthly(monthly, annualRate, years) {
  if (monthly <= 0) return 0
  const r = annualRate / 100 / 12
  const n = years * 12
  if (r === 0) return Math.floor(monthly * n)
  const factor = Math.pow(1 + r, n)
  return Math.floor(monthly * (factor - 1) / (r * factor))
}

function calcMonthlyPayment(loan, annualRate, years) {
  if (loan <= 0) return 0
  const r = annualRate / 100 / 12
  const n = years * 12
  if (r === 0) return loan / n
  const factor = Math.pow(1 + r, n)
  return loan * r * factor / (factor - 1)
}

function calcBudgetForRule({ cash, annualIncome, existingMonthly, isNoHome, interestRate, loanPeriod, rule, dsrCap, includeClosingCost }) {
  const ltvPct = isNoHome ? rule.ltvNoHome : rule.ltv1Home
  const ltvRatio = ltvPct / 100
  const effectiveCash = includeClosingCost && cash > 0 ? Math.floor(cash / 1.035) : Math.max(0, cash)

  const monthlyIncome = annualIncome > 0 ? annualIncome / 12 : 0
  const maxMonthlyNew = Math.max(0, monthlyIncome * dsrCap - existingMonthly)
  const dsrMaxLoan = calcMaxLoanFromMonthly(maxMonthlyNew, interestRate, loanPeriod)

  const ltvMaxPrice = ltvRatio < 1 ? Math.floor(effectiveCash / (1 - ltvRatio)) : effectiveCash
  const dsrMaxPrice = effectiveCash + dsrMaxLoan

  const bindingFactor = ltvMaxPrice <= dsrMaxPrice ? 'LTV' : 'DSR'
  const maxPrice = Math.min(ltvMaxPrice, dsrMaxPrice)
  const maxLoan = Math.max(0, maxPrice - effectiveCash)
  const closingCost = includeClosingCost ? Math.floor(maxPrice * 0.035) : 0
  const monthlyPayment = calcMonthlyPayment(maxLoan, interestRate, loanPeriod)
  const totalMonthly = monthlyPayment + existingMonthly
  const dsr = monthlyIncome > 0 ? Number((totalMonthly / monthlyIncome * 100).toFixed(1)) : 0

  return {
    maxPrice,
    maxLoan,
    effectiveCash,
    closingCost,
    ltvPct,
    dsrMaxLoan,
    monthlyPayment: Math.round(monthlyPayment),
    totalMonthly: Math.round(totalMonthly),
    dsr,
    bindingFactor,
  }
}

export default function Calculator() {
  const { profile, updateProfile } = useProfile()

  const [cash, setCash] = useState(profile.cash || 30000)
  const [annualIncome, setAnnualIncome] = useState(profile.annual_income || 10000)
  const [existingMonthly, setExistingMonthly] = useState(profile.existing_monthly || 0)
  const [isNoHome, setIsNoHome] = useState(profile.is_no_home ?? true)
  const [interestRate, setInterestRate] = useState(profile.interest_rate || 3.5)
  const [loanPeriod, setLoanPeriod] = useState(profile.loan_period || 30)
  const [regionCode, setRegionCode] = useState('41465')
  const [includeClosingCost, setIncludeClosingCost] = useState(true)
  const [savedNotice, setSavedNotice] = useState(false)

  useEffect(() => {
    if (profile.annual_income > 0) {
      setCash(profile.cash || 0)
      setAnnualIncome(profile.annual_income)
      setExistingMonthly(profile.existing_monthly || 0)
      setIsNoHome(profile.is_no_home ?? true)
      setInterestRate(profile.interest_rate || 3.5)
      setLoanPeriod(profile.loan_period || 30)
    }
  }, [profile])

  const selectedRule = REGION_RULES.find(r => r.code === regionCode) || REGION_RULES[0]

  const scenarios = useMemo(() => {
    const base = { cash, annualIncome, existingMonthly, isNoHome, interestRate, loanPeriod, rule: selectedRule, includeClosingCost }
    return {
      safe:     calcBudgetForRule({ ...base, dsrCap: 0.30 }),
      moderate: calcBudgetForRule({ ...base, dsrCap: 0.35 }),
      maximum:  calcBudgetForRule({ ...base, dsrCap: 0.40 }),
    }
  }, [cash, annualIncome, existingMonthly, isNoHome, interestRate, loanPeriod, selectedRule, includeClosingCost])

  const regionComparisons = useMemo(() => {
    return REGION_RULES.map(rule => ({
      rule,
      ...calcBudgetForRule({
        cash, annualIncome, existingMonthly, isNoHome, interestRate, loanPeriod,
        rule, dsrCap: 0.40, includeClosingCost,
      }),
    })).sort((a, b) => b.maxPrice - a.maxPrice)
  }, [cash, annualIncome, existingMonthly, isNoHome, interestRate, loanPeriod, includeClosingCost])

  function handleSaveToProfile() {
    updateProfile({
      cash: Number(cash) || 0,
      annual_income: Number(annualIncome) || 0,
      existing_monthly: Number(existingMonthly) || 0,
      is_no_home: isNoHome,
      interest_rate: Number(interestRate) || 3.5,
      loan_period: Number(loanPeriod) || 30,
    })
    setSavedNotice(true)
    setTimeout(() => setSavedNotice(false), 2000)
  }

  return (
    <div className="space-y-6 max-w-4xl">
      {/* 헤더 */}
      <div className="flex items-start justify-between gap-4 flex-wrap">
        <div>
          <h1 className="text-xl font-bold text-gray-100">예산 계산기</h1>
          <p className="text-sm text-gray-500 mt-0.5">
            보유 현금과 연소득으로 지역별 LTV · DSR 40% 기준 최대 매수 가능 금액을 역산합니다
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handleSaveToProfile}
            className="px-3 py-1.5 text-xs rounded-lg border border-blue-700 bg-blue-900/20 text-blue-400 hover:bg-blue-900/40 transition-colors"
          >
            {savedNotice ? '✓ 내 정보에 저장됨' : '현재 값을 내 정보에 저장'}
          </button>
          <Link
            to="/explorer"
            className="px-3 py-1.5 text-xs rounded-lg border border-gray-700 text-gray-300 hover:border-gray-500 hover:text-gray-100 transition-colors"
          >
            지역탐색 →
          </Link>
        </div>
      </div>

      {/* 입력 패널 */}
      <div className="card space-y-5">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {/* 보유 현금 */}
          <div>
            <div className="flex justify-between items-center mb-1.5">
              <label className="text-xs font-medium text-gray-300">보유 현금 (만원)</label>
              <span className="text-xs font-semibold text-blue-400">{fmtPrice(cash)}</span>
            </div>
            <input
              type="number"
              min={0}
              step={1000}
              value={cash}
              onChange={e => setCash(Math.max(0, Number(e.target.value) || 0))}
              className="w-full px-3 py-2 bg-gray-800 border border-gray-700 rounded-lg text-sm text-gray-100 focus:outline-none focus:border-blue-500"
            />
            <input
              type="range"
              min={5000}
              max={150000}
              step={1000}
              value={Math.min(150000, cash)}
              onChange={e => setCash(Number(e.target.value))}
              className="w-full mt-2 accent-blue-500"
            />
          </div>

          {/* 연소득 */}
          <div>
            <div className="flex justify-between items-center mb-1.5">
              <label className="text-xs font-medium text-gray-300">세전 연소득 (만원 · 부부합산 가능)</label>
              <span className="text-xs font-semibold text-blue-400">{fmtPrice(annualIncome)}</span>
            </div>
            <input
              type="number"
              min={0}
              step={500}
              value={annualIncome}
              onChange={e => setAnnualIncome(Math.max(0, Number(e.target.value) || 0))}
              className="w-full px-3 py-2 bg-gray-800 border border-gray-700 rounded-lg text-sm text-gray-100 focus:outline-none focus:border-blue-500"
            />
            <input
              type="range"
              min={3000}
              max={30000}
              step={500}
              value={Math.min(30000, annualIncome)}
              onChange={e => setAnnualIncome(Number(e.target.value))}
              className="w-full mt-2 accent-blue-500"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4">
          {/* 기존 대출 월 상환액 */}
          <div>
            <label className="block text-xs font-medium text-gray-400 mb-1">기존 월 상환액 (만원)</label>
            <input
              type="number"
              min={0}
              step={10}
              value={existingMonthly}
              onChange={e => setExistingMonthly(Math.max(0, Number(e.target.value) || 0))}
              className="w-full px-3 py-2 bg-gray-800 border border-gray-700 rounded-lg text-sm text-gray-100 focus:outline-none focus:border-blue-500"
            />
          </div>

          {/* 예상 금리 */}
          <div>
            <label className="block text-xs font-medium text-gray-400 mb-1">예상 금리 (%)</label>
            <input
              type="number"
              min={1}
              max={10}
              step={0.1}
              value={interestRate}
              onChange={e => setInterestRate(Math.max(0.1, Number(e.target.value) || 3.5))}
              className="w-full px-3 py-2 bg-gray-800 border border-gray-700 rounded-lg text-sm text-gray-100 focus:outline-none focus:border-blue-500"
            />
          </div>

          {/* 대출 기간 */}
          <div>
            <label className="block text-xs font-medium text-gray-400 mb-1">대출 기간</label>
            <select
              value={loanPeriod}
              onChange={e => setLoanPeriod(Number(e.target.value))}
              className="w-full px-3 py-2 bg-gray-800 border border-gray-700 rounded-lg text-sm text-gray-100 focus:outline-none focus:border-blue-500"
            >
              <option value={20}>20년</option>
              <option value={30}>30년</option>
              <option value={35}>35년</option>
              <option value={40}>40년</option>
            </select>
          </div>

          {/* 주택 보유 여부 */}
          <div>
            <label className="block text-xs font-medium text-gray-400 mb-1">주택 보유 여부</label>
            <div className="grid grid-cols-2 gap-1.5">
              <button
                type="button"
                onClick={() => setIsNoHome(true)}
                className={`py-2 text-xs rounded-lg border transition-colors ${
                  isNoHome
                    ? 'bg-blue-600/20 border-blue-500 text-blue-400 font-medium'
                    : 'bg-gray-800 border-gray-700 text-gray-400 hover:text-gray-200'
                }`}
              >
                무주택
              </button>
              <button
                type="button"
                onClick={() => setIsNoHome(false)}
                className={`py-2 text-xs rounded-lg border transition-colors ${
                  !isNoHome
                    ? 'bg-blue-600/20 border-blue-500 text-blue-400 font-medium'
                    : 'bg-gray-800 border-gray-700 text-gray-400 hover:text-gray-200'
                }`}
              >
                1주택
              </button>
            </div>
          </div>
        </div>

        {/* 희망 지역 & 부대비용 옵션 */}
        <div className="flex flex-wrap items-center justify-between gap-4 pt-2 border-t border-gray-800">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-xs text-gray-400 mr-1">기준 지역:</span>
            {REGION_RULES.map(r => (
              <button
                key={r.code}
                type="button"
                onClick={() => setRegionCode(r.code)}
                className={`px-2.5 py-1 text-xs rounded-lg border transition-colors ${
                  regionCode === r.code
                    ? 'bg-blue-600/20 border-blue-500 text-blue-400 font-medium'
                    : 'bg-gray-800/70 border-gray-700 text-gray-400 hover:text-gray-200'
                }`}
              >
                {r.shortName} ({isNoHome ? r.ltvNoHome : r.ltv1Home}%)
              </button>
            ))}
          </div>

          <label className="inline-flex items-center gap-2 text-xs text-gray-400 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={includeClosingCost}
              onChange={e => setIncludeClosingCost(e.target.checked)}
              className="rounded border-gray-600 bg-gray-800 text-blue-500"
            />
            취득세·중개보수 버퍼(3.5%) 제외
          </label>
        </div>
      </div>

      {/* 3단계 시나리오 카드 */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {[
          {
            key: 'safe',
            badge: '안정 예산 (DSR 30%)',
            desc: '생활비 여유 확보 · 금리 인상 대비',
            accent: 'border-green-800/60 bg-green-900/10',
            priceColor: 'text-green-400',
            data: scenarios.safe,
          },
          {
            key: 'moderate',
            badge: '적정 예산 (DSR 35%)',
            desc: '실거주 균형 추천 구간',
            accent: 'border-blue-700/70 bg-blue-900/15',
            priceColor: 'text-blue-400',
            data: scenarios.moderate,
          },
          {
            key: 'maximum',
            badge: '최대 한도 (DSR 40%)',
            desc: `법정 상한 · ${scenarios.maximum.bindingFactor} 제약`,
            accent: 'border-orange-800/60 bg-orange-900/10',
            priceColor: 'text-orange-400',
            data: scenarios.maximum,
          },
        ].map(({ key, badge, desc, accent, priceColor, data }) => (
          <div key={key} className={`rounded-xl p-4 border space-y-3 ${accent}`}>
            <div>
              <p className="text-xs font-semibold text-gray-300">{badge}</p>
              <p className="text-xs text-gray-500 mt-0.5">{desc}</p>
            </div>
            <div>
              <p className="text-xs text-gray-500">최대 매수 가능가</p>
              <p className={`text-2xl font-bold mt-0.5 ${priceColor}`}>{fmtPrice(data.maxPrice)}</p>
            </div>
            <div className="space-y-1 pt-2 border-t border-gray-800/80 text-xs">
              <div className="flex justify-between">
                <span className="text-gray-500">대출 가능액</span>
                <span className="text-gray-200 font-medium">{fmtPrice(data.maxLoan)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">투입 자기자본</span>
                <span className="text-gray-300">{fmtPrice(data.effectiveCash)}</span>
              </div>
              {includeClosingCost && (
                <div className="flex justify-between">
                  <span className="text-gray-500">부대비용 유보(3.5%)</span>
                  <span className="text-gray-400">{fmtPrice(data.closingCost)}</span>
                </div>
              )}
              <div className="flex justify-between">
                <span className="text-gray-500">월 원리금 상환</span>
                <span className="text-gray-200 font-medium">월 {data.monthlyPayment.toLocaleString()}만원</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">총 DSR / 제한요인</span>
                <span className="text-gray-300">{data.dsr}% ({data.bindingFactor})</span>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* 6개 구별 최대 매수 가능가 비교표 */}
      <div className="card">
        <div className="flex items-center justify-between mb-3">
          <div>
            <h2 className="text-sm font-semibold text-gray-200">성남·용인 6개 구별 최대 매수 가능가 비교</h2>
            <p className="text-xs text-gray-500 mt-0.5">DSR 40% 상한 · 현재 입력한 현금과 연소득 기준</p>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-gray-800 text-gray-500">
                <th className="text-left py-2 pr-3 font-medium">지역</th>
                <th className="text-center py-2 px-2 font-medium">규제</th>
                <th className="text-center py-2 px-2 font-medium">적용 LTV</th>
                <th className="text-right py-2 px-2 font-medium">최대 매수가</th>
                <th className="text-right py-2 px-2 font-medium">최대 대출</th>
                <th className="text-right py-2 px-2 font-medium">월 상환액</th>
                <th className="text-center py-2 pl-2 font-medium">제한 요인</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-800/60">
              {regionComparisons.map(row => {
                const isSelected = row.rule.code === regionCode
                return (
                  <tr
                    key={row.rule.code}
                    onClick={() => setRegionCode(row.rule.code)}
                    className={`cursor-pointer transition-colors ${
                      isSelected ? 'bg-blue-900/20' : 'hover:bg-gray-800/40'
                    }`}
                  >
                    <td className="py-2.5 pr-3 font-medium text-gray-200">
                      {row.rule.name}
                      {isSelected && <span className="ml-1.5 text-[10px] text-blue-400">● 선택</span>}
                    </td>
                    <td className="py-2.5 px-2 text-center">
                      <span className={`px-1.5 py-0.5 rounded border text-[11px] ${REG_BADGE[row.rule.reg]}`}>
                        {row.rule.reg}
                      </span>
                    </td>
                    <td className="py-2.5 px-2 text-center text-gray-300">{row.ltvPct}%</td>
                    <td className="py-2.5 px-2 text-right font-bold text-gray-100">{fmtPrice(row.maxPrice)}</td>
                    <td className="py-2.5 px-2 text-right text-gray-300">{fmtPrice(row.maxLoan)}</td>
                    <td className="py-2.5 px-2 text-right text-gray-300">월 {row.monthlyPayment.toLocaleString()}만</td>
                    <td className="py-2.5 pl-2 text-center">
                      <span className={`px-1.5 py-0.5 rounded text-[11px] ${
                        row.bindingFactor === 'LTV'
                          ? 'bg-purple-900/30 text-purple-300'
                          : 'bg-cyan-900/30 text-cyan-300'
                      }`}>
                        {row.bindingFactor}
                      </span>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
