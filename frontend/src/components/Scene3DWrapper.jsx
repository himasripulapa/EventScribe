import { Component, Suspense } from "react";

export class SceneErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  componentDidCatch() {
    if (typeof this.props.onError === "function") {
      this.props.onError();
    }
  }

  render() {
    if (this.state.hasError) {
      return this.props.fallback || null;
    }
    return this.props.children;
  }
}

export function ViewModeToggle({ prefer3D, onToggle, fallbackReason = "", webglSupported = true }) {
  return (
    <div style={{ display: "inline-flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
      <button
        type="button"
        className="btn btn-secondary btn-sm"
        aria-pressed={prefer3D}
        onClick={onToggle}
        disabled={!prefer3D && !webglSupported}
        title={
          !webglSupported
            ? "WebGL is not supported on this device"
            : prefer3D
            ? "Switch to lightweight 2D view"
            : "Switch to interactive 3D view"
        }
      >
        {prefer3D ? "Switch to 2D" : "Switch to 3D"}
      </button>
      {!prefer3D && fallbackReason ? (
        <span style={{ fontSize: "var(--text-sm)", color: "var(--text-muted)" }}>
          2D mode ({fallbackReason})
        </span>
      ) : null}
    </div>
  );
}

export function Scene3DWrapper({ enabled, fallback, children }) {
  if (!enabled) {
    return fallback || null;
  }

  return (
    <SceneErrorBoundary fallback={fallback}>
      <Suspense fallback={fallback}>{children}</Suspense>
    </SceneErrorBoundary>
  );
}
