/**
 * 성남시·용인시 6개 구 행정표준코드(LAWD_CD) 및 대출 규제·계산 단일 기준 모듈.
 *
 * 백엔드 정본과 1:1 동일하게 유지합니다:
 * - 규칙 상수: backend/services/region_rules.py
 * - 대출/예산 공식: backend/services/simulator.py
 */

// 수도권 스트레스 DSR 가산 금리 (%p) — 금융위 가계부채 관리방안(2025-10-15 / 2026-06-30)
export const STRESS_DSR_ADD_RATE = 3.0

// 뉴스 하이라이트 최소 영향도 (backend/services/news_analyzer.py::NEWS_HIGHLIGHT_MIN_IMPACT 동일)
export const NEWS_HIGHLIGHT_MIN_IMPACT = 4

// 36개월 데이터 기준 예측 신뢰도 등급 월 수 상수 (backend/services/predictor_light.py 동일)
export const PRED_CONF_HIGH_MONTHS = 30
export const PRED_CONF_MID_MONTHS = 18

export const REGION_RULES = {
  '41131': {
    code: '41131',
    name: '성남시 수정구',
    shortName: '수정구',
    shortFullName: '성남 수정구',
    sigungu: '수정구',
    type: '투기과열',
    regulationType: '투기과열지구·조정대상지역',
    ltvNoHome: 40,
    ltv1Home: 0,
    isTohe: true,
    effectiveFrom: '2025-10-15',
    source: '국토부·금융위 10·15 주택시장 안정화 대책(2025-10-15) / 국토교통부 공고 제2026-883호 유지',
    verified: true,
  },
  '41133': {
    code: '41133',
    name: '성남시 중원구',
    shortName: '중원구',
    shortFullName: '성남 중원구',
    sigungu: '중원구',
    type: '투기과열',
    regulationType: '투기과열지구·조정대상지역',
    ltvNoHome: 40,
    ltv1Home: 0,
    isTohe: true,
    effectiveFrom: '2025-10-15',
    source: '국토부·금융위 10·15 주택시장 안정화 대책(2025-10-15) / 국토교통부 공고 제2026-883호 유지',
    verified: true,
  },
  '41135': {
    code: '41135',
    name: '성남시 분당구',
    shortName: '분당구',
    shortFullName: '성남 분당구',
    sigungu: '분당구',
    type: '투기과열',
    regulationType: '투기과열지구·조정대상지역',
    ltvNoHome: 40,
    ltv1Home: 0,
    isTohe: true,
    effectiveFrom: '2025-10-15',
    source: '국토부·금융위 10·15 주택시장 안정화 대책(2025-10-15) / 국토교통부 공고 제2026-883호 유지',
    verified: true,
  },
  '41461': {
    code: '41461',
    name: '용인시 처인구',
    shortName: '처인구',
    shortFullName: '용인 처인구',
    sigungu: '처인구',
    type: '일반',
    regulationType: '일반',
    ltvNoHome: 70,
    ltv1Home: 60,
    isTohe: false,
    effectiveFrom: '2026-07-01',
    source: '국토교통부 공고 제2026-883호 비규제 유지 / 금융위 비규제 일반 무주택 70%(생애최초 80%)',
    verified: true,
  },
  '41463': {
    code: '41463',
    name: '용인시 기흥구',
    shortName: '기흥구',
    shortFullName: '용인 기흥구',
    sigungu: '기흥구',
    type: '투기과열',
    regulationType: '투기과열지구·조정대상지역',
    ltvNoHome: 40,
    ltv1Home: 0,
    isTohe: true,
    effectiveFrom: '2026-07-01',
    toheUntil: '2027-12-31',
    source: '국토교통부 공고 제2026-883호 / 보도자료 2026-06-30',
    verified: true,
  },
  '41465': {
    code: '41465',
    name: '용인시 수지구',
    shortName: '수지구',
    shortFullName: '용인 수지구',
    sigungu: '수지구',
    type: '투기과열',
    regulationType: '투기과열지구·조정대상지역',
    ltvNoHome: 40,
    ltv1Home: 0,
    isTohe: true,
    effectiveFrom: '2025-10-15',
    source: '국토부·금융위 10·15 주택시장 안정화 대책(2025-10-15) / 국토교통부 공고 제2026-883호 유지',
    verified: true,
  },
}

export const REGION_RULE_LIST = [
  REGION_RULES['41135'],
  REGION_RULES['41131'],
  REGION_RULES['41133'],
  REGION_RULES['41465'],
  REGION_RULES['41463'],
  REGION_RULES['41461'],
]

export const DEFAULT_REGION_RULE = {
  code: '',
  name: '기타',
  shortName: '기타',
  shortFullName: '기타',
  sigungu: '',
  type: '일반',
  regulationType: '일반',
  ltvNoHome: 70,
  ltv1Home: 60,
  isTohe: false,
  effectiveFrom: '2026-07-01',
  source: '비규제지역 기본 기준',
  verified: false,
}

export function getRegionRule(dongOrLawdCode) {
  const code = String(dongOrLawdCode || '').slice(0, 5)
  return REGION_RULES[code] || DEFAULT_REGION_RULE
}

/**
 * 수도권 시가 구간별 주담대 한도 캡 (만원 단위).
 * 정본: backend/services/simulator.py::loan_cap
 */
export function loanCap(price) {
  if (price <= 150000) return 60000
  if (price <= 250000) return 40000
  return 20000
}

export function formatPrice(manwon) {
  if (manwon == null || isNaN(manwon)) return '-'
  const v = Math.round(manwon)
  if (v < 0) return `-${formatPrice(-v)}`
  if (v >= 10000) {
    const eok = Math.floor(v / 10000)
    const rem = v % 10000
    return rem > 0 ? `${eok}억 ${rem.toLocaleString()}만` : `${eok}억`
  }
  return `${v.toLocaleString()}만`
}

export function calcMonthlyPayment(loan, annualRate, years) {
  if (!loan || loan <= 0) return 0
  const r = annualRate / 100 / 12
  const n = years * 12
  if (r === 0) return loan / n
  const factor = Math.pow(1 + r, n)
  return (loan * r * factor) / (factor - 1)
}

export function calcMaxLoanFromMonthly(monthly, annualRate, years) {
  if (!monthly || monthly <= 0) return 0
  const r = annualRate / 100 / 12
  const n = years * 12
  if (r === 0) return Math.floor(monthly * n)
  const factor = Math.pow(1 + r, n)
  return Math.floor((monthly * (factor - 1)) / (r * factor))
}

/**
 * 대출 시뮬레이션 (LTV + 스트레스 DSR + 시가별 대출한도 캡).
 * 정본: backend/services/simulator.py::simulate
 */
export function simulateLoan({
  property_price,
  cash = 0,
  annual_income = 0,
  existing_monthly = 0,
  is_no_home = true,
  interest_rate = 3.5,
  loan_period = 30,
  region_code = '41135',
}) {
  const code = String(region_code || '').slice(0, 5)
  const rule = REGION_RULES[code] || DEFAULT_REGION_RULE

  const ltv_pct = is_no_home ? rule.ltvNoHome : rule.ltv1Home
  const ltv_limit = Math.floor((property_price * ltv_pct) / 100)
  const cap_limit = loanCap(property_price)

  const stress_rate = Number((interest_rate + STRESS_DSR_ADD_RATE).toFixed(2))
  const monthly_income = annual_income > 0 ? annual_income / 12 : 0
  const max_monthly_new = Math.max(0, monthly_income * 0.4 - existing_monthly)
  const dsr_limit = calcMaxLoanFromMonthly(max_monthly_new, stress_rate, loan_period)

  const max_loan = Math.min(ltv_limit, dsr_limit, cap_limit)
  const required_cash = property_price - max_loan

  const monthly_payment = calcMonthlyPayment(max_loan, interest_rate, loan_period)
  const total_monthly = monthly_payment + existing_monthly
  const dsr = monthly_income > 0 ? Number(((total_monthly / monthly_income) * 100).toFixed(1)) : 0

  const stress_monthly_payment = calcMonthlyPayment(max_loan, stress_rate, loan_period)
  const stress_total_monthly = stress_monthly_payment + existing_monthly
  const stress_dsr = monthly_income > 0 ? Number(((stress_total_monthly / monthly_income) * 100).toFixed(1)) : 0

  const cash_shortfall = Math.max(0, required_cash - cash)

  let binding_factor = 'DSR'
  if (ltv_limit <= dsr_limit && ltv_limit <= cap_limit) {
    binding_factor = 'LTV'
  } else if (cap_limit <= dsr_limit) {
    binding_factor = 'LIMIT'
  }

  return {
    region_code: code,
    region_name: rule.name,
    region_type: rule.type,
    regulation_type: rule.regulationType,
    is_tohe: Boolean(rule.isTohe),
    effective_from: rule.effectiveFrom,
    source: rule.source,
    verified: Boolean(rule.verified),
    ltv_pct,
    ltv_limit,
    dsr_limit,
    loan_cap: cap_limit,
    max_loan,
    required_cash: Math.round(required_cash),
    monthly_payment: Number(monthly_payment.toFixed(1)),
    total_monthly: Number(total_monthly.toFixed(1)),
    dsr,
    stress_rate,
    stress_monthly_payment: Number(stress_monthly_payment.toFixed(1)),
    stress_dsr,
    is_feasible: cash >= required_cash && stress_dsr <= 40,
    cash_shortfall: Math.round(cash_shortfall),
    binding_factor,
  }
}

/**
 * 특정 단지 매매가·법정동 코드에 대한 프로필 기준 매입 가능성 판정.
 * 정본: backend/services/scorer.py::_get_affordability
 * 반환: 'ok' | 'tight' | 'no' | null
 */
export function getAffordability(currentPrice, dongCode, profile) {
  if (!currentPrice || !profile?.annual_income) return null
  const sim = simulateLoan({
    property_price: currentPrice,
    cash: profile.cash || 0,
    annual_income: profile.annual_income,
    existing_monthly: profile.existing_monthly || 0,
    is_no_home: profile.is_no_home ?? true,
    interest_rate: profile.interest_rate || 3.5,
    loan_period: profile.loan_period || 30,
    region_code: String(dongCode || '').slice(0, 5),
  })
  const userCash = profile.cash || 0
  if (userCash >= sim.required_cash && sim.stress_dsr <= 40) {
    return sim.stress_dsr <= 37 ? 'ok' : 'tight'
  }
  if (userCash >= sim.required_cash * 0.92 && sim.stress_dsr <= 40) return 'tight'
  return 'no'
}

/**
 * 특정 규제 규칙 + 스트레스 DSR + 시가별 대출한도 캡 기준 최대 매수 가능가 역산.
 * 정본: backend/services/simulator.py::_budget_for_rule
 */
export function calcBudgetForRule({
  cash,
  annualIncome,
  existingMonthly = 0,
  isNoHome = true,
  interestRate = 3.5,
  loanPeriod = 30,
  rule,
  dsrCap = 0.40,
  includeClosingCost = true,
}) {
  const r = rule || DEFAULT_REGION_RULE
  const ltvPct = isNoHome ? r.ltvNoHome : r.ltv1Home
  const ltvRatio = ltvPct / 100
  const effectiveCash = includeClosingCost && cash > 0 ? Math.floor(cash / 1.035) : Math.max(0, cash || 0)

  const stressRate = Number((interestRate + STRESS_DSR_ADD_RATE).toFixed(2))
  const monthlyIncome = annualIncome > 0 ? annualIncome / 12 : 0
  const maxMonthlyNew = Math.max(0, monthlyIncome * dsrCap - existingMonthly)
  const dsrMaxLoan = calcMaxLoanFromMonthly(maxMonthlyNew, stressRate, loanPeriod)

  let maxPrice = effectiveCash
  let bindingFactor = 'LTV'

  if (ltvRatio > 0) {
    const ltvMaxPrice = ltvRatio < 1 ? Math.floor(effectiveCash / (1 - ltvRatio)) : effectiveCash
    const dsrMaxPrice = effectiveCash + dsrMaxLoan

    const pickBinding = (pLtv, pDsr, pCap, tierCeil) => {
      const best = Math.min(pLtv, pDsr, pCap)
      if (tierCeil != null && best > tierCeil) return [tierCeil, 'LIMIT']
      if (pLtv <= pDsr && pLtv <= pCap) return [best, 'LTV']
      if (pCap <= pDsr) return [best, 'LIMIT']
      return [best, 'DSR']
    }

    const candidates = [pickBinding(ltvMaxPrice, dsrMaxPrice, effectiveCash + 60000, 150000)]

    const raw2 = Math.min(ltvMaxPrice, dsrMaxPrice, effectiveCash + 40000)
    if (raw2 > 150000) {
      candidates.push(pickBinding(ltvMaxPrice, dsrMaxPrice, effectiveCash + 40000, 250000))
    }

    const raw3 = Math.min(ltvMaxPrice, dsrMaxPrice, effectiveCash + 20000)
    if (raw3 > 250000) {
      candidates.push(pickBinding(ltvMaxPrice, dsrMaxPrice, effectiveCash + 20000, null))
    }

    let bestPair = candidates[0]
    for (const c of candidates) {
      if (c[0] > bestPair[0]) bestPair = c
    }
    maxPrice = bestPair[0]
    bindingFactor = bestPair[1]
  }

  const maxLoan = Math.max(0, maxPrice - effectiveCash)
  const capAtPrice = loanCap(maxPrice)
  const closingCost = includeClosingCost ? Math.floor(maxPrice * 0.035) : 0
  const monthlyPayment = calcMonthlyPayment(maxLoan, interestRate, loanPeriod)
  const totalMonthly = monthlyPayment + existingMonthly
  const dsr = monthlyIncome > 0 ? Number(((totalMonthly / monthlyIncome) * 100).toFixed(1)) : 0

  const stressMonthlyPayment = calcMonthlyPayment(maxLoan, stressRate, loanPeriod)
  const stressDsr = monthlyIncome > 0 ? Number((((stressMonthlyPayment + existingMonthly) / monthlyIncome) * 100).toFixed(1)) : 0

  return {
    maxPrice,
    maxLoan,
    loanCap: capAtPrice,
    effectiveCash,
    closingCost,
    ltvPct,
    dsrMaxLoan,
    monthlyPayment: Math.round(monthlyPayment),
    totalMonthly: Math.round(totalMonthly),
    dsr,
    stressRate,
    stressDsr,
    bindingFactor,
    effectiveFrom: r.effectiveFrom,
    verified: Boolean(r.verified),
  }
}

/**
 * 프로필 기준 6개 구 중 가장 유리한 최대 매수 가능가 (DSR 40% 기준).
 */
export function getProfileMaxBudget(profile, includeClosingCost = true) {
  if (!profile?.annual_income) return 0
  let best = 0
  for (const rule of REGION_RULE_LIST) {
    const res = calcBudgetForRule({
      cash: profile.cash || 0,
      annualIncome: profile.annual_income,
      existingMonthly: profile.existing_monthly || 0,
      isNoHome: profile.is_no_home ?? true,
      interestRate: profile.interest_rate || 3.5,
      loanPeriod: profile.loan_period || 30,
      rule,
      dsrCap: 0.40,
      includeClosingCost,
    })
    if (res.maxPrice > best) best = res.maxPrice
  }
  return best
}

/**
 * 매수 vs 보유(월세/전세) 손익분기 계산기 (B-7 / 12-3-B).
 * 정본: backend/services/simulator.py::calc_hold_vs_buy 와 1:1 동일 공식.
 */
export function calcHoldVsBuy({
  property_price = 97000,
  cash = 45000,
  loan_rate = 5.1,
  deposit_rate = 3.5,
  monthly_rent = 170,
  rent_deposit = 10000,
  years = 2,
  acq_tax_rate = 3.8,
  expected_appreciation_pct = 0.0,
}) {
  const yrsBase = Math.max(1, Math.min(10, Math.round(years || 2)))
  const loan = Math.max(0, Math.round(property_price) - Math.round(cash))
  const idle_cash = Math.max(0, Math.round(cash) - Math.round(rent_deposit))
  const closing_cost = Math.round(property_price * (acq_tax_rate / 100))

  const forRateYears = (rLoan, yrs) => {
    const annual_loan_interest = loan * (rLoan / 100)
    const cum_loan_interest = annual_loan_interest * yrs
    const annual_acq_amort = yrs > 0 ? closing_cost / yrs : 0

    const annual_rent = monthly_rent * 12
    const annual_dep_pretax = idle_cash * (deposit_rate / 100)
    const annual_dep_aftertax = annual_dep_pretax * (1 - 0.154)

    const buy_annual_total = annual_loan_interest + annual_acq_amort - (property_price * expected_appreciation_pct / 100)
    const hold_annual_pretax = annual_rent - annual_dep_pretax
    const hold_annual_aftertax = annual_rent - annual_dep_aftertax

    const cum_hold_pretax = hold_annual_pretax * yrs
    const cum_hold_aftertax = hold_annual_aftertax * yrs

    const be_pretax_ex_acq = Math.round(property_price + cum_loan_interest - cum_hold_pretax)
    const be_aftertax_ex_acq = Math.round(property_price + cum_loan_interest - cum_hold_aftertax)
    const be_pretax = Math.round(property_price + cum_loan_interest + closing_cost - cum_hold_pretax)
    const be_aftertax = Math.round(property_price + cum_loan_interest + closing_cost - cum_hold_aftertax)

    return {
      years: yrs,
      loan_rate: rLoan,
      loan_amount: loan,
      idle_cash,
      closing_cost,
      annual_loan_interest: Math.round(annual_loan_interest),
      annual_acq_amort: Math.round(annual_acq_amort),
      annual_buy_cost: Math.round(buy_annual_total),
      annual_rent: Math.round(annual_rent),
      annual_deposit_interest_pretax: Math.round(annual_dep_pretax),
      annual_deposit_interest_aftertax: Math.round(annual_dep_aftertax),
      annual_hold_cost_pretax: Math.round(hold_annual_pretax),
      annual_hold_cost_aftertax: Math.round(hold_annual_aftertax),
      breakeven_pretax_ex_acq: be_pretax_ex_acq,
      breakeven_aftertax_ex_acq: be_aftertax_ex_acq,
      breakeven_pretax: be_pretax,
      breakeven_aftertax: be_aftertax,
      required_rise_pct_pretax: property_price > 0 ? Number((((be_pretax - property_price) / property_price) * 100).toFixed(2)) : 0,
      required_rise_pct_aftertax: property_price > 0 ? Number((((be_aftertax - property_price) / property_price) * 100).toFixed(2)) : 0,
    }
  }

  const primary = forRateYears(loan_rate, yrsBase)
  const rates = [...new Set([4.5, Number(Number(loan_rate).toFixed(2)), 5.1, 6.0])].sort((a, b) => a - b)
  const sensitivity = rates.map(rVal => ({
    loan_rate: rVal,
    y1: forRateYears(rVal, 1),
    y2: forRateYears(rVal, 2),
    y3: forRateYears(rVal, 3),
  }))

  return {
    property_price: Math.round(property_price),
    cash: Math.round(cash),
    rent_deposit: Math.round(rent_deposit),
    monthly_rent: Math.round(monthly_rent),
    deposit_rate: Number(deposit_rate),
    acq_tax_rate: Number(acq_tax_rate),
    primary,
    sensitivity,
  }
}

/**
 * 주택 매수 취득세·지방교육세·농어촌특별세 실효 요율표 계산 (만원 단위).
 * 정본: backend/services/simulator.py::calc_acquisition_tax (지방세법 제11조·제13조의2, 2026 기준)
 */
export function calcAcquisitionTax(price, area = 84.9, isNoHome = true, isRegulated = false) {
  const p = Math.max(0, Math.round(price || 0))
  if (p <= 0) {
    return {
      base_rate: 0, edu_rate: 0, rural_rate: 0, total_rate: 0,
      base_tax: 0, edu_tax: 0, rural_tax: 0, total_tax: 0,
      tier_label: '해당 없음',
      source: '지방세법 제11조·제13조의2 (2026 기준)',
    }
  }
  let base_rate, edu_rate, rural_rate, tier_label
  if (!isNoHome && isRegulated) {
    base_rate = 8.0
    edu_rate = 0.4
    rural_rate = 0.6
    tier_label = '조정대상지역 2주택 중과 (9.0%)'
  } else if (p <= 60000) {
    base_rate = 1.0
    edu_rate = 0.1
    rural_rate = (area || 0) > 85.0 ? 0.2 : 0.0
    tier_label = '6억 이하 (1% 구간)'
  } else if (p <= 90000) {
    base_rate = Number((((p / 10000) * (2 / 3)) - 3).toFixed(2))
    edu_rate = Number((base_rate * 0.1).toFixed(3))
    rural_rate = (area || 0) > 85.0 ? 0.2 : 0.0
    tier_label = '6억~9억 (2/3 선형 구간)'
  } else {
    base_rate = 3.0
    edu_rate = 0.3
    rural_rate = 0.2
    tier_label = '9억 초과 (3% 구간 · 농특세 포함 3.5%)'
  }
  const total_rate = Number((base_rate + edu_rate + rural_rate).toFixed(3))
  const base_tax = Number(((p * base_rate) / 100).toFixed(1))
  const edu_tax = Number(((p * edu_rate) / 100).toFixed(1))
  const rural_tax = Number(((p * rural_rate) / 100).toFixed(1))
  const total_tax = Number(((p * total_rate) / 100).toFixed(1))
  return {
    base_rate,
    edu_rate,
    rural_rate,
    total_rate,
    base_tax,
    edu_tax,
    rural_tax,
    total_tax,
    tier_label,
    source: '지방세법 제11조·제13조의2 (2026 기준)',
  }
}

/**
 * 주택 매매 법정 중개보수 상한요율 + 부가세 10% 계산 (만원 단위).
 * 정본: backend/services/simulator.py::calc_brokerage_fee (공인중개사법 시행규칙 별표1)
 */
export function calcBrokerageFee(price, includeVat = true) {
  const p = Math.max(0, Math.round(price || 0))
  if (p <= 0) {
    return {
      rate: 0, fee_ex_vat: 0, vat: 0, total_fee: 0,
      tier_label: '해당 없음',
      source: '공인중개사법 시행규칙 별표1',
    }
  }
  let rate, cap = null, tier_label
  if (p < 5000) {
    rate = 0.6; cap = 25.0; tier_label = '5천만 미만 (0.6%, 한도 25만)'
  } else if (p < 20000) {
    rate = 0.5; cap = 80.0; tier_label = '5천만~2억 (0.5%, 한도 80만)'
  } else if (p < 90000) {
    rate = 0.4; tier_label = '2억~9억 미만 (0.4%)'
  } else if (p < 120000) {
    rate = 0.5; tier_label = '9억~12억 미만 (0.5%)'
  } else if (p < 150000) {
    rate = 0.6; tier_label = '12억~15억 미만 (0.6%)'
  } else {
    rate = 0.7; tier_label = '15억 이상 (0.7%)'
  }
  let raw = p * (rate / 100)
  if (cap != null) raw = Math.min(raw, cap)
  const fee_ex_vat = Number(raw.toFixed(1))
  const vat = includeVat ? Number((fee_ex_vat * 0.1).toFixed(1)) : 0
  const total_fee = Number((fee_ex_vat + vat).toFixed(1))
  return {
    rate,
    fee_ex_vat,
    vat,
    total_fee,
    tier_label,
    source: '공인중개사법 시행규칙 별표1',
  }
}

/**
 * 후보 단지(최대 3개) 총부대비용·대출·10년 총비용·손익분기 통합 비교 (Phase 13-2 / B-1).
 * 정본: backend/services/simulator.py::calc_total_cost_compare 와 1:1 동일 공식.
 */
export function calcTotalCostCompare({
  candidates = [],
  cash = 45000,
  annual_income = 20000,
  existing_monthly = 0,
  is_no_home = true,
  interest_rate = 5.1,
  loan_period = 30,
  repayment_type = 'equal_payment',
  reg_cost = 120,
  moving_cost = 100,
  monthly_rent = 170,
  rent_deposit = 10000,
  deposit_rate = 3.5,
  hold_years = 2,
  expected_appreciation_pct = 0.0,
}) {
  const nMonthsTotal = Math.max(1, Math.round(loan_period) * 12)
  const nMonths10y = Math.min(120, nMonthsTotal)
  const rMonth = interest_rate / 100 / 12
  const idleCash = Math.max(0, Math.round(cash) - Math.round(rent_deposit))
  const hold_10y_pretax = Math.round((monthly_rent * 12 - idleCash * (deposit_rate / 100)) * 10)
  const hold_10y_aftertax = Math.round((monthly_rent * 12 - idleCash * (deposit_rate / 100) * (1 - 0.154)) * 10)
  const regC = Math.max(0, Math.round(reg_cost || 0))
  const movC = Math.max(0, Math.round(moving_cost || 0))

  const items = candidates.slice(0, 3).map(cand => {
    const price = Math.max(0, Math.round(cand.price || 0))
    const area = Number(cand.area || 84.9)
    const region_code = String(cand.region_code || '41463').slice(0, 5)

    const sim = simulateLoan({
      property_price: price,
      cash,
      annual_income,
      existing_monthly,
      is_no_home,
      interest_rate,
      loan_period,
      region_code,
    })
    const isRegulated = sim.region_type !== '일반'
    const acquisition_tax = calcAcquisitionTax(price, area, is_no_home, isRegulated)
    const brokerage_fee = calcBrokerageFee(price, true)
    const closing_total = Number((acquisition_tax.total_tax + brokerage_fee.total_fee + regC + movC).toFixed(1))
    const total_cash_needed = Number((sim.required_cash + closing_total).toFixed(1))
    const total_cash_shortfall = Number(Math.max(0, total_cash_needed - cash).toFixed(1))

    const loan = sim.max_loan
    const first_month_interest = Number((loan * rMonth).toFixed(1))
    let monthly_payment, monthly_payment_avg_10y, cum_10y_payment
    if (repayment_type === 'equal_principal' && loan > 0) {
      const monthlyPrincipal = loan / nMonthsTotal
      monthly_payment = Number((monthlyPrincipal + loan * rMonth).toFixed(1))
      let sum10 = 0
      for (let k = 0; k < nMonths10y; k++) {
        sum10 += monthlyPrincipal + (loan - k * monthlyPrincipal) * rMonth
      }
      cum_10y_payment = sum10
      monthly_payment_avg_10y = Number((cum_10y_payment / nMonths10y).toFixed(1))
    } else {
      monthly_payment = Number(calcMonthlyPayment(loan, interest_rate, loan_period).toFixed(1))
      cum_10y_payment = monthly_payment * nMonths10y
      monthly_payment_avg_10y = monthly_payment
    }

    const expectedGain10y = price * (expected_appreciation_pct / 100) * 10
    const total_cost_10y = Math.round(cum_10y_payment + closing_total - expectedGain10y)
    const effAcqRate = price > 0 ? Number((((acquisition_tax.total_tax + brokerage_fee.total_fee) / price) * 100).toFixed(2)) : 3.8

    const hold_vs_buy = calcHoldVsBuy({
      property_price: price,
      cash,
      loan_rate: interest_rate,
      deposit_rate,
      monthly_rent,
      rent_deposit,
      years: hold_years,
      acq_tax_rate: effAcqRate,
      expected_appreciation_pct,
    })

    return {
      complex_id: cand.complex_id ?? null,
      unit_type_id: cand.unit_type_id ?? null,
      name: cand.name || '후보 단지',
      unit_label: cand.unit_label || '',
      floor: cand.floor ?? null,
      area,
      price,
      region_code,
      pred_12m: cand.pred_12m ?? null,
      sim,
      acquisition_tax,
      brokerage_fee,
      reg_cost: regC,
      moving_cost: movC,
      closing_total,
      total_cash_needed,
      total_cash_shortfall,
      repayment_type,
      monthly_payment,
      monthly_payment_avg_10y,
      first_month_interest,
      cum_10y_payment: Math.round(cum_10y_payment),
      total_cost_10y,
      diff_vs_hold_10y_pretax: total_cost_10y - hold_10y_pretax,
      hold_vs_buy,
    }
  })

  return {
    common: {
      cash: Math.round(cash),
      annual_income: Math.round(annual_income),
      existing_monthly: Math.round(existing_monthly),
      is_no_home: Boolean(is_no_home),
      interest_rate: Number(interest_rate),
      loan_period: Math.round(loan_period),
      repayment_type,
      reg_cost: regC,
      moving_cost: movC,
      monthly_rent: Math.round(monthly_rent),
      rent_deposit: Math.round(rent_deposit),
      deposit_rate: Number(deposit_rate),
      hold_years: Math.round(hold_years),
      expected_appreciation_pct: Number(expected_appreciation_pct),
      hold_10y_pretax,
      hold_10y_aftertax,
    },
    items,
  }
}
