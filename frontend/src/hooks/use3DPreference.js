import { useCallback, useEffect, useState } from "react";

function detectWebGL() {
  if (typeof document === "undefined") return false;
  try {
    const canvas = document.createElement("canvas");
    return Boolean(
      window.WebGLRenderingContext &&
        (canvas.getContext("webgl2") || canvas.getContext("webgl") || canvas.getContext("experimental-webgl"))
    );
  } catch {
    return false;
  }
}

function getEnvironmentConstraints() {
  if (typeof window === "undefined") {
    return { narrowViewport: false, lowCores: false, reducedMotion: false };
  }
  const narrowViewport = window.innerWidth < 768;
  const lowCores =
    typeof navigator !== "undefined" &&
    typeof navigator.hardwareConcurrency === "number" &&
    navigator.hardwareConcurrency <= 4;
  const reducedMotion =
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  return { narrowViewport, lowCores, reducedMotion };
}

export function use3DPreference({ requiresWebGL = true } = {}) {
  const [constraints, setConstraints] = useState(getEnvironmentConstraints);
  const [webglSupported] = useState(() => (requiresWebGL ? detectWebGL() : true));
  const [userOverride, setUserOverride] = useState(null); // null | "2d" | "3d"

  useEffect(() => {
    function handleChange() {
      setConstraints(getEnvironmentConstraints());
    }
    window.addEventListener("resize", handleChange);

    let mediaQuery = null;
    if (typeof window.matchMedia === "function") {
      mediaQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
      if (mediaQuery.addEventListener) {
        mediaQuery.addEventListener("change", handleChange);
      }
    }

    return () => {
      window.removeEventListener("resize", handleChange);
      if (mediaQuery && mediaQuery.removeEventListener) {
        mediaQuery.removeEventListener("change", handleChange);
      }
    };
  }, []);

  const isLowPower =
    constraints.narrowViewport || constraints.lowCores || constraints.reducedMotion;

  let fallbackReason = "";
  if (requiresWebGL && !webglSupported) {
    fallbackReason = "WebGL unavailable";
  } else if (constraints.reducedMotion) {
    fallbackReason = "Reduced motion preference";
  } else if (constraints.narrowViewport) {
    fallbackReason = "Small screen (<768px)";
  } else if (constraints.lowCores) {
    fallbackReason = "Low-power CPU";
  }

  const autoAllow3D = !isLowPower && (!requiresWebGL || webglSupported);
  const prefer3D =
    userOverride === "3d"
      ? !requiresWebGL || webglSupported
      : userOverride === "2d"
      ? false
      : autoAllow3D;

  const toggle3D = useCallback(() => {
    setUserOverride((prev) => {
      const current =
        prev === "3d" ? true : prev === "2d" ? false : autoAllow3D;
      return current ? "2d" : "3d";
    });
  }, [autoAllow3D]);

  return {
    prefer3D,
    isLowPower,
    webglSupported,
    fallbackReason,
    toggle3D,
  };
}
