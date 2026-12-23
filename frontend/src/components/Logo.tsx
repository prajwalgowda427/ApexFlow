import React, { useId } from 'react'
import { cn } from '@/lib/utils'

/**
 * ApexFlow brand mark: a geometric "A" apex with a flow wave, set on a
 * rounded indigo -> cyan gradient tile. Matches theme/logo/*.svg.
 */
export function LogoMark({
  size = 36,
  className,
}: {
  size?: number
  className?: string
}) {
  const rawId = useId()
  const uid = rawId.replace(/[^a-zA-Z0-9]/g, '')
  const tileId = `afTile${uid}`
  const shineId = `afShine${uid}`
  const sparkId = `afSpark${uid}`

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={cn('shrink-0', className)}
      aria-hidden="true"
      focusable="false"
    >
      <defs>
        <linearGradient id={tileId} x1="6" y1="4" x2="58" y2="60" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#6366f1" />
          <stop offset="0.52" stopColor="#4f46e5" />
          <stop offset="1" stopColor="#06b6d4" />
        </linearGradient>
        <linearGradient id={shineId} x1="32" y1="2" x2="32" y2="34" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#ffffff" stopOpacity="0.32" />
          <stop offset="1" stopColor="#ffffff" stopOpacity="0" />
        </linearGradient>
        <radialGradient id={sparkId} cx="0.5" cy="0.5" r="0.5">
          <stop offset="0" stopColor="#ffffff" stopOpacity="0.95" />
          <stop offset="1" stopColor="#67e8f9" stopOpacity="0" />
        </radialGradient>
      </defs>
      <rect x="2" y="2" width="60" height="60" rx="16" fill={`url(#${tileId})`} />
      <rect x="2" y="2" width="60" height="60" rx="16" fill={`url(#${shineId})`} />
      <circle cx="45" cy="19" r="10" fill={`url(#${sparkId})`} opacity="0.55" />
      <path
        d="M18.5 47.5 L32 15.5 L45.5 47.5"
        fill="none"
        stroke="#ffffff"
        strokeWidth="7.2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M25.6 38.4 C28.8 35.6 35.2 35.6 38.4 38.4"
        fill="none"
        stroke="#ffffff"
        strokeWidth="5.6"
        strokeLinecap="round"
      />
      <circle cx="32" cy="15.6" r="3.1" fill="#ffffff" />
    </svg>
  )
}

export function Logo({
  size = 36,
  onDark = false,
  className,
  textClassName,
}: {
  size?: number
  /** Use light wordmark colours on permanently dark surfaces (footer, CTA). */
  onDark?: boolean
  className?: string
  textClassName?: string
}) {
  return (
    <span className={cn('inline-flex items-center gap-2.5 select-none', className)}>
      <span className="sr-only">ApexFlow</span>
      <LogoMark size={size} />
      <span
        className={cn(
          'font-extrabold tracking-tight leading-none',
          textClassName,
        )}
        style={{ fontSize: Math.max(18, Math.round(size * 0.58)) }}
      >
        <span className={onDark ? 'text-white' : 'text-af-ink'}>Apex</span>
        <span
          className={cn(
            'bg-clip-text text-transparent',
            onDark
              ? 'bg-gradient-to-r from-indigo-300 to-cyan-300'
              : 'bg-af-grad',
          )}
        >
          Flow
        </span>
      </span>
    </span>
  )
}

export default Logo
