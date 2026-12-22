import { Component, type ErrorInfo, type ReactNode } from "react";

export interface WebGLBoundaryProps {
  fallback: ReactNode;
  children: ReactNode;
  onError?: (e: Error) => void;
}

interface WebGLBoundaryState {
  error: Error | null;
}

/** Error boundary that swaps a WebGL subtree for a 2D fallback on failure. */
export class WebGLBoundary extends Component<WebGLBoundaryProps, WebGLBoundaryState> {
  override state: WebGLBoundaryState = { error: null };

  private logged = false;

  static getDerivedStateFromError(error: Error): WebGLBoundaryState {
    return { error };
  }

  override componentDidCatch(error: Error, _info: ErrorInfo): void {
    if (!this.logged) {
      this.logged = true;
      console.warn("[@wsb/graphics] WebGL rendering failed; showing fallback.", error);
    }
    this.props.onError?.(error);
  }

  override render(): ReactNode {
    if (this.state.error) return this.props.fallback;
    return this.props.children;
  }
}
