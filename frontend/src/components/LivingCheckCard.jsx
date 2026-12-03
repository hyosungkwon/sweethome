import { useState, useEffect } from 'react'

export const COMPLEX_NOTES_STORAGE_KEY = 'sweethome_complex_notes_v1'
const NOTE_TAGS = ['통학', '소음', '주차', '관리비', '재건축', '생활권']

export function loadAllComplexNotes() {
  try {
    return JSON.parse(localStorage.getItem(COMPLEX_NOTES_STORAGE_KEY) || '{}')
  } catch {
    return {}
  }
}

export function saveComplexNote(complexId, entry) {
  const all = loadAllComplexNotes()
  all[String(complexId)] = entry
  localStorage.setItem(COMPLEX_NOTES_STORAGE_KEY, JSON.stringify(all))
}

/**
 * 초등학교 입학 목표(2028년 3월)까지 남은 개월 수 계산.
 */
export function monthsUntilElemEntry(targetYear = 2028, targetMonth = 3) {
  const now = new Date()
  const diff = (targetYear - now.getFullYear()) * 12 + (targetMonth - (now.getMonth() + 1))
  return diff
}

function gradeBadge(status) {
  if (status === 'good') return { icon: '✅', cls: 'text-emerald-400 bg-emerald-950/30 border-emerald-800/60' }
  if (status === 'warn') return { icon: '⚠️', cls: 'text-yellow-400 bg-yellow-950/30 border-yellow-800/60' }
  if (status === 'bad') return { icon: '❌', cls: 'text-red-400 bg-red-950/30 border-red-800/60' }
  return { icon: '➖', cls: 'text-gray-500 bg-gray-900 border-gray-800' }
}

function buildRows(profile) {
  const walkStatus =
    profile?.walk_min == null ? 'none' : profile.walk_min <= 5 ? 'good' : profile.walk_min <= 10 ? 'warn' : 'bad'
  const schoolStatus =
    profile?.school_walk_min == null ? 'none' : profile.school_walk_min <= 6 ? 'good' : profile.school_walk_min <= 10 ? 'warn' : 'bad'
  const parkingStatus =
    profile?.parking_ratio == null ? 'none' : profile.parking_ratio >= 1.2 ? 'good' : profile.parking_ratio >= 1.0 ? 'warn' : 'bad'
  const commuteEntries = profile?.commute ? Object.entries(profile.commute).filter(([, v]) => v != null) : []
  const commuteStatus = commuteEntries.length === 0 ? 'none' : Math.min(...commuteEntries.map(([, v]) => v)) <= 35 ? 'good' : 'warn'

  return [
    {
      label: '역세권 도보',
      status: walkStatus,
      value: profile?.station
        ? `${profile.station} 도보 ${profile.walk_min ?? '?'}분`
        : '미등록',
      sub: profile?.lines?.length ? profile.lines.join(' · ') : null,
    },
    {
      label: '초등 통학',
      status: schoolStatus,
      value: profile?.school
        ? `${profile.school} ${profile.school_walk_min != null ? `도보 ${profile.school_walk_min}분` : '도보 미등록'}`
        : '미등록',
      sub: profile?.school_walk_min != null ? '공개 통학 기준(동별 ±2~3분)' : null,
    },
    {
      label: '출퇴근 (지하철)',
      status: commuteStatus,
      value: commuteEntries.length > 0
        ? commuteEntries.map(([k, v]) => `${k} ${v}분`).join(' · ')
        : '미등록',
      sub: profile?.commute_basis || null,
    },
    {
      label: '주차 여유도',
      status: parkingStatus,
      value: profile?.parking || (profile?.parking_ratio != null ? `${profile.parking_ratio}대/세대` : '미등록'),
      sub: profile?.units ? `${profile.units.toLocaleString()}세대 · ${profile.move_in || ''}` : null,
    },
    {
      label: '소음 · 관리비',
      status: profile?.noise || profile?.mgmt_fee ? 'warn' : 'none',
      value: [
        profile?.noise ? `소음: ${profile.noise}` : '소음 미등록',
        profile?.mgmt_fee ? `관리비: ${profile.mgmt_fee}` : '관리비 미등록',
      ].join(' / '),
      sub: '현장 임장 후 아래 내 메모에 기록하세요',
    },
    {
      label: '반려동물 · EV',
      status: profile?.pet || profile?.ev ? 'good' : 'none',
      value: [
        profile?.pet ? `반려동물: ${profile.pet}` : '반려동물 미등록',
        profile?.ev ? `EV: ${profile.ev}` : 'EV 미등록',
      ].join(' / '),
      sub: null,
    },
  ]
}

/**
 * 단지별 실거주 체크카드 + 개인 임장 메모 (Phase 13-3 / B-4).
 * - compact=false: 단지 상세(`/complex/:id`) 하단 인터랙티브 편집 모드
 * - compact=true: 단지 나란히 비교(`/side-compare`) 카드 모드
 */
export default function LivingCheckCard({ complexId, complexName, complexProfile, compact = false }) {
  const [noteText, setNoteText] = useState('')
  const [tags, setTags] = useState([])
  const [updatedAt, setUpdatedAt] = useState(null)
  const [savedFlash, setSavedFlash] = useState(false)

  useEffect(() => {
    if (!complexId) return
    const all = loadAllComplexNotes()
    const entry = all[String(complexId)]
    setNoteText(entry?.text || '')
    setTags(Array.isArray(entry?.tags) ? entry.tags : [])
    setUpdatedAt(entry?.updated_at || null)
  }, [complexId])

  const elemMonths = monthsUntilElemEntry(2028, 3)
  const rows = buildRows(complexProfile)

  function toggleTag(t) {
    setTags(prev => (prev.includes(t) ? prev.filter(x => x !== t) : [...prev, t]))
  }

  function handleSaveNote() {
    const now = new Date()
    const ymd = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`
    saveComplexNote(complexId, {
      name: complexName || complexProfile?.name || '',
      text: noteText.trim(),
      tags,
      updated_at: ymd,
    })
    setUpdatedAt(ymd)
    setSavedFlash(true)
    setTimeout(() => setSavedFlash(false), 1800)
  }

  if (compact) {
    return (
      <div className="rounded-xl border border-gray-800 bg-gray-900/70 p-3 space-y-2.5 text-xs">
        <div className="flex items-center justify-between gap-2">
          <p className="font-bold text-gray-100 truncate">{complexName || complexProfile?.name || `단지 #${complexId}`}</p>
          <span className="px-1.5 py-0.5 text-[10px] rounded bg-indigo-900/40 border border-indigo-700/60 text-indigo-300 flex-shrink-0">
            초등입학 {elemMonths > 0 ? `D-${elemMonths}개월` : '입학완료'}
          </span>
        </div>
        <div className="space-y-1.5">
          {rows.slice(0, 4).map(r => {
            const b = gradeBadge(r.status)
            return (
              <div key={r.label} className="flex items-start justify-between gap-2">
                <span className="text-gray-500 flex-shrink-0">{b.icon} {r.label}</span>
                <span className="text-gray-200 text-right">{r.value}</span>
              </div>
            )
          })}
        </div>
        {tags.length > 0 && (
          <div className="flex flex-wrap gap-1 pt-1 border-t border-gray-800">
            {tags.map(t => (
              <span key={t} className="px-1.5 py-0.5 text-[10px] rounded bg-blue-900/30 border border-blue-800/60 text-blue-300">
                #{t}
              </span>
            ))}
          </div>
        )}
        {noteText ? (
          <p className="text-[11px] text-gray-300 bg-gray-800/60 rounded p-2 whitespace-pre-line leading-relaxed">
            📝 {noteText}
          </p>
        ) : (
          <p className="text-[11px] text-gray-600">등록된 내 메모 없음</p>
        )}
      </div>
    )
  }

  return (
    <div className="card space-y-4">
      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div>
          <h2 className="text-sm font-semibold text-gray-200">실거주 체크카드 · 통학/출퇴근/생활권 메모</h2>
          <p className="text-xs text-gray-500 mt-0.5">
            공개 확인 자료(미확인은 미등록 표기)와 내 임장 메모를 함께 관리합니다 (내 정보 백업 자동 포함)
          </p>
        </div>
        <span className="px-2.5 py-1 text-xs rounded-lg bg-indigo-950/50 border border-indigo-700/70 text-indigo-300 font-medium">
          🎒 2028년 3월 초등 입학까지 {elemMonths > 0 ? `D-${elemMonths}개월` : '도달'}
        </span>
      </div>

      {/* 3단계 체크 그리드 */}
      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2.5">
        {rows.map(r => {
          const b = gradeBadge(r.status)
          return (
            <div key={r.label} className={`rounded-xl p-3 border ${b.cls}`}>
              <div className="flex items-center justify-between gap-1">
                <span className="text-[11px] opacity-80">{r.label}</span>
                <span className="text-xs">{b.icon}</span>
              </div>
              <p className="text-xs sm:text-sm font-semibold text-gray-100 mt-1">{r.value}</p>
              {r.sub && <p className="text-[10px] text-gray-400 mt-0.5 leading-snug">{r.sub}</p>}
            </div>
          )
        })}
      </div>

      {complexProfile?.note && (
        <p className="text-xs text-gray-400 bg-gray-900/60 border border-gray-800 rounded-lg px-3 py-2">
          ℹ️ {complexProfile.note}
        </p>
      )}

      {/* 개인 메모 + 태그 */}
      <div className="pt-3 border-t border-gray-800 space-y-2.5">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <span className="text-xs font-medium text-gray-300">내 임장·생활권 메모</span>
          {updatedAt && <span className="text-[11px] text-gray-500">최근 수정: {updatedAt}</span>}
        </div>
        <div className="flex items-center gap-1.5 flex-wrap">
          {NOTE_TAGS.map(t => {
            const active = tags.includes(t)
            return (
              <button
                key={t}
                type="button"
                onClick={() => toggleTag(t)}
                className={`px-2 py-1 text-[11px] rounded-md border transition-colors ${
                  active
                    ? 'bg-blue-600/30 border-blue-500 text-blue-300'
                    : 'bg-gray-900 border-gray-700 text-gray-400 hover:text-gray-200'
                }`}
              >
                #{t}
              </button>
            )
          })}
        </div>
        <textarea
          rows={3}
          value={noteText}
          onChange={e => setNoteText(e.target.value)}
          placeholder="예: 구갈초 통학로 횡단보도 1회, 오후 5시 도로 소음 양호, 지하주차장 엘리베이터 직결..."
          className="w-full px-3 py-2 text-xs bg-gray-800/80 border border-gray-700 rounded-lg text-gray-100 placeholder-gray-500 focus:outline-none focus:border-blue-500"
        />
        <div className="flex items-center justify-end gap-2">
          {savedFlash && <span className="text-xs text-emerald-400">✓ 저장됨</span>}
          <button
            type="button"
            onClick={handleSaveNote}
            className="px-3.5 py-1.5 text-xs font-medium rounded-lg bg-blue-600 hover:bg-blue-700 text-white transition-colors"
          >
            메모 저장
          </button>
        </div>
      </div>
    </div>
  )
}
