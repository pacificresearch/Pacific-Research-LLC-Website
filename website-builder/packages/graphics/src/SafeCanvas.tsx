import { Canvas, type RootState } from "@react-three/fiber";
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
} from "react";
import { useWebGLAvailable } from "./capability";
import { WebGLBoundary } from "./WebGLBoundary";

export interface SafeCanvasProps {
  children: ReactNode;
  fallback: ReactNode;
  className?: string;
  dpr?: [number, number];
  camera?: { position?: [number, number, number]; fov?: number };
  frameloop?: "always" | "demand";
  ariaLabel?: string;
  onCreated?: (state: RootState) => void;
  /** When true the canvas receives pointer events; otherwise DOM above/below stays interactive. */
  interactive?: boolean;
}

const DEFAULT_DPR: [number, number] = [1, 2];
const GL_OPTIONS = {
  antialias: true,
  alpha: true,
  powerPreference: "high-performance",
} as const;

/**
 * A WebGL canvas that fills its positioned parent and falls back to 2D
 * content when WebGL is unavailable, throws, or loses its context.
 */
export function SafeCanvas({
  children,
  fallback,
  className,
  dpr = DEFAULT_DPR,
  camera,
  frameloop = "always",
  ariaLabel,
  onCreated,
  interactive = false,
}: SafeCanvasProps): JSX.Element {
  const available = useWebGLAvailable();
  const [failed, setFailed] = useState(false);
  const detachRef = useRef<(() => void) | null>(null);
  const onCreatedRef = useRef(onCreated);
  onCreatedRef.current = onCreated;

  useEffect(
    () => () => {
      detachRef.current?.();
      detachRef.current = null;
    },
    [],
  );

  const handleCreated = useCallback((state: RootState) => {
    detachRef.current?.();
    const element = state.gl.domElement;
    const onLost = (): void => setFailed(true);
    element.addEventListener("webglcontextlost", onLost, false);
    detachRef.current = () => element.removeEventListener("webglcontextlost", onLost, false);
    onCreatedRef.current?.(state);
  }, []);

  const handleError = useCallback(() => setFailed(true), []);

  const pointerEvents: CSSProperties["pointerEvents"] = interactive ? "auto" : "none";
  const container: CSSProperties = {
    position: "absolute",
    inset: 0,
    overflow: "hidden",
    pointerEvents,
  };

  if (available !== true || failed) {
    return (
      <div className={className} style={container}>
        {fallback}
      </div>
    );
  }

  const cameraProps: { position?: [number, number, number]; fov?: number } = {};
  if (camera?.position) cameraProps.position = camera.position;
  if (camera?.fov !== undefined) cameraProps.fov = camera.fov;

  return (
    <div className={className} style={container}>
      <WebGLBoundary fallback={fallback} onError={handleError}>
        <Canvas
          gl={GL_OPTIONS}
          dpr={dpr}
          camera={cameraProps}
          frameloop={frameloop}
          onCreated={handleCreated}
          role={ariaLabel ? "img" : undefined}
          aria-label={ariaLabel}
          aria-hidden={ariaLabel ? undefined : true}
          style={{
            position: "absolute",
            inset: 0,
            width: "100%",
            height: "100%",
            display: "block",
            overflow: "hidden",
            pointerEvents,
            touchAction: interactive ? "pan-y" : "auto",
          }}
        >
          {children}
        </Canvas>
      </WebGLBoundary>
    </div>
  );
}
