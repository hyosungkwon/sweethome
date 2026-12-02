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
