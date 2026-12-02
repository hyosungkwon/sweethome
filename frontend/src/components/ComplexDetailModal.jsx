import { useEffect } from 'react'
import { ComplexDetailContent } from '../pages/ComplexDetail'

export default function ComplexDetailModal({ complexId, onClose }) {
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
    <div className="fixed inset-0 z-50 flex items-start justify-center">
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-black/70 backdrop-blur-sm"
        onClick={onClose}
      />
      {/* Panel */}
      <div className="relative z-10 w-full max-w-3xl mx-4 mt-12 mb-8 max-h-[calc(100vh-5rem)] overflow-y-auto rounded-xl bg-gray-900 border border-gray-700 shadow-2xl">
        <ComplexDetailContent complexId={complexId} onClose={onClose} />
      </div>
    </div>
  )
}
