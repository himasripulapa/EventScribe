import { lazy, useEffect, useMemo, useRef, useState } from "react";
import { Navigate, useLocation } from "react-router-dom";
import DashboardGallery2D from "../components/DashboardGallery2D";
import Logo from "../components/Logo";
import { Scene3DWrapper, ViewModeToggle } from "../components/Scene3DWrapper";
import { LoadingState } from "../components/StateViews";
import { useAuth } from "../context/AuthContext";
import { use3DPreference } from "../hooks/use3DPreference";
import { buildGalleryCards } from "../utils/galleryCards";
import LoginPage from "./LoginPage";
import RegisterPage from "./RegisterPage";

const DashboardGallery3D = lazy(() => import("../3d/DashboardGallery3D"));

export default function AuthLayout() {
  const location = useLocation();
  const { isAuthenticated, initializing } = useAuth();
  const isRegister = location.pathname === "/register";

  const { prefer3D, webglSupported, fallbackReason, toggle3D } = use3DPreference({
    requiresWebGL: true,
  });

  const cards = useMemo(() => buildGalleryCards([]), []);
  const [transitionState, setTransitionState] = useState({ version: 0, direction: 1 });
  const [staggerTick, setStaggerTick] = useState(0);
  const [tilt, setTilt] = useState({ rx: 0, ry: 0 });

  const prevRegisterRef = useRef(isRegister);
  const frontFaceRef = useRef(null);
  const backFaceRef = useRef(null);
  const loginInputRef = useRef(null);
  const registerInputRef = useRef(null);

  const reducedMotion =
    typeof window !== "undefined" &&
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Keep inert attribute synchronized in DOM for hidden form face
  useEffect(() => {
    if (frontFaceRef.current) {
      frontFaceRef.current.inert = isRegister;
    }
    if (backFaceRef.current) {
      backFaceRef.current.inert = !isRegister;
    }
  }, [isRegister]);

  // Trigger 3D sphere rotation, stagger animation, and focus management on route switch
  useEffect(() => {
    if (prevRegisterRef.current === isRegister) return;
    prevRegisterRef.current = isRegister;

    setTransitionState((prev) => ({
      version: prev.version + 1,
      direction: isRegister ? 1 : -1,
    }));
    setStaggerTick((t) => t + 1);

    const delay = reducedMotion ? 30 : 480;
    const timer = window.setTimeout(() => {
      const targetInput = isRegister ? registerInputRef.current : loginInputRef.current;
      targetInput?.focus({ preventScroll: true });
    }, delay);

    return () => window.clearTimeout(timer);
  }, [isRegister, reducedMotion]);

  if (initializing) {
    return (
      <div className="main-container">
        <LoadingState message="Verifying your session..." />
      </div>
    );
  }

  if (isAuthenticated) {
    return <Navigate to="/dashboard" replace />;
  }

  function handleMouseMove(e) {
    if (reducedMotion) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const px = (e.clientX - rect.left) / rect.width - 0.5;
    const py = (e.clientY - rect.top) / rect.height - 0.5;
    // Max +-4 degrees subtle CSS 3D tilt
    setTilt({
      rx: Number((-py * 8).toFixed(2)),
      ry: Number((px * 8).toFixed(2)),
    });
  }

  function handleMouseLeave() {
    setTilt({ rx: 0, ry: 0 });
  }

  const galleryOverlayControls = (
    <>
      <div className="auth-brand-mark">
        <Logo size={36} />
        <span>EventScribe</span>
      </div>
      <ViewModeToggle
        prefer3D={prefer3D}
        onToggle={toggle3D}
        fallbackReason={fallbackReason}
        webglSupported={webglSupported}
      />
    </>
  );

  const galleryFallback = (
    <DashboardGallery2D
      cards={cards}
      onOpenWorkshop={() => {}}
      overlayControls={galleryOverlayControls}
      className="auth-gallery-panel"
      fixedTitle="Turn workshops into reports"
      hideDragHint
    />
  );

  return (
    <div className="auth-split">
      {/* Left 55%: Dark 3D/2D Sphere Gallery Panel */}
      <div className="auth-left-panel">
        <Scene3DWrapper enabled={prefer3D} fallback={galleryFallback}>
          <DashboardGallery3D
            cards={cards}
            onOpenWorkshop={() => {}}
            overlayControls={galleryOverlayControls}
            className="auth-gallery-panel"
            fixedTitle="Turn workshops into reports"
            hideDragHint
            transitionVersion={transitionState.version}
            transitionDirection={transitionState.direction}
          />
        </Scene3DWrapper>
      </div>

      {/* Right 45%: Light Vertically Centered 3D-Flipping Form Panel */}
      <div
        className="auth-right-panel"
        onMouseMove={handleMouseMove}
        onMouseLeave={handleMouseLeave}
      >
        <div className="auth-flip-stage">
          <div
            className="auth-card-tilt"
            style={
              reducedMotion
                ? undefined
                : { transform: `rotateX(${tilt.rx}deg) rotateY(${tilt.ry}deg)` }
            }
          >
            <div className={`auth-flip-inner${isRegister ? " is-flipped" : ""}`}>
              <div
                ref={frontFaceRef}
                className="auth-face auth-face-front"
                aria-hidden={isRegister}
              >
                <LoginPage
                  key={`login-${!isRegister ? staggerTick : "idle"}`}
                  inputRef={loginInputRef}
                  staggerActive={!isRegister && staggerTick > 0}
                />
              </div>

              <div
                ref={backFaceRef}
                className="auth-face auth-face-back"
                aria-hidden={!isRegister}
              >
                <RegisterPage
                  key={`reg-${isRegister ? staggerTick : "idle"}`}
                  inputRef={registerInputRef}
                  staggerActive={isRegister && staggerTick > 0}
                />
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
