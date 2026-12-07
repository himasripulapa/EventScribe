export function PixelHandCursor({ direction = "left" }) {
  const flipStyle = direction === "right" ? { transform: "scaleX(-1)" } : undefined;
  return (
    <svg
      width="28"
      height="28"
      viewBox="0 0 16 16"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      style={flipStyle}
      aria-hidden="true"
    >
      {/* Pixel-art pointing hand cursor */}
      <rect x="6" y="3" width="6" height="2" fill="#f8fafc" />
      <rect x="2" y="5" width="10" height="2" fill="#f8fafc" />
      <rect x="1" y="7" width="12" height="2" fill="#f8fafc" />
      <rect x="5" y="9" width="8" height="2" fill="#f8fafc" />
      <rect x="6" y="11" width="6" height="2" fill="#f8fafc" />
      <rect x="12" y="6" width="2" height="5" fill="#94a3b8" />
      <rect x="6" y="5" width="1" height="6" fill="#0f172a" />
    </svg>
  );
}
