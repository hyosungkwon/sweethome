import { useState, useEffect } from 'react'
import { api } from '../api/client'
import DataSourceNote from '../components/DataSourceNote'

const DISTRICTS = [
  { lawd_cd: '41131', name: '성남 수정구' },
  { lawd_cd: '41133', name: '성남 중원구' },
  { lawd_cd: '41135', name: '성남 분당구' },
  { lawd_cd: '41461', name: '용인 처인구' },
  { lawd_cd: '41463', name: '용인 기흥구' },
  { lawd_cd: '41465', name: '용인 수지구' },
]

// 수집 기준 기간: 36개월(3년). 백엔드 `DEFAULT_BACKFILL_MONTHS`와 값을 맞춘다.
const EXPECTED_MONTHS = 36

function ProgressBar({ pct, color = 'bg-blue-500' }) {
  const clamped = Math.min(100, Math.max(0, pct))
  const barColor =
    pct >= 100 ? 'bg-green-500' :
    pct >= 50  ? 'bg-blue-500'  :
    pct >= 20  ? 'bg-yellow-500' : 'bg-red-500'
  return (
    <div className="flex items-center gap-2">
      <div className="flex-1 h-1.5 bg-gray-800 rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-700 ${barColor}`}
          style={{ width: `${clamped}%` }}
        />
      </div>
      <span className="text-xs text-gray-300 w-10 text-right flex-shrink-0 tabular-nums">{pct}%</span>
    </div>
  )
}

function StatusBadge({ pct }) {
  if (pct >= 100) return <span className="px-2 py-0.5 text-xs rounded-full bg-green-900/40 border border-green-700 text-green-300">완료</span>
  if (pct >= 50)  return <span className="px-2 py-0.5 text-xs rounded-full bg-blue-900/40 border border-blue-700 text-blue-300">진행중</span>
  if (pct > 0)    return <span className="px-2 py-0.5 text-xs rounded-full bg-yellow-900/40 border border-yellow-700 text-yellow-300">일부</span>
  return <span className="px-2 py-0.5 text-xs rounded-full bg-gray-800 border border-gray-700 text-gray-300">미수집</span>
}

export default function Analysis() {
  const [status, setStatus] = useState(null)
  const [txStats, setTxStats] = useState([])
  const [loading, setLoading] = useState(true)
  const [showTxStats, setShowTxStats] = useState(false)

  // 기간 정의 통일(P2): 백필 목표는 36개월 창이고, '완료' 개월 수는 당월(진행 중)을 뺀 값이다.
  // 화면마다 36/35가 섞여 보이던 것을 한 문장으로 설명한다.
  const completedMonths = status?.districts?.[0]?.months_expected ?? EXPECTED_MONTHS - 1

  async function load() {
    setLoading(true)
    try {
      const s = await api.getBackfillStatus()
      setStatus(s)
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }

  async function loadTxStats() {
    if (txStats.length > 0) { setShowTxStats(v => !v); return }
    try {
      const rows = await api.getTxStats()
      setTxStats(rows)
      setShowTxStats(true)
    } catch (e) {
      console.error(e)
    }
  }

  useEffect(() => { load() }, [])

  return (
    <div className="space-y-6 max-w-4xl">
      {/* 헤더 */}
      <div className="flex items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold text-gray-100">데이터 수집 현황</h1>
          <p className="text-sm text-gray-400 mt-0.5">
            6개구 {EXPECTED_MONTHS}개월(3년) 창 백필 진행률 · 완료 {completedMonths}개월 + 당월 수집 중 · Prophet 예측 가능 단지 확인
          </p>
          {/* 데이터 출처·기준·다음 갱신·신고 지연을 다른 화면과 같은 형식으로(P1) */}
          <DataSourceNote
            dataset="sale"
            asOf={status?.data_latest_deal_date || status?.last_run_at}
            staleDays={status?.data_stale_days ?? null}
            className="mt-1"
          />
        </div>
        <button
          onClick={load}
          disabled={loading}
          className="flex items-center gap-1.5 min-h-[44px] sm:min-h-0 px-3 py-2 sm:py-1.5 text-xs rounded-lg border border-gray-700 text-gray-300 hover:border-blue-600 hover:text-blue-400 disabled:opacity-40 transition-colors flex-shrink-0"
        >
          {loading
            ? <svg className="w-3.5 h-3.5 animate-spin" fill="none" viewBox="0 0 24 24"><circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/><path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/></svg>
            : '↻'
          }
          새로고침
        </button>
      </div>

      {/* 전체 요약 카드 */}
      {status && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <SummaryCard
            label="전체 진행률"
            value={`${status.percentage}%`}
            sub={`${status.total_months_collected} / ${status.total_months_expected}개월`}
            color={status.percentage >= 100 ? 'text-green-400' : 'text-blue-400'}
          />
          <SummaryCard
            label="AI 예측 커버리지"
            value={
              status.prediction_coverage
                ? `${status.prediction_coverage.pct}%`
                : `${status.eligible_for_prediction}개`
            }
            sub={
              status.prediction_coverage
                ? `${status.prediction_coverage.predicted?.toLocaleString()} / ${status.prediction_coverage.eligible?.toLocaleString()} 자격 조합`
                : '거래 12건+ (평형 기준)'
            }
            color={status.prediction_coverage?.pct >= 100 ? 'text-green-400' : 'text-orange-400'}
          />
          <SummaryCard
            label="수집 완료 구"
            value={`${status.districts.filter(d => d.percentage >= 100).length} / ${status.districts.length}개`}
            sub={`${EXPECTED_MONTHS}개월 완료 기준`}
          />
          <SummaryCard
            label="마지막 백필"
            value={status.last_run_at ? status.last_run_at.split(' ')[0] : '없음'}
            sub={status.last_run_at ? status.last_run_at.split(' ')[1] : '백필 스크립트 실행 필요'}
          />
        </div>
      )}

      {/* 전체 진행률 바 */}
      {status && (
        <div className="card">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold text-gray-300">전체 백필 진행률</h2>
            <span className="text-lg font-bold text-blue-400">{status.percentage}%</span>
          </div>
          <div className="h-3 bg-gray-800 rounded-full overflow-hidden">
            <div
              className={`h-full rounded-full transition-all duration-700 ${
                status.percentage >= 100 ? 'bg-green-500' :
                status.percentage >= 50 ? 'bg-blue-500' : 'bg-yellow-500'
              }`}
              style={{ width: `${Math.min(100, status.percentage)}%` }}
            />
          </div>
          <p className="text-xs text-gray-400 mt-2">
            {status.total_months_collected}개월 완료 / {status.total_months_expected}개월 목표
            ({status.districts.length}개 구 × 완료 월 기준 · 당월 신고 대기 별도)
            {(status.canceled_count > 0 || status.direct_deal_count > 0) && (
              <span className="ml-2 text-gray-300 tabular-nums">
                · 해제 {status.canceled_count?.toLocaleString() || 0}건 · 직거래 {status.direct_deal_count?.toLocaleString() || 0}건
              </span>
            )}
          </p>
          {status.total_transactions != null && status.total_transactions_unique != null && status.total_transactions !== status.total_transactions_unique && (
            <p className="text-xs text-yellow-400 mt-1.5">
              ⚠️ 행 수({status.total_transactions.toLocaleString()})와 고유 거래 수({status.total_transactions_unique.toLocaleString()})에 차이가 있습니다. 중복 정리 점검이 필요합니다.
            </p>
          )}
          {status.prediction_coverage?.by_district && (
            <div className="mt-3 pt-3 border-t border-gray-800">
              <div className="flex items-center justify-between gap-2 flex-wrap mb-2">
                <span className="text-xs font-medium text-gray-300">구별 AI 예측 커버리지 (유효 12건+ · 3개월+ 자격 조합)</span>
                <span className="text-xs font-semibold text-green-400 tabular-nums">
                  {status.prediction_coverage.predicted?.toLocaleString()}/{status.prediction_coverage.eligible?.toLocaleString()} ({status.prediction_coverage.pct}%)
                </span>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-6 gap-2">
                {Object.entries(status.prediction_coverage.by_district).map(([code, info]) => (
                  <div key={code} className="rounded-lg bg-gray-800/50 px-2.5 py-2">
                    <p className="text-xs text-gray-400 truncate">{info.name}</p>
                    <p className="text-xs font-semibold text-gray-200 mt-0.5 tabular-nums">
                      {info.predicted}/{info.eligible}{' '}
                      <span className={info.pct >= 100 ? 'text-green-400' : 'text-orange-400'}>({info.pct}%)</span>
                    </p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* 구별 현황 테이블 */}
      <div className="card">
        <h2 className="text-sm font-semibold text-gray-300 mb-4">구별 수집 현황</h2>
        {loading ? (
          <div className="flex justify-center py-8">
            <svg className="w-6 h-6 animate-spin text-blue-500" fill="none" viewBox="0 0 24 24">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/>
            </svg>
          </div>
        ) : status ? (
          <div className="divide-y divide-gray-800">
            {status.districts.map(d => (
              <div key={d.lawd_cd} className="py-3 flex flex-col gap-2 sm:grid sm:grid-cols-12 sm:gap-3 sm:items-center">
                <div className="flex items-center justify-between sm:block sm:col-span-3">
                  <div>
                    <p className="text-xs font-medium text-gray-200">{d.name}</p>
                    <p className="text-xs text-gray-400 font-mono">{d.lawd_cd}</p>
                  </div>
                  <div className="sm:hidden">
                    <StatusBadge pct={d.percentage} />
                  </div>
                </div>
                <div className="sm:col-span-5">
                  <ProgressBar pct={d.percentage} />
                </div>
                <div className="flex items-center justify-between text-xs text-gray-300 sm:contents tabular-nums">
                  <div className="sm:col-span-2 sm:text-center">
                    <p className="text-xs text-gray-300">{d.months_collected}<span className="text-gray-400">/{d.months_expected}개월</span></p>
                    {d.current_month_pending && (
                      <p className="text-xs text-gray-400 mt-0.5">이번 달 신고 대기</p>
                    )}
                  </div>
                  <div className="sm:col-span-1 sm:text-right">
                    <p className="text-xs text-gray-300">{d.tx_count.toLocaleString()}건</p>
                  </div>
                </div>
                <div className="hidden sm:flex sm:col-span-1 justify-end">
                  <StatusBadge pct={d.percentage} />
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-gray-400 py-4 text-center">데이터를 불러올 수 없습니다.</p>
        )}
      </div>

      {/* 백필 실행 안내 */}
      {status && status.percentage < 100 && (
        <div className="card border-dashed border-yellow-800/50 bg-yellow-900/5">
          <h2 className="text-sm font-semibold text-yellow-400 mb-3">⚡ 백필 수집 실행 방법</h2>
          <p className="text-xs text-gray-500 mb-3">
            백필 스크립트를 실행하면 미수집된 구·월 데이터를 자동으로 채웁니다.<br/>
            중간에 중단해도 다음 실행 시 이어서 진행됩니다.
          </p>
          <div className="space-y-2">
            <p className="text-xs text-gray-600 mb-1">터미널에서 실행:</p>
            <div className="bg-gray-900 border border-gray-700 rounded-lg p-3 font-mono text-xs space-y-1 overflow-x-auto">
              <p className="text-gray-500"># 저장소 루트에서 backend 폴더로 이동</p>
              <p className="text-gray-300">cd backend</p>
              <p className="text-gray-500 mt-2"># 가상환경 활성화 (Windows)</p>
              <p className="text-gray-300">venv\Scripts\activate</p>
              <p className="text-gray-500 mt-2"># {EXPECTED_MONTHS}개월(3년) 백필 및 정적 스냅샷 갱신</p>
              <p className="text-green-400">python scripts/backfill_collect.py --months {EXPECTED_MONTHS}</p>
              <p className="text-blue-400">python scripts/export_static.py</p>
            </div>
            <p className="text-xs text-gray-600 mt-2">
              예상 소요시간: 약{' '}
              <span className="text-yellow-400 font-medium">
                {Math.ceil((status.total_months_expected - status.total_months_collected) * 1.2 / 60)}분
              </span>
              &nbsp;(남은 {status.total_months_expected - status.total_months_collected}회 × 약 1.2초)
            </p>
          </div>
        </div>
      )}

      {/* 거래 건수 상위 단지 */}
      <div className="card">
        <div className="flex items-center justify-between gap-2 mb-3">
          <div>
            <h2 className="text-sm font-semibold text-gray-300">거래 건수 상위 단지 (평형 기준)</h2>
            <p className="text-xs text-gray-400 mt-0.5">12건 이상 = Prophet 예측 가능</p>
          </div>
          <button
            onClick={loadTxStats}
            className="text-xs min-h-[44px] sm:min-h-0 px-3 py-2 sm:py-1.5 rounded-lg border border-gray-700 text-gray-300 hover:border-blue-600 hover:text-blue-400 transition-colors flex-shrink-0"
          >
            {showTxStats ? '접기' : '목록 보기'}
          </button>
        </div>

        {showTxStats && txStats.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-gray-400 border-b border-gray-800">
                  <th className="text-left pb-2 font-medium">#</th>
                  <th className="text-left pb-2 font-medium">단지명</th>
                  <th className="text-left pb-2 font-medium">평형</th>
                  <th className="text-right pb-2 font-medium">거래 건수</th>
                  <th className="text-center pb-2 font-medium">예측 가능</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-800/50">
                {txStats.map((row, i) => (
                  <tr key={`${row.complex_id}-${row.unit_type_id}`} className="hover:bg-gray-800/30">
                    <td className="py-2 text-gray-400 tabular-nums">{i + 1}</td>
                    <td className="py-2 text-gray-200 max-w-[180px] truncate">{row.complex_name}</td>
                    <td className="py-2 text-gray-300">{row.unit_type_label}</td>
                    <td className="py-2 text-right font-medium text-blue-400 tabular-nums">{row.tx_count}건</td>
                    <td className="py-2 text-center">
                      {row.eligible
                        ? <span className="text-green-400">✓</span>
                        : <span className="text-gray-400">✗</span>
                      }
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {!showTxStats && status && (
          <div className="flex items-center gap-6 py-2">
            <div className="text-center">
              <p className="text-2xl font-bold text-orange-400 tabular-nums">{status.eligible_for_prediction}</p>
              <p className="text-xs text-gray-400">예측 가능</p>
            </div>
            <div className="flex-1 h-px bg-gray-800" />
            <p className="text-xs text-gray-400">목록 보기 버튼으로 상세 확인</p>
          </div>
        )}
      </div>
    </div>
  )
}

function SummaryCard({ label, value, sub, color = 'text-gray-100' }) {
  return (
    <div className="card">
      <p className="text-xs text-gray-400 mb-1">{label}</p>
      <p className={`text-lg font-bold tabular-nums ${color}`}>{value}</p>
      {sub && <p className="text-xs text-gray-400 mt-0.5 leading-snug">{sub}</p>}
    </div>
  )
}
