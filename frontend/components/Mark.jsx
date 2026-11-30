import Link from "next/link";

export function Mark({ href = "/" }) {
  return (
    <Link href={href} className="mark">
      <span className="mark-logo" aria-hidden="true">
        <svg width="32" height="32" viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
          {/* Background pill */}
          <rect width="32" height="32" rx="9" fill="#0e1621"/>
          {/* Candlestick bars */}
          <rect x="5" y="17" width="4" height="9" rx="1" fill="#ff5252" opacity="0.9"/>
          <line x1="7" y1="14" x2="7" y2="17" stroke="#ff5252" strokeWidth="1.4"/>
          <line x1="7" y1="26" x2="7" y2="28" stroke="#ff5252" strokeWidth="1.4"/>

          <rect x="11" y="12" width="4" height="10" rx="1" fill="#ff5252" opacity="0.9"/>
          <line x1="13" y1="8"  x2="13" y2="12" stroke="#ff5252" strokeWidth="1.4"/>
          <line x1="13" y1="22" x2="13" y2="24" stroke="#ff5252" strokeWidth="1.4"/>

          <rect x="17" y="10" width="4" height="8" rx="1" fill="#00c97a" opacity="0.9"/>
          <line x1="19" y1="7"  x2="19" y2="10" stroke="#00c97a" strokeWidth="1.4"/>
          <line x1="19" y1="18" x2="19" y2="21" stroke="#00c97a" strokeWidth="1.4"/>

          <rect x="23" y="6" width="4" height="10" rx="1" fill="#00c97a" opacity="0.9"/>
          <line x1="25" y1="4"  x2="25" y2="6"  stroke="#00c97a" strokeWidth="1.4"/>
          <line x1="25" y1="16" x2="25" y2="19" stroke="#00c97a" strokeWidth="1.4"/>

          {/* Trend arrow line */}
          <polyline points="7,22 13,18 19,13 25,8" stroke="#d7b56d" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" fill="none" strokeDasharray="1.5 2"/>
        </svg>
      </span>
      <span>StockTrend</span>
    </Link>
  );
}
