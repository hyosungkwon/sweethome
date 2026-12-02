import { useState } from 'react'
import { useProfile } from '../context/ProfileContext'

function formatManwon(v) {
  if (!v) return ''
  return v >= 10000
    ? `${(v / 10000).toFixed(v % 10000 === 0 ? 0 : 1)}억`
    : `${v.toLocaleString()}만원`
}

function Field({ label, hint, children }) {
  return (
    <div>
      <label className="block text-xs text-gray-400 mb-1">{label}</label>
      {children}
      {hint && <p className="text-xs text-gray-600 mt-0.5">{hint}</p>}
    </div>
  )
}

function MoneyInput({ value, onChange, placeholder }) {
  const [raw, setRaw] = useState('')
  const [focused, setFocused] = useState(false)

  function handleFocus() {
    setFocused(true)
    setRaw(value ? String(value) : '')
  }

  function handleBlur() {
    setFocused(false)
    const num = parseFloat(raw)
    if (isNaN(num)) return
    // "9.5" → 9.5억 = 95000만, "95000" → 95000만
    const manwon = String(raw).includes('.') && num < 1000
      ? Math.round(num * 10000)
      : Math.round(num)
    onChange(manwon)
    setRaw('')
  }

  return (
    <input
      type="number"
      step="any"
      className="w-full px-3 py-2 bg-gray-800 border border-gray-700 rounded-lg text-sm text-gray-100 focus:outline-none focus:border-blue-500 placeholder-gray-600"
      value={focused ? raw : (value || '')}
      placeholder={placeholder}
      onChange={e => setRaw(e.target.value)}
      onFocus={handleFocus}
      onBlur={handleBlur}
    />
  )
}

export default function ProfileModal({ onClose }) {
  const { profile, updateProfile } = useProfile()
  const [draft, setDraft] = useState({ ...profile })

  function set(key, val) {
    setDraft(prev => ({ ...prev, [key]: val }))
  }

  function save() {
    updateProfile(draft)
    onClose()
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60" onClick={onClose}>
      <div
        className="bg-gray-900 border border-gray-700 rounded-xl shadow-2xl w-full max-w-md mx-4 p-6 space-y-5"
        onClick={e => e.stopPropagation()}
      >
        <div className="flex items-center justify-between">
          <h2 className="text-base font-bold text-gray-100">내 재무 프로필</h2>
          <button className="text-gray-500 hover:text-gray-300" onClick={onClose}>
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        <div className="space-y-4">
          <Field label="자기자본 (만원)" hint={draft.cash ? `≈ ${formatManwon(draft.cash)}` : '예: 15000 또는 1.5 (억 단위)'}>
            <MoneyInput value={draft.cash} onChange={v => set('cash', v)} placeholder="15000" />
          </Field>

          <Field label="연소득 (만원)" hint={draft.annual_income ? `≈ ${formatManwon(draft.annual_income)}` : '세전 연봉'}>
            <MoneyInput value={draft.annual_income} onChange={v => set('annual_income', v)} placeholder="6000" />
          </Field>

          <Field label="기존 월납입금 (만원)" hint="기존 대출 원리금 합계 (없으면 0)">
            <MoneyInput value={draft.existing_monthly} onChange={v => set('existing_monthly', v)} placeholder="0" />
          </Field>

          <Field label="주택 보유">
            <div className="flex gap-2 mt-1">
              {[
                { val: true,  label: '무주택' },
                { val: false, label: '1주택' },
              ].map(opt => (
                <button
                  key={String(opt.val)}
                  onClick={() => set('is_no_home', opt.val)}
                  className={`flex-1 py-2 rounded-lg text-sm border transition-colors ${
                    draft.is_no_home === opt.val
                      ? 'bg-blue-600 border-blue-600 text-white'
                      : 'bg-gray-800 border-gray-700 text-gray-400 hover:border-gray-500'
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </Field>

          <Field label="투자 목적" hint="호재/악재 판단 기준이 달라집니다">
            <div className="flex gap-2 mt-1">
              {[
                { val: 'buyer',  label: '구매자', desc: '매수 예정' },
                { val: 'holder', label: '보유자', desc: '현재 소유' },
              ].map(opt => (
                <button
                  key={opt.val}
                  onClick={() => set('user_type', opt.val)}
                  className={`flex-1 py-2 rounded-lg text-sm border transition-colors ${
                    draft.user_type === opt.val
                      ? 'bg-blue-600 border-blue-600 text-white'
                      : 'bg-gray-800 border-gray-700 text-gray-400 hover:border-gray-500'
                  }`}
                >
                  <div>{opt.label}</div>
                  <div className={`text-xs mt-0.5 ${draft.user_type === opt.val ? 'text-blue-200' : 'text-gray-600'}`}>
                    {opt.desc}
                  </div>
                </button>
              ))}
            </div>
          </Field>

          <div className="grid grid-cols-2 gap-3">
            <Field label="대출금리 (%)">
              <input
                type="number"
                step="0.1"
                min="1"
                max="10"
                className="w-full px-3 py-2 bg-gray-800 border border-gray-700 rounded-lg text-sm text-gray-100 focus:outline-none focus:border-blue-500"
                value={draft.interest_rate}
                onChange={e => set('interest_rate', parseFloat(e.target.value) || 3.5)}
              />
            </Field>
            <Field label="대출기간 (년)">
              <select
                className="w-full px-3 py-2 bg-gray-800 border border-gray-700 rounded-lg text-sm text-gray-100 focus:outline-none focus:border-blue-500"
                value={draft.loan_period}
                onChange={e => set('loan_period', Number(e.target.value))}
              >
                {[10, 15, 20, 25, 30, 35, 40].map(y => (
                  <option key={y} value={y}>{y}년</option>
                ))}
              </select>
            </Field>
          </div>
        </div>

        <div className="flex gap-2 pt-1">
          <button
            className="flex-1 py-2.5 bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium rounded-lg transition-colors"
            onClick={save}
          >
            저장
          </button>
          <button
            className="px-4 py-2.5 bg-gray-800 hover:bg-gray-700 text-gray-400 text-sm rounded-lg transition-colors"
            onClick={onClose}
          >
            취소
          </button>
        </div>
      </div>
    </div>
  )
}
