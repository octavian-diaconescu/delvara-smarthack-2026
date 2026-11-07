import type { Finding } from '../api/types'

/** Stable identity of a finding, used in the `?finding=` deep link: "<ip>|<port or empty>|<code>". */
export const findingKey = (f: Pick<Finding, 'ip' | 'port' | 'code'>): string => `${f.ip}|${f.port ?? ''}|${f.code}`

/** Anchor id of a device's findings group: dots are not friendly in URL fragments. */
export const deviceAnchor = (ip: string): string => `device-${ip.replace(/\./g, '-')}`
