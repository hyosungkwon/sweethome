import { useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

const EXIT_WINDOW_MS = 2000
const DEBOUNCE_MS = 250
export const BACK_EXIT_TOAST_MESSAGE = '한 번 더 누르면 나갑니다'

// 모듈 단일 모달 스택 및 내부 pop 무시 카운터 (popstate 리스너는 useBackGuard 1개만 유지)
const modalStack = []
let modalSeq = 0
let ignorePopCount = 0

function getCurrentRoute(isHashRouter) {
  if (isHashRouter) {
    const raw = window.location.hash || '#/'
    const withoutHash = raw.startsWith('#') ? raw.slice(1) : raw
    const qIdx = withoutHash.indexOf('?')
    const path = (qIdx === -1 ? withoutHash : withoutHash.slice(0, qIdx)) || '/'
    const search = qIdx === -1 ? '' : withoutHash.slice(qIdx)
    return { path, full: `${path}${search}` }
  }
  const base = (import.meta.env.BASE_URL || '/').replace(/\/$/, '')
  let path = window.location.pathname || '/'
  if (base && path.startsWith(base)) {
    path = path.slice(base.length) || '/'
  }
  const search = window.location.search || ''
  return { path, full: `${path}${search}` }
}

function pushGuardState() {
  const nextState = { ...(window.history.state || {}), __backGuard: true }
  delete nextState.__backGuardModal
  delete nextState.__backGuardModalId
  window.history.pushState(nextState, '', window.location.href)
}

function pushModalState(modalId) {
  window.history.pushState(
    {
      ...(window.history.state || {}),
      __backGuard: true,
      __backGuardModal: true,
      __backGuardModalId: modalId,
    },
    '',
    window.location.href
  )
}

function replaceModalState(modalId) {
  window.history.replaceState(
    {
      ...(window.history.state || {}),
      __backGuard: true,
      __backGuardModal: true,
      __backGuardModalId: modalId,
    },
    '',
    window.location.href
  )
}

/**
 * 모달·바텀시트·팝업이 열릴 때 히스토리 엔트리를 1겹 쌓고,
 * 안드로이드 뒤로가기 시 라우트 이동 대신 이 모달부터 닫히게 등록한다.
 */
export function useBackGuardModal(isOpen, onClose) {
  const onCloseRef = useRef(onClose)
  onCloseRef.current = onClose

  useEffect(() => {
    if (!isOpen) return undefined

    const id = `bg-modal-${++modalSeq}`
    const entry = {
      id,
      onClose: () => onCloseRef.current?.(),
      closedByPop: false,
    }

    const currentModalId = window.history.state?.__backGuardModalId
    const isOrphanedModalState =
      Boolean(currentModalId) && !modalStack.some(item => item.id === currentModalId)

    modalStack.push(entry)
    if (isOrphanedModalState) {
      replaceModalState(id)
    } else {
      pushModalState(id)
    }

    return () => {
      const idx = modalStack.findIndex(item => item.id === id)
      if (idx !== -1) {
        modalStack.splice(idx, 1)
      }
      if (entry.closedByPop) return
      // StrictMode 재마운트 또는 모달 내 navigate(replace:true)와 충돌하지 않도록 다음 틱에서 확인
      setTimeout(() => {
        if (window.history.state?.__backGuardModalId === id) {
          ignorePopCount += 1
          window.history.back()
        }
      }, 0)
    }
  }, [isOpen])
}

/**
 * 안드로이드 뒤로가기 네비게이션 가드 (단일 popstate 핸들러).
 * 우선순위: (1) 열린 모달·시트 닫기 → (2) 하위 라우트에서 홈 복귀 → (3) 홈에서 2초 내 2회 뒤로가기 시 이탈.
 */
export function useBackGuard({ isHashRouter = false } = {}) {
  const location = useLocation()
  const navigate = useNavigate()
  const [toastVisible, setToastVisible] = useState(false)

  const prevPathRef = useRef(location.pathname || '/')
  const prevFullRef = useRef(`${location.pathname || '/'}${location.search || ''}`)
  const exitArmedUntilRef = useRef(0)
  const lastHandledAtRef = useRef(0)
  const toastTimerRef = useRef(null)
  const exitingRef = useRef(false)
  const navigateRef = useRef(navigate)
  navigateRef.current = navigate

  useEffect(() => {
    const path = location.pathname || '/'
    prevPathRef.current = path
    prevFullRef.current = `${path}${location.search || ''}`
  }, [location.pathname, location.search])

  useEffect(() => {
    // 최초 진입 시 가드 엔트리 1회만 적재 (새로고침·StrictMode 중복 방지)
    if (!window.history.state?.__backGuard) {
      pushGuardState()
    }

    function clearExitPrompt() {
      exitArmedUntilRef.current = 0
      setToastVisible(false)
      if (toastTimerRef.current) {
        clearTimeout(toastTimerRef.current)
        toastTimerRef.current = null
      }
    }

    function handlePopState() {
      if (exitingRef.current) return

      if (ignorePopCount > 0) {
        ignorePopCount -= 1
        return
      }

      const now = Date.now()
      const { path: nextPath, full: nextFull } = getCurrentRoute(isHashRouter)
      const prevPath = prevPathRef.current
      const prevFull = prevFullRef.current

      // 250ms 이내 연속 popstate 디바운스 (소진된 가드·모달 엔트리는 복구)
      if (now - lastHandledAtRef.current < DEBOUNCE_MS) {
        const topModal = modalStack[modalStack.length - 1]
        if (topModal && window.history.state?.__backGuardModalId !== topModal.id) {
          pushModalState(topModal.id)
        } else if (!topModal && nextPath === '/' && !window.history.state?.__backGuard) {
          pushGuardState()
        }
        return
      }
      lastHandledAtRef.current = now

      // (1) 열려 있는 모달·바텀시트가 있으면 최상위 1개만 닫기
      if (modalStack.length > 0) {
        const top = modalStack.pop()
        top.closedByPop = true
        try {
          top.onClose()
        } catch {
          // 모달 닫기 콜백 오류 무시
        }
        return
      }

      // (2-a) 브라우저 히스토리로 다른 라우트·쿼리 상태로 이동하거나 가드 엔트리로 복귀한 경우 (라우터에 위임)
      if (nextFull !== prevFull || window.history.state?.__backGuard) {
        clearExitPrompt()
        prevPathRef.current = nextPath
        prevFullRef.current = nextFull
        return
      }

      // (2-b) 딥링크 등으로 하위 라우트에 바로 진입해 이전 엔트리가 없는 경우 → 홈으로 복귀
      if (prevPath !== '/') {
        clearExitPrompt()
        prevPathRef.current = '/'
        prevFullRef.current = '/'
        navigateRef.current('/', { replace: true })
        setTimeout(() => {
          if (!window.history.state?.__backGuard) {
            pushGuardState()
          }
        }, 0)
        return
      }

      // (3) 홈 초기 상태: 2초 내 2회째 뒤로가기 → 가드 소진하며 실제 이탈
      if (exitArmedUntilRef.current > now) {
        clearExitPrompt()
        exitingRef.current = true
        window.history.back()
        return
      }

      // 홈 첫 뒤로가기 → 토스트 2초 표시 + 가드 엔트리 재적재
      exitArmedUntilRef.current = now + EXIT_WINDOW_MS
      setToastVisible(true)
      if (toastTimerRef.current) clearTimeout(toastTimerRef.current)
      toastTimerRef.current = setTimeout(() => {
        exitArmedUntilRef.current = 0
        setToastVisible(false)
        toastTimerRef.current = null
      }, EXIT_WINDOW_MS)

      if (!window.history.state?.__backGuard) {
        pushGuardState()
      }
    }

    window.addEventListener('popstate', handlePopState, true)
    return () => {
      window.removeEventListener('popstate', handlePopState, true)
      if (toastTimerRef.current) {
        clearTimeout(toastTimerRef.current)
        toastTimerRef.current = null
      }
    }
  }, [isHashRouter])

  return {
    toastVisible,
    toastMessage: BACK_EXIT_TOAST_MESSAGE,
  }
}
