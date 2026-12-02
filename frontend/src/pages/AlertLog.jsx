import { useState, useEffect } from 'react'
import { api, IS_STATIC_MODE } from '../api/client'
import { formatPrice } from '../constants/regionRules'

const ALERT_LABELS = {
  BELOW_TARGET: { label: '목표가 이하', color: 'text-blue-400 bg-blue-900/30 border-blue-700' },
  PRICE_DROP_5:  { label: '5% 급락',    color: 'text-orange-400 bg-orange-900/30 border-orange-700' },
  NEW_LOW_52W:   { label: '52주 신저가', color: 'text-purple-400 bg-purple-900/30 border-purple-700' },
  VOLUME_SPIKE:  { label: '거래량 급증', color: 'text-green-400 bg-green-900/30 border-green-700' },
  DISCOUNT_5:    { label: '🔥 5% 급매',  color: 'text-red-300 bg-red-900/30 border-red-700' },
}

export default function AlertLog() {
  const [logs, setLogs] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    api.getAlertLogs(30)
      .then(setLogs)
      .catch(e => setError(e.message))
      .finally(() => setLoading(false))
  }, [])

  if (loading) {
    return (
      <div className="flex items-center justify-center py-24">
        <svg className="w-8 h-8 animate-spin text-blue-500" fill="none" viewBox="0 0 24 24">
          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
          <path className="opacity-75" fill="currentColor"
            d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
        </svg>
      </div>
    )
  }

  return (
    <div className="space-y-5 max-w-4xl">
      <div>
        <h1 className="text-lg sm:text-xl font-bold text-gray-100">알림 이력</h1>
        <p className="text-xs sm:text-sm text-gray-500 mt-0.5">
          {IS_STATIC_MODE
            ? '서버리스 감시 조건 충족 기록 (watch_targets.json → 매일 자동 평가)'
            : '텔레그램 발송 이력 (최근 30건)'}
        </p>
      </div>

      {IS_STATIC_MODE && (
        <div className="px-4 py-3 bg-blue-950/30 border border-blue-800/60 rounded-xl text-xs text-blue-300 leading-relaxed">
          정적 배포 모드에서는 저장소 루트의 <code className="px-1 bg-blue-950 rounded">watch_targets.json</code> 조건을 매일 07:00 스냅샷 갱신 시 자동 평가해 아래에 기록합니다. (실시간 텔레그램 푸시는 로컬 서버 실행 시 지원)
        </div>
      )}

      {error && (
        <div className="px-4 py-3 bg-red-900/30 border border-red-700 rounded-lg text-red-400 text-sm">
          {error}
        </div>
      )}

      {logs.length === 0 ? (
        <div className="card flex flex-col items-center justify-center py-14 text-center">
          <svg className="w-12 h-12 text-gray-700 mb-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
              d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9" />
          </svg>
          <p className="text-gray-400 text-sm">
            {IS_STATIC_MODE ? '조건을 충족한 감시 대상이 없습니다.' : '발송된 알림이 없습니다.'}
          </p>
          <p className="text-gray-500 text-xs mt-1">
            {IS_STATIC_MODE
              ? 'watch_targets.json에 목표가를 등록하면 매일 07:00 스냅샷 갱신 시 자동 평가됩니다.'
              : '즐겨찾기 등록 후 조건 충족 시 자동 발송됩니다.'}
          </p>
        </div>
      ) : (
        <>
          {/* 모바일 카드 리스트 */}
          <div className="space-y-2.5 md:hidden">
            {logs.map(log => {
              const alertInfo = ALERT_LABELS[log.alert_type] ?? {
                label: log.alert_type,
                color: 'text-gray-400 bg-gray-800 border-gray-700',
              }
              return (
                <div key={log.id} className="card space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-gray-100 truncate">{log.complex_name ?? '-'}</p>
                      {log.unit_type_label && (
                        <p className="text-xs text-gray-500">{log.unit_type_label}</p>
                      )}
                    </div>
                    <span className="text-sm font-bold text-blue-400 flex-shrink-0">{formatPrice(log.price)}</span>
                  </div>
                  <div className="flex items-center justify-between text-xs pt-1 border-t border-gray-800/70">
                    <span className={`inline-block px-2 py-0.5 rounded border ${alertInfo.color}`}>
                      {alertInfo.label}
                    </span>
                    <span className="text-gray-500">{log.sent_at}</span>
                  </div>
                </div>
              )
            })}
          </div>

          {/* 데스크톱 테이블 */}
          <div className="hidden md:block card overflow-x-auto p-0">
            <table className="w-full text-sm">
              <thead className="bg-gray-800/50">
                <tr className="text-xs text-gray-500 border-b border-gray-800">
                  <th className="text-left px-4 py-3 font-medium">발송 시각</th>
                  <th className="text-left px-4 py-3 font-medium">단지 / 평형</th>
                  <th className="text-left px-4 py-3 font-medium">조건</th>
                  <th className="text-right px-4 py-3 font-medium">실거래가</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-800/50">
                {logs.map(log => {
                  const alertInfo = ALERT_LABELS[log.alert_type] ?? {
                    label: log.alert_type,
                    color: 'text-gray-400 bg-gray-800 border-gray-700',
                  }
                  return (
                    <tr key={log.id} className="hover:bg-gray-800/30 transition-colors">
                      <td className="px-4 py-3 text-gray-500 whitespace-nowrap text-xs">
                        {log.sent_at}
                      </td>
                      <td className="px-4 py-3">
                        <p className="text-gray-200 font-medium text-sm leading-tight">
                          {log.complex_name ?? '-'}
                        </p>
                        {log.unit_type_label && (
                          <p className="text-gray-500 text-xs mt-0.5">{log.unit_type_label}</p>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <span className={`inline-block px-2 py-0.5 rounded text-xs border ${alertInfo.color}`}>
                          {alertInfo.label}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-right font-semibold text-blue-400">
                        {formatPrice(log.price)}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </>
      )}

      {/* 텔레그램 설정 안내 */}
      <div className="card border-gray-700">
        <h3 className="text-sm font-semibold text-gray-300 mb-2 flex items-center gap-2">
          <svg className="w-4 h-4 text-blue-400 flex-shrink-0" fill="currentColor" viewBox="0 0 24 24">
            <path d="M12 0C5.373 0 0 5.373 0 12s5.373 12 12 12 12-5.373 12-12S18.627 0 12 0zm5.562 8.248l-2.012 9.483c-.148.658-.537.818-1.084.508l-3-2.21-1.447 1.393c-.16.16-.295.295-.605.295l.213-3.053 5.56-5.023c.242-.213-.054-.333-.373-.12L7.09 14.27l-2.96-.924c-.643-.203-.657-.643.136-.953l11.57-4.461c.537-.194 1.006.131.726.316z" />
          </svg>
          텔레그램 알림 설정 (로컬 서버용)
        </h3>
        <ol className="text-xs text-gray-400 space-y-1.5 list-decimal list-inside break-all">
          <li>텔레그램에서 <span className="text-gray-200">@BotFather</span> 검색 → <span className="font-mono text-gray-200">/newbot</span> 실행</li>
          <li>발급된 <span className="text-gray-200">TOKEN</span>을 <span className="font-mono text-gray-300">backend/.env</span>의 <span className="font-mono text-gray-200">TELEGRAM_BOT_TOKEN</span>에 입력</li>
          <li>봇에게 메시지 전송 후 <span className="font-mono text-gray-200">https://api.telegram.org/bot&lt;TOKEN&gt;/getUpdates</span> 접속</li>
          <li>응답의 <span className="font-mono text-gray-200">chat.id</span>를 <span className="font-mono text-gray-200">TELEGRAM_CHAT_ID</span>에 입력</li>
          <li>백엔드 서버 재시작 후 즐겨찾기에 알림 조건 등록</li>
        </ol>
      </div>
    </div>
  )
}
