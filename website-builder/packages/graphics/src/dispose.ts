import { useEffect, useMemo, type DependencyList } from "react";
import * as THREE from "three";

interface Disposable {
  dispose: () => void;
}

function isDisposableResource(value: unknown): value is THREE.Texture | THREE.WebGLRenderTarget {
  return value instanceof THREE.Texture || value instanceof THREE.WebGLRenderTarget;
}

function collectFromValue(value: unknown, out: Set<Disposable>): void {
  if (isDisposableResource(value)) {
    out.add(value);
  } else if (Array.isArray(value)) {
    for (const item of value) if (isDisposableResource(item)) out.add(item);
  }
}

function collectMaterial(material: THREE.Material, out: Set<Disposable>): void {
  out.add(material);
  for (const value of Object.values(material)) collectFromValue(value, out);
  const uniforms = (material as Partial<THREE.ShaderMaterial>).uniforms;
  if (uniforms) {
    for (const uniform of Object.values(uniforms)) {
      if (uniform) collectFromValue(uniform.value, out);
    }
  }
}

/**
 * Traverses `root` and disposes every geometry, material, texture referenced
 * by a material (including shader uniforms) and render target it finds.
 * Each resource is disposed at most once.
 */
export function disposeObject3D(root: THREE.Object3D): void {
  const resources = new Set<Disposable>();
  root.traverse((object) => {
    const candidate = object as THREE.Object3D & {
      geometry?: unknown;
      material?: unknown;
    };
    if (candidate.geometry instanceof THREE.BufferGeometry) resources.add(candidate.geometry);
    const material = candidate.material;
    if (Array.isArray(material)) {
      for (const m of material) if (m instanceof THREE.Material) collectMaterial(m, resources);
    } else if (material instanceof THREE.Material) {
      collectMaterial(material, resources);
    }
    for (const value of Object.values(object)) {
      if (value instanceof THREE.WebGLRenderTarget) resources.add(value);
    }
  });
  for (const resource of resources) resource.dispose();
}

/**
 * Memoises a disposable resource and disposes the previous instance whenever
 * `deps` change, and the current instance on unmount.
 */
export function useDisposable<T extends { dispose: () => void }>(
  factory: () => T,
  deps: DependencyList,
): T {
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const value = useMemo(factory, deps);
  useEffect(() => {
    return () => value.dispose();
  }, [value]);
  return value;
}
