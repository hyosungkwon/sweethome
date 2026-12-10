import { useState, useMemo } from 'react'
import { Link } from 'react-router-dom'
import { calcHoldVsBuy, formatPrice } from '../constants/regionRules'
import { useProfile } from '../context/ProfileContext'

export default function HoldVsBuy() {
  const { profile } = useProfile()

  const [propertyPrice, setPropertyPrice] = useState(97000)
  const [cash, setCash] = useState(profile.cash > 0 ? profile.cash : 45000)
  const [loanRate, setLoanRate] = useState(5.1)
  const [depositRate, setDepositRate] = useState(3.5)
  const [monthlyRent, setMonthlyRent] = useState(170)
  const [rentDeposit, setRentDeposit] = useState(10000)
  const [years, setYears] = useState(2)
  const [acqTaxRate, setAcqTaxRate] = useState(3.8)
  const [includeAcqInTable, setIncludeAcqInTable] = useState(true)

  const result = useMemo(() => calcHoldVsBuy({
    property_price: propertyPrice,
    cash,
    loan_rate: loanRate,
    deposit_rate: depositRate,
    monthly_rent: monthlyRent,
    rent_deposit: rentDeposit,
    years,
    acq_tax_rate: acqTaxRate,
  }), [propertyPrice, cash, loanRate, depositRate, monthlyRent, rentDeposit, years, acqTaxRate])

  const p = result.primary

  function applyGiheungPreset() {
    setPropertyPrice(97000)
    setCash(45000)
    setLoanRate(5.1)
    setDepositRate(3.5)
    setMonthlyRent(170)
    setRentDeposit(10000)
    setYears(2)
    setAcqTaxRate(3.8)
  }

  return (
    <div className="space-y-5 sm:space-y-6 max-w-4xl">
      {/* 공용 계산기 전환 탭 */}
      <div className="grid grid-cols-3 gap-1 p-1 bg-gray-900 border border-gray-800 rounded-xl sm:max-w-md">
        <Link to="/calculator" className="text-center py-2 sm:py-1.5 text-xs font-medium rounded-lg text-gray-400 hover:text-gray-200 transition-colors">
          예산 역산
        </Link>
        <Link to="/simulator" className="text-center py-2 sm:py-1.5 text-xs font-medium rounded-lg text-gray-400 hover:text-gray-200 transition-colors">
          대출 한도
        </Link>
        <span className="text-center py-2 sm:py-1.5 text-xs font-medium rounded-lg bg-blue-600 text-white">
          매수 vs 월세
        </span>
      </div>

      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div>
          <h1 className="text-lg sm:text-xl font-bold text-gray-100">매수 vs 보유(월세) 손익분기 계산기</h1>
          <p className="text-xs sm:text-sm text-gray-500 mt-0.5">
            지금 매수할 때와 월세·예금을 유지할 때의 누적 비용이 같아지는 손익분기 집값을 계산합니다
          </p>
        </div>
        <button
          type="button"
          onClick={applyGiheungPreset}
          className="px-3 py-1.5 text-xs rounded-lg border border-blue-700 bg-blue-900/20 text-blue-300 hover:bg-blue-900/40"
        >
          기흥 9.7억 기준값 불러오기
        </button>
      </div>

      {/* 입력 패널 */}
      <div className="card grid grid-cols-2 md:grid-cols-4 gap-3 sm:gap-4 text-xs">
        <div>
          <div className="flex justify-between mb-1">
            <label className="text-gray-400">매매가 (만원)</label>
            <span className="text-blue-400 font-semibold">{formatPrice(propertyPrice)}</span>
          </div>
          <input
            type="number"
            inputMode="numeric"
            step={1000}
            value={propertyPrice}
            onChange={e => setPropertyPrice(Math.max(0, Number(e.target.value) || 0))}
            className="w-full px-3 py-2 bg-gray-800 border border-gray-700 rounded-lg text-sm text-gray-100"
          />
        </div>

        <div>
          <div className="flex justify-between mb-1">
            <label className="text-gray-400">자기자본 (만원)</label>
            <span className="text-blue-400 font-semibold">{formatPrice(cash)}</span>
          </div>
          <input
            type="number"
            inputMode="numeric"
            step={1000}
            value={cash}
            onChange={e => setCash(Math.max(0, Number(e.target.value) || 0))}
            className="w-full px-3 py-2 bg-gray-800 border border-gray-700 rounded-lg text-sm text-gray-100"
          />
        </div>

        <div>
          <label className="block text-gray-400 mb-1">대출 금리 (%)</label>
          <input
            type="number"
            inputMode="decimal"
            step={0.1}
            value={loanRate}
            onChange={e => setLoanRate(Math.max(0, Number(e.target.value) || 0))}
            className="w-full px-3 py-2 bg-gray-800 border border-gray-700 rounded-lg text-sm text-gray-100"
          />
        </div>

        <div>
          <label className="block text-gray-400 mb-1">예금 금리 (%)</label>
          <input
            type="number"
            inputMode="decimal"
            step={0.1}
            value={depositRate}
            onChange={e => setDepositRate(Math.max(0, Number(e.target.value) || 0))}
            className="w-full px-3 py-2 bg-gray-800 border border-gray-700 rounded-lg text-sm text-gray-100"
          />
        </div>

        <div>
          <label className="block text-gray-400 mb-1">현재 월세 (만원)</label>
          <input
            type="number"
            inputMode="numeric"
            step={10}
            value={monthlyRent}
            onChange={e => setMonthlyRent(Math.max(0, Number(e.target.value) || 0))}
            className="w-full px-3 py-2 bg-gray-800 border border-gray-700 rounded-lg text-sm text-gray-100"
          />
        </div>

        <div>
          <div className="flex justify-between mb-1">
            <label className="text-gray-400">월세 보증금 (만원)</label>
            <span className="text-gray-400">{formatPrice(rentDeposit)}</span>
          </div>
          <input
            type="number"
            inputMode="numeric"
            step={1000}
            value={rentDeposit}
            onChange={e => setRentDeposit(Math.max(0, Number(e.target.value) || 0))}
            className="w-full px-3 py-2 bg-gray-800 border border-gray-700 rounded-lg text-sm text-gray-100"
          />
        </div>

        <div>
          <label className="block text-gray-400 mb-1">비교 기간 (년)</label>
          <select
            value={years}
            onChange={e => setYears(Number(e.target.value))}
            className="w-full px-3 py-2 bg-gray-800 border border-gray-700 rounded-lg text-sm text-gray-100"
          >
            {[1, 2, 3, 5].map(y => (
              <option key={y} value={y}>{y}년</option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-gray-400 mb-1">취득세+중개보수 (%)</label>
          <input
            type="number"
            inputMode="decimal"
            step={0.1}
            value={acqTaxRate}
            onChange={e => setAcqTaxRate(Math.max(0, Number(e.target.value) || 0))}
            className="w-full px-3 py-2 bg-gray-800 border border-gray-700 rounded-lg text-sm text-gray-100"
          />
        </div>
      </div>

      {/* 핵심 손익분기 결과 카드 */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 sm:gap-4">
        <div className="rounded-xl p-4 border border-blue-700/70 bg-blue-950/20 space-y-2">
          <p className="text-xs font-semibold text-blue-300">
            {years}년 뒤 손익분기 집값 (취득세·중개보수 {acqTaxRate}% 포함)
          </p>
          <div className="flex items-baseline gap-3 flex-wrap">
            <span className="text-2xl font-bold text-blue-400">{formatPrice(p.breakeven_aftertax)}</span>
            <span className="text-xs text-gray-400">
              (세후 · 매수가 대비 +{p.required_rise_pct_aftertax}%)
            </span>
          </div>
          <p className="text-xs text-gray-400">
            세전 예금이자 기준: <strong className="text-gray-200">{formatPrice(p.breakeven_pretax)}</strong> (+{p.required_rise_pct_pretax}%)
          </p>
        </div>

        <div className="rounded-xl p-4 border border-gray-700 bg-gray-900/70 space-y-2">
          <p className="text-xs font-semibold text-gray-300">
            {years}년 순이자 손익분기 (취득·중개비용 제외)
          </p>
          <div className="flex items-baseline gap-3 flex-wrap">
            <span className="text-2xl font-bold text-emerald-400">{formatPrice(p.breakeven_pretax_ex_acq)}</span>
            <span className="text-xs text-gray-400">(세전)</span>
          </div>
          <p className="text-xs text-gray-400">
            세후(예금이자 15.4% 과세) 기준: <strong className="text-gray-200">{formatPrice(p.breakeven_aftertax_ex_acq)}</strong>
          </p>
        </div>
      </div>

      {/* 연간 비용 분해 */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
        <div className="card space-y-1.5">
          <h2 className="text-sm font-semibold text-gray-200 mb-2">🏠 즉시 매수 시 연간 비용</h2>
          <div className="flex justify-between"><span className="text-gray-500">대출금 ({loanRate}%)</span><span className="text-gray-200">{formatPrice(p.loan_amount)}</span></div>
          <div className="flex justify-between"><span className="text-gray-500">연간 대출이자</span><span className="text-red-400 font-semibold">{formatPrice(p.annual_loan_interest)}/년</span></div>
          <div className="flex justify-between"><span className="text-gray-500">취득세·중개보수 ({years}년 상각)</span><span className="text-orange-400">{formatPrice(p.annual_acq_amort)}/년 (총 {formatPrice(p.closing_cost)})</span></div>
          <div className="flex justify-between pt-1.5 border-t border-gray-800 font-semibold">
            <span className="text-gray-300">매수 연간 총비용</span>
            <span className="text-gray-100">{formatPrice(p.annual_buy_cost)}/년</span>
          </div>
        </div>

        <div className="card space-y-1.5">
          <h2 className="text-sm font-semibold text-gray-200 mb-2">💵 월세 유지 시 연간 비용</h2>
          <div className="flex justify-between"><span className="text-gray-500">가용 예금 (자기자본 − 보증금)</span><span className="text-gray-200">{formatPrice(p.idle_cash)}</span></div>
          <div className="flex justify-between"><span className="text-gray-500">연간 월세 지출</span><span className="text-red-400 font-semibold">{formatPrice(p.annual_rent)}/년</span></div>
          <div className="flex justify-between"><span className="text-gray-500">예금이자 수익 (세후 15.4%)</span><span className="text-emerald-400">-{formatPrice(p.annual_deposit_interest_aftertax)}/년 (세전 -{formatPrice(p.annual_deposit_interest_pretax)})</span></div>
          <div className="flex justify-between pt-1.5 border-t border-gray-800 font-semibold">
            <span className="text-gray-300">유지 연간 순비용 (세후)</span>
            <span className="text-gray-100">{formatPrice(p.annual_hold_cost_aftertax)}/년</span>
          </div>
        </div>
      </div>

      {/* 금리 민감도 표 (4.5 / 5.1 / 6.0% × 1·2·3년) */}
      <div className="card space-y-3">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <div>
            <h2 className="text-sm font-semibold text-gray-200">금리 × 보유기간 손익분기 민감도 (세후 기준)</h2>
            <p className="text-xs text-gray-500 mt-0.5">해당 시점 집값이 아래 금액 이상 오르면 매수가 유리합니다</p>
          </div>
          <label className="inline-flex items-center gap-1.5 text-xs text-gray-400 cursor-pointer">
            <input
              type="checkbox"
              checked={includeAcqInTable}
              onChange={e => setIncludeAcqInTable(e.target.checked)}
              className="w-3.5 h-3.5 rounded bg-gray-800 border-gray-600"
            />
            취득·중개비용 포함
          </label>
        </div>

        <div className="overflow-x-auto h-scroll-hint">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-gray-800 text-gray-500">
                <th className="text-left py-2 pr-2">대출금리</th>
                <th className="text-right py-2 px-2">1년 손익분기</th>
                <th className="text-right py-2 px-2">2년 손익분기</th>
                <th className="text-right py-2 pl-2">3년 손익분기</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-800/60">
              {result.sensitivity.map(row => {
                const isCurrent = Math.abs(row.loan_rate - loanRate) < 0.01
                const pick = (d) => includeAcqInTable ? d.breakeven_aftertax : d.breakeven_aftertax_ex_acq
                return (
                  <tr key={row.loan_rate} className={isCurrent ? 'bg-blue-900/20 font-semibold' : ''}>
                    <td className="py-2.5 pr-2 text-gray-200">
                      {row.loan_rate.toFixed(1)}% {isCurrent && <span className="text-[10px] text-blue-400">● 현재</span>}
                    </td>
                    <td className="py-2.5 px-2 text-right text-gray-200">{formatPrice(pick(row.y1))}</td>
                    <td className="py-2.5 px-2 text-right text-blue-400">{formatPrice(pick(row.y2))}</td>
                    <td className="py-2.5 pl-2 text-right text-gray-200">{formatPrice(pick(row.y3))}</td>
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
