import type { ReactNode } from 'react'
import type { DeviceType } from '../api/types'
import { useT, type DictKey } from '../i18n'

// Simple 24x24 stroke icons. They are decorative (aria-hidden): the type label next to them
// always carries the meaning.
const PATHS: Record<DeviceType, ReactNode> = {
  router: (
    <>
      <rect x="3" y="14" width="18" height="6" rx="1" />
      <path d="M7 17h.01M11 17h.01M8 14l-2-8M16 14l2-8" />
    </>
  ),
  camera: (
    <>
      <rect x="3" y="7" width="14" height="10" rx="2" />
      <path d="M17 11l4-2v6l-4-2" />
    </>
  ),
  printer: (
    <>
      <path d="M7 9V3h10v6M7 17H4v-7h16v7h-3" />
      <rect x="7" y="14" width="10" height="7" />
    </>
  ),
  nas: (
    <>
      <rect x="4" y="4" width="16" height="7" rx="1" />
      <rect x="4" y="13" width="16" height="7" rx="1" />
      <path d="M8 7.5h.01M8 16.5h.01" />
    </>
  ),
  windows_pc: (
    <>
      <rect x="3" y="4" width="18" height="12" rx="1" />
      <path d="M8 21h8M12 16v5" />
    </>
  ),
  laptop: (
    <>
      <rect x="5" y="5" width="14" height="10" rx="1" />
      <path d="M2 19h20" />
    </>
  ),
  phone: (
    <>
      <rect x="7" y="2" width="10" height="20" rx="2" />
      <path d="M11 18h2" />
    </>
  ),
  smart_tv: (
    <>
      <rect x="2" y="4" width="20" height="13" rx="1" />
      <path d="M8 21h8M12 17v4" />
    </>
  ),
  smart_hub: (
    <>
      <circle cx="12" cy="12" r="3" />
      <path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M18.4 5.6l-2.1 2.1M7.7 16.3l-2.1 2.1" />
    </>
  ),
  iot_device: (
    <>
      <rect x="7" y="7" width="10" height="10" rx="1" />
      <path d="M10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4" />
    </>
  ),
  server: (
    <>
      <rect x="4" y="3" width="16" height="6" rx="1" />
      <rect x="4" y="11" width="16" height="6" rx="1" />
      <path d="M8 6h.01M8 14h.01M8 21h8" />
    </>
  ),
  single_board: (
    <>
      <rect x="3" y="6" width="18" height="12" rx="1" />
      <rect x="8" y="9" width="5" height="5" />
      <path d="M16 9h2M16 12h2M16 15h2" />
    </>
  ),
  unknown: (
    <>
      <rect x="4" y="4" width="16" height="16" rx="3" />
      <path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.4-1 .9-1 1.7M12 17h.01" />
    </>
  ),
}

export function DeviceTypeIcon({ type }: { type: DeviceType }) {
  return (
    <svg
      className="type-icon"
      viewBox="0 0 24 24"
      width="1.25em"
      height="1.25em"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      {PATHS[type] ?? PATHS.unknown}
    </svg>
  )
}

/** Icon plus the translated type label (the label is the accessible meaning). */
export function DeviceTypeLabel({ type }: { type: DeviceType }) {
  const t = useT()
  return (
    <span className="type-label">
      <DeviceTypeIcon type={type} />
      <span>{t(`deviceType.${type}` as DictKey)}</span>
    </span>
  )
}
