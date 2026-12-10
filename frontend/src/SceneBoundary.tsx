import { Component, type ErrorInfo, type ReactNode } from 'react'

interface Props {
  children: ReactNode
  onFallback?: () => void
}

interface State {
  error: Error | null
}

/** 3D 渲染兜底：WebGL 不可用 / 驱动异常 / 组件抛错时不让整块变黑 */
export default class SceneBoundary extends Component<Props, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('[CASSIE] 3D 场景渲染失败：', error, info.componentStack)
  }

  render() {
    if (this.state.error) {
      return (
        <div className="scene-fallback">
          <b>3D 场景渲染失败</b>
          <p>{this.state.error.message || '未知错误'}</p>
          <p className="muted">
            可切换到「2D 平面」继续演示（平面图不依赖 WebGL）。
          </p>
          <button className="btn" onClick={() => { this.setState({ error: null }); this.props.onFallback?.() }}>
            切换到 2D 平面
          </button>
        </div>
      )
    }
    return this.props.children
  }
}

/** 运行时探测 WebGL 是否可用（评委机器/远程桌面常缺 GPU 加速） */
export function webglAvailable(): boolean {
  try {
    const c = document.createElement('canvas')
    const gl = c.getContext('webgl2') || c.getContext('webgl') || c.getContext('experimental-webgl')
    return Boolean(gl)
  } catch {
    return false
  }
}