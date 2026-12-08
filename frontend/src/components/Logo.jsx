import React from 'react';

export default function Logo({ size = 32, showText = true }) {
  return (
    <div style={{ display: 'inline-flex', alignItems: 'center', gap: 10 }}>
      <svg
        width={size}
        height={size}
        viewBox="0 0 40 40"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-label="ResearchPilot Logo"
      >
        <rect width="40" height="40" rx="10" fill="#1E3A8A" />
        {/* Academic Document Silhouette */}
        <path
          d="M11 9.5C11 8.67 11.67 8 12.5 8H22.5L29 14.5V30.5C29 31.33 28.33 32 27.5 32H12.5C11.67 32 11 31.33 11 30.5V9.5Z"
          fill="#EFF6FF"
          fillOpacity="0.16"
          stroke="#93C5FD"
          strokeWidth="1.6"
        />
        <path d="M22 8V15H29" stroke="#93C5FD" strokeWidth="1.6" strokeLinejoin="round" />
        {/* Document lines */}
        <path d="M15 19H23" stroke="#DBEAFE" strokeWidth="1.6" strokeLinecap="round" />
        <path d="M15 23H20" stroke="#DBEAFE" strokeWidth="1.6" strokeLinecap="round" />
        {/* AI Compass / Pilot Spark */}
        <circle cx="25.5" cy="25.5" r="5.5" fill="#0F766E" stroke="#5EEAD4" strokeWidth="1.5" />
        <path
          d="M25.5 22.3L26.5 24.5L28.7 25.5L26.5 26.5L25.5 28.7L24.5 26.5L22.3 25.5L24.5 24.5L25.5 22.3Z"
          fill="#FFFFFF"
        />
      </svg>
      {showText && (
        <div style={{ lineHeight: 1.1 }}>
          <span
            style={{
              fontFamily: "'Source Serif 4', Georgia, serif",
              fontWeight: 700,
              fontSize: '1.15rem',
              color: 'var(--text)',
            }}
          >
            Research<span style={{ color: 'var(--primary)' }}>Pilot</span>
          </span>
        </div>
      )}
    </div>
  );
}
