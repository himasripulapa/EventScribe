export default function Logo({ size = 32 }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 36 36"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
    >
      <rect x="2" y="2" width="32" height="32" rx="8" fill="#1E3A8A" />
      <path
        d="M10 12H26M10 18H21M10 24H17"
        stroke="#FFFFFF"
        strokeWidth="2.4"
        strokeLinecap="round"
      />
      <circle cx="24.5" cy="23.5" r="3.5" fill="#10B981" />
    </svg>
  );
}
