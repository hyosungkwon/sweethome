/**
 * 성남시·용인시 6개 구 행정표준코드(LAWD_CD) 및 대출 규제·계산 단일 기준 모듈.
 * backend/services/region_rules.py 와 1:1 동일하게 유지합니다.
 */

export const REGION_RULES = {
  '41131': {
    code: '41131',
    name: '성남시 수정구',
    shortName: '수정구',
    shortFullName: '성남 수정구',
    sigungu: '수정구',
    type: '조정',
    regulationType: '조정지역',
    ltvNoHome: 70,
    ltv1Home: 50,
    isTohe: false,
  },
  '41133': {
    code: '41133',
    name: '성남시 중원구',
    shortName: '중원구',
    shortFullName: '성남 중원구',
    sigungu: '중원구',
    type: '조정',
    regulationType: '조정지역',
    ltvNoHome: 70,
    ltv1Home: 50,
    isTohe: false,
  },
  '41135': {
    code: '41135',
    name: '성남시 분당구',
    shortName: '분당구',
    shortFullName: '성남 분당구',
    sigungu: '분당구',
    type: '투기과열',
    regulationType: '투기과열',
    ltvNoHome: 50,
    ltv1Home: 30,
    isTohe: true,
  },
  '41461': {
    code: '41461',
    name: '용인시 처인구',
    shortName: '처인구',
    shortFullName: '용인 처인구',
    sigungu: '처인구',
    type: '일반',
    regulationType: '일반',
    ltvNoHome: 80,
    ltv1Home: 70,
    isTohe: false,
  },
  '41463': {
    code: '41463',
    name: '용인시 기흥구',
    shortName: '기흥구',
    shortFullName: '용인 기흥구',
    sigungu: '기흥구',
    type: '일반',
    regulationType: '일반',
    ltvNoHome: 70,
    ltv1Home: 60,
    isTohe: false,
  },
  '41465': {
    code: '41465',
    name: '용인시 수지구',
    shortName: '수지구',
    shortFullName: '용인 수지구',
    sigungu: '수지구',
    type: '조정',
    regulationType: '조정지역',
    ltvNoHome: 70,
    ltv1Home: 50,
    isTohe: false,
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
}

export function getRegionRule(dongOrLawdCode) {
  const code = String(dongOrLawdCode || '').slice(0, 5)
  return REGION_RULES[code] || DEFAULT_REGION_RULE
}

export function formatPrice(manwon) {
  if (manwon == null || isNaN(manwon)) return '-'
  const v = Math.round(manwon)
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
 * 특정 단지 매매가·법정동 코드에 대한 프로필 기준 매입 가능성 판정.
 * 반환: 'ok' | 'tight' | 'no' | null
 */
export function getAffordability(currentPrice, dongCode, profile) {
  if (!currentPrice || !profile?.annual_income) return null
  const rule = getRegionRule(dongCode)
  const ltvPct = profile.is_no_home ? rule.ltvNoHome : rule.ltv1Home
  const ltvLimit = (currentPrice * ltvPct) / 100

  const monthlyIncome = profile.annual_income / 12
  const existing = profile.existing_monthly || 0
  const maxMonthlyNew = monthlyIncome * 0.4 - existing
  const rate = profile.interest_rate || 3.5
  const period = profile.loan_period || 30
  const dsrLimit = calcMaxLoanFromMonthly(Math.max(0, maxMonthlyNew), rate, period)

  const maxLoan = Math.min(ltvLimit, Math.max(0, dsrLimit))
  const requiredCash = currentPrice - maxLoan
  const monthly = calcMonthlyPayment(maxLoan, rate, period)
  const dsr = ((monthly + existing) / monthlyIncome) * 100
  const userCash = profile.cash || 0

  if (userCash >= requiredCash && dsr <= 40) {
    return dsr <= 37 ? 'ok' : 'tight'
  }
  if (userCash >= requiredCash * 0.92 && dsr <= 40) return 'tight'
  return 'no'
}

/**
 * 특정 규제 규칙 + DSR 상한 기준 최대 매수 가능가 역산.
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
  const dsr = monthlyIncome > 0 ? Number(((totalMonthly / monthlyIncome) * 100).toFixed(1)) : 0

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
