import { agentFetch } from './agentFetch'

export type RuleKind = 'skill' | 'instruction'

export interface RuleVersion {
  version: number
  snapshot: { content?: string; kind?: string; skill?: string; description?: string; tags?: string[] }
  author: string
  motivatedBy: Array<{ turnId: string; at: string | null }>
  revertOf: number | null
  note: string | null
  createdAt: string | null
}

/** `GET /agent/rules/{kind}/{key}/versions` (MAG-1080): the most recent version first. */
export interface RuleVersions {
  kind: RuleKind
  key: string
  activeVersion: number
  versions: RuleVersion[]
}

const rulePath = (kind: RuleKind, key: string) => `/rules/${kind}/${encodeURIComponent(key)}`

/** `null` when the rule no longer exists (404). */
export async function fetchRuleVersions(kind: RuleKind, key: string): Promise<RuleVersions | null> {
  const res = await agentFetch(`${rulePath(kind, key)}/versions`)
  if (res.status === 404) return null
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as RuleVersions
}

export async function revertRule(kind: RuleKind, key: string, version: number): Promise<void> {
  const res = await agentFetch(`${rulePath(kind, key)}/revert`, { method: 'POST', body: JSON.stringify({ version }) })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
}

export const rulePage = (kind: RuleKind, key: string) => `/settings/agent/rules/${kind}/${encodeURIComponent(key)}`

export const turnLink = (turnId: string) => `/settings/agent?tab=journal&turn=${encodeURIComponent(turnId)}`

/** « 21 nov. » */
export function versionDate(iso: string | null): string {
  if (!iso) return '—'
  return new Date(iso).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short' })
}

/** « tour du 21 nov. 8:30 » */
export function turnLabel(at: string | null): string {
  if (!at) return 'tour'
  const date = new Date(at)
  const time = `${date.getHours()}:${String(date.getMinutes()).padStart(2, '0')}`
  return `tour du ${versionDate(at)} ${time}`
}

export function activeVersionOf(rule: RuleVersions): RuleVersion | undefined {
  return rule.versions.find((version) => version.version === rule.activeVersion)
}

/** What the rule is called: the skill's name, or the instruction's text. */
export function ruleTitle(rule: RuleVersions): string {
  return rule.kind === 'skill' ? rule.key : (activeVersionOf(rule)?.snapshot.content ?? '')
}

/** « Compétence apprise · version 3 active depuis le 21 nov. » */
export function subtitle(rule: RuleVersions): string {
  const active = activeVersionOf(rule)
  let what = 'Compétence apprise'
  if (rule.kind === 'instruction') {
    const snapshot = active?.snapshot
    what = snapshot?.kind === 'skill' ? `Préférence de « ${snapshot.skill} »` : 'Consigne'
  }
  return `${what} · version ${rule.activeVersion} active depuis le ${versionDate(active?.createdAt ?? null)}`
}
