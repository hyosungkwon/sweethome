import { useEffect } from 'react'
import { ComplexDetailContent } from '../pages/ComplexDetail'
import { useBackGuardModal } from '../hooks/useBackGuard'

export default function ComplexDetailModal({ complexId, onClose }) {
  useBackGuardModal(Boolean(complexId), onClose)
  useEffect(() => {
    function handleKey(e) {
      if (e.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', handleKey)
    return () => document.removeEventListener('keydown', handleKey)
  }, [onClose])

  useEffect(() => {
    document.body.style.overflow = 'hidden'
    return () => { document.body.style.overflow = '' }
  }, [])

  if (!complexId) return null

  return (
    <div className="fixed inset-0 z-50 flex items-stretch sm:items-start justify-center">
      {/* Backdrop */}
      <div
        className="hidden sm:block absolute inset-0 bg-black/70 backdrop-blur-sm"
        onClick={onClose}
      />
      {/* Panel: 모바일 풀스크린 / 데스크톱 중앙 모달 */}
      <div className="relative z-10 w-full h-full sm:h-auto sm:max-w-3xl sm:mx-4 sm:mt-10 sm:mb-8 sm:max-h-[calc(100dvh-5rem)] overflow-y-auto sm:rounded-xl bg-gray-950 sm:bg-gray-900 sm:border sm:border-gray-700 shadow-2xl">
        <ComplexDetailContent complexId={complexId} onClose={onClose} isModal />
      </div>
    </div>
  )
}
