interface LogoProps {
  size?: number;
}

/** wordless mark: ekg pulse settling into a rising trend, full stop at the end */
export default function Logo({ size = 22 }: LogoProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 48 48"
      aria-label="lifeline logo"
      role="img"
    >
      <g
        fill="none"
        stroke="#10b981"
        strokeWidth="3"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d="M4 30h8l4-13 7 24 6-19 3 8h6" />
      </g>
      <circle cx="45" cy="30" r="3" fill="#10b981" />
    </svg>
  );
}