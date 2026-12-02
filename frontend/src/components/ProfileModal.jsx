import { useState } from 'react'
import { useProfile } from '../context/ProfileContext'
import { IS_STATIC_MODE } from '../api/client'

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
      {hint && <p className="text-xs text-gray-500 mt-0.5">{hint}</p>}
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
    if (isNaN(num)) {
      if (raw.trim() === '') onChange(0)
      return
    }
    const manwon = String(raw).includes('.') && num < 1000
      ? Math.round(num * 10000)
      : Math.round(num)
    onChange(manwon)
    setRaw('')
  }

  return (
    <input
      type="number"
      inputMode="decimal"
      step="any"
      className="w-full px-3 py-2.5 sm:py-2 bg-gray-800 border border-gray-700 rounded-lg text-base sm:text-sm text-gray-100 focus:outline-none focus:border-blue-500 placeholder-gray-600"
      value={focused ? raw : (value || '')}
      placeholder={placeholder}
      onChange={e => setRaw(e.target.value)}
      onFocus={handleFocus}
      onBlur={handleBlur}
    />
  )
}

export default function ProfileModal({ onClose }) {
  const { profile, updateProfile, exportSyncData, importSyncData } = useProfile()
  const [draft, setDraft] = useState({ ...profile })
  const [tab, setTab] = useState('profile') // 'profile' | 'sync'
  const [syncText, setSyncText] = useState('')
  const [syncMsg, setSyncMsg] = useState(null)

  function set(key, val) {
    setDraft(prev => ({ ...prev, [key]: val }))
  }

  function save() {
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
        text: `복원 완료 (프로필 ${res.hasProfile ? '적용' : '없음'} · 관심단지 ${res.watchlistCount}개). 화면을 새로고침합니다.`,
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

        {/* 탭 전환 (프로필 / 백업·동기화) */}
        <div className="grid grid-cols-2 gap-1 p-1 bg-gray-800/80 rounded-lg">
          <button
            type="button"
            onClick={() => setTab('profile')}
            className={`py-2 text-xs font-medium rounded-md transition-colors ${
              tab === 'profile' ? 'bg-blue-600 text-white' : 'text-gray-400 hover:text-gray-200'
            }`}
          >
            재무 정보
          </button>
          <button
            type="button"
            onClick={() => {
              setTab('sync')
              setSyncMsg(null)
            }}
            className={`py-2 text-xs font-medium rounded-md transition-colors ${
              tab === 'sync' ? 'bg-blue-600 text-white' : 'text-gray-400 hover:text-gray-200'
            }`}
          >
            백업 · 기기 동기화
          </button>
        </div>

        {tab === 'profile' ? (
          <>
            <div className="space-y-4">
              <Field label="자기자본 (만원)" hint={draft.cash ? `≈ ${formatManwon(draft.cash)}` : '예: 30000 또는 3.0 (억 단위)'}>
                <MoneyInput value={draft.cash} onChange={v => set('cash', v)} placeholder="30000" />
              </Field>

              <Field label="연소득 (만원)" hint={draft.annual_income ? `≈ ${formatManwon(draft.annual_income)}` : '세전 연봉 (부부합산 가능)'}>
                <MoneyInput value={draft.annual_income} onChange={v => set('annual_income', v)} placeholder="10000" />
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
                      type="button"
                      key={String(opt.val)}
                      onClick={() => set('is_no_home', opt.val)}
                      className={`flex-1 py-2.5 sm:py-2 rounded-lg text-sm border transition-colors ${
                        draft.is_no_home === opt.val
                          ? 'bg-blue-600 border-blue-600 text-white font-medium'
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
                      type="button"
                      key={opt.val}
                      onClick={() => set('user_type', opt.val)}
                      className={`flex-1 py-2 rounded-lg text-sm border transition-colors ${
                        draft.user_type === opt.val
                          ? 'bg-blue-600 border-blue-600 text-white'
                          : 'bg-gray-800 border-gray-700 text-gray-400 hover:border-gray-500'
                      }`}
                    >
                      <div>{opt.label}</div>
                      <div className={`text-xs mt-0.5 ${draft.user_type === opt.val ? 'text-blue-200' : 'text-gray-500'}`}>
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
                    inputMode="decimal"
                    step="0.1"
                    min="1"
                    max="10"
                    className="w-full px-3 py-2.5 sm:py-2 bg-gray-800 border border-gray-700 rounded-lg text-base sm:text-sm text-gray-100 focus:outline-none focus:border-blue-500"
                    value={draft.interest_rate}
                    onChange={e => set('interest_rate', parseFloat(e.target.value) || 3.5)}
                  />
                </Field>
                <Field label="대출기간 (년)">
                  <select
                    className="w-full px-3 py-2.5 sm:py-2 bg-gray-800 border border-gray-700 rounded-lg text-base sm:text-sm text-gray-100 focus:outline-none focus:border-blue-500"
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
                type="button"
                className="flex-1 py-3 sm:py-2.5 bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium rounded-lg transition-colors"
                onClick={save}
              >
                저장
              </button>
              <button
                type="button"
                className="px-4 py-3 sm:py-2.5 bg-gray-800 hover:bg-gray-700 text-gray-300 text-sm rounded-lg transition-colors"
                onClick={onClose}
              >
                취소
              </button>
            </div>
          </>
        ) : (
          <div className="space-y-4">
            <p className="text-xs text-gray-400 leading-relaxed">
              내 재무 프로필{IS_STATIC_MODE ? '과 관심 단지 목록' : ''}을 JSON으로 내보내 PC와 모바일 간에 간편하게 옮길 수 있습니다.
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
                placeholder='{"app":"SweetHome","profile":{...},"watchlist":[...]}'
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
