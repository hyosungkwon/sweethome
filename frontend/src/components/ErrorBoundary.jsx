import { Component } from 'react'

export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props)
    this.state = { hasError: false, errorMessage: '' }
  }

  static getDerivedStateFromError(error) {
    return {
      hasError: true,
      errorMessage: error?.message || '화면을 불러오는 중 오류가 발생했습니다.',
    }
  }

  componentDidCatch(error, info) {
    console.error('[ErrorBoundary]', error, info)
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="max-w-lg mx-auto my-12 p-6 rounded-xl bg-gray-900 border border-red-800/60 text-center space-y-3">
          <p className="text-2xl">⚠️</p>
          <h2 className="text-base font-bold text-gray-100">화면을 표시할 수 없습니다</h2>
          <p className="text-xs text-gray-400 leading-relaxed break-words">
            {this.state.errorMessage}
          </p>
          <p className="text-[11px] text-gray-500">
            스냅샷 데이터 갱신 직후 캐시 불일치가 발생했을 수 있습니다. 새로고침해 주세요.
          </p>
          <div className="flex items-center justify-center gap-2 pt-2">
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium rounded-lg"
            >
              새로고침
            </button>
            <button
              type="button"
              onClick={() => {
                this.setState({ hasError: false, errorMessage: '' })
                window.location.hash = '#/'
              }}
              className="px-4 py-2 bg-gray-800 hover:bg-gray-700 text-gray-300 text-xs rounded-lg"
            >
              대시보드로 이동
            </button>
          </div>
        </div>
      )
    }
    return this.props.children
  }
}
