import { useCallback, useEffect, useState } from 'react'
import { useNotify } from 'react-admin'
import { Link as RouterLink, useParams } from 'react-router-dom'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Link from '@mui/material/Link'
import Typography from '@mui/material/Typography'
import {
  activeVersionOf,
  fetchRuleVersions,
  revertRule,
  ruleTitle,
  subtitle,
  turnLabel,
  turnLink,
  versionDate,
  type RuleKind,
  type RuleVersion,
  type RuleVersions,
} from './ruleVersions'

const AGENT_SETTINGS = '/settings/agent'

const Breadcrumb = ({ kind }: { kind: RuleKind }) => (
  <Typography variant="body2" color="text.secondary" component="nav" aria-label="Fil d'Ariane">
    Réglages ›{' '}
    <Link component={RouterLink} to={AGENT_SETTINGS} color="inherit" underline="hover">
      Maggie
    </Link>{' '}
    ›{' '}
    <Link component={RouterLink} to={`${AGENT_SETTINGS}?tab=${kind === 'skill' ? 'skills' : 'instructions'}`} color="inherit" underline="hover">
      {kind === 'skill' ? 'Compétences' : 'Instructions'}
    </Link>
  </Typography>
)

const Timeline = ({
  rule,
  reverting,
  onRevert,
}: {
  rule: RuleVersions
  reverting: number | null
  onRevert: (version: number) => void
}) => (
  <Box component="ol" sx={{ listStyle: 'none', m: 0, p: 0 }}>
    {rule.versions.map((version, index) => (
      <VersionItem
        key={version.version}
        version={version}
        active={version.version === rule.activeVersion}
        last={index === rule.versions.length - 1}
        busy={reverting !== null}
        onRevert={() => onRevert(version.version)}
      />
    ))}
  </Box>
)

const VersionItem = ({
  version,
  active,
  last,
  busy,
  onRevert,
}: {
  version: RuleVersion
  active: boolean
  last: boolean
  busy: boolean
  onRevert: () => void
}) => (
  <Box component="li" data-testid="rule-version" sx={{ display: 'grid', gridTemplateColumns: '16px minmax(0, 1fr)', columnGap: 1.5 }}>
    <Box sx={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
      <Box
        sx={{
          mt: '5px',
          width: 12,
          height: 12,
          borderRadius: '50%',
          boxSizing: 'border-box',
          flexShrink: 0,
          ...(active ? { bgcolor: 'primary.main' } : { border: 2, borderColor: 'text.disabled' }),
        }}
      />
      {!last && <Box sx={{ flex: 1, width: '1px', bgcolor: 'divider', mt: 0.5 }} />}
    </Box>
    <Box sx={{ pb: 2.5 }}>
      <Typography component="div" sx={{ fontSize: 14, fontWeight: 500 }}>
        {`v${version.version} · ${versionDate(version.createdAt)}`}
        {active && (
          <Box component="span" sx={{ color: 'primary.main' }}>
            {' · active'}
          </Box>
        )}
      </Typography>
      {version.note && (
        <Typography sx={{ fontSize: 13, mt: 0.5 }} color="text.secondary">
          {version.note}
        </Typography>
      )}
      {version.motivatedBy.length > 0 && (
        <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.75, mt: 1 }}>
          {version.motivatedBy.map((turn) => (
            <Box
              key={turn.turnId}
              component={RouterLink}
              to={turnLink(turn.turnId)}
              sx={{
                px: 1,
                py: 0.25,
                borderRadius: 4,
                fontSize: 12,
                color: 'primary.main',
                bgcolor: 'action.hover',
                textDecoration: 'none',
              }}
            >
              {turnLabel(turn.at)}
            </Box>
          ))}
        </Box>
      )}
      {!active && (
        <Button variant="outlined" size="small" sx={{ mt: 1.5, borderRadius: 4 }} disabled={busy} onClick={onRevert}>
          Revenir à cette version
        </Button>
      )}
    </Box>
  </Box>
)

/** One rule of Maggie and its versions (MAG-1088): the active one in a card, the others on a timeline. */
export const RuleVersionsPage = () => {
  const { kind, key } = useParams<{ kind: string; key: string }>()
  const notify = useNotify()
  const ruleKind: RuleKind = kind === 'instruction' ? 'instruction' : 'skill'
  const [rule, setRule] = useState<RuleVersions | null | undefined>(undefined)
  const [reverting, setReverting] = useState<number | null>(null)

  const load = useCallback(async () => {
    try {
      setRule(await fetchRuleVersions(ruleKind, key ?? ''))
    } catch {
      setRule((current) => current ?? null)
      notify('Les versions n’ont pas pu être chargées', { type: 'error' })
    }
  }, [ruleKind, key, notify])

  useEffect(() => {
    void load()
  }, [load])

  const revert = async (version: number) => {
    setReverting(version)
    try {
      await revertRule(ruleKind, key ?? '', version)
      await load()
      notify(`Version ${version} rétablie`, { type: 'success' })
    } catch {
      notify('La version n’a pas pu être rétablie', { type: 'error' })
    } finally {
      setReverting(null)
    }
  }

  if (rule === undefined) {
    return (
      <Box display="flex" justifyContent="center" py={4}>
        <CircularProgress size={24} />
      </Box>
    )
  }

  if (rule === null) {
    return (
      <Box sx={{ py: 2 }}>
        <Typography>Cette règle n&apos;existe plus.</Typography>
        <Link component={RouterLink} to={AGENT_SETTINGS}>
          Retour aux réglages de Maggie
        </Link>
      </Box>
    )
  }

  const active = activeVersionOf(rule)
  const lines = (active?.snapshot.content ?? '').split('\n')
  return (
    <Box sx={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) 380px', gap: '28px', alignItems: 'start' }}>
      <Box>
        <Breadcrumb kind={rule.kind} />
        <Typography component="h1" noWrap sx={{ fontSize: 22, fontWeight: 500, mt: 1 }}>
          {ruleTitle(rule)}
        </Typography>
        <Typography sx={{ fontSize: 13, mb: 2.5 }} color="text.secondary">
          {subtitle(rule)}
        </Typography>
        <Box sx={{ p: 2.5, borderRadius: '16px', bgcolor: 'background.paper' }}>
          <Typography sx={{ fontSize: 12, mb: 1.5 }} color="text.secondary">
            {`Version ${rule.activeVersion} · active`}
          </Typography>
          {lines.map((line, index) => (
            <Typography key={index} sx={{ fontSize: 14, lineHeight: 1.5, minHeight: '1.5em' }}>
              {line}
            </Typography>
          ))}
        </Box>
      </Box>
      <Box>
        <Typography component="h2" sx={{ fontSize: 15, fontWeight: 500, mb: 2 }}>
          Versions
        </Typography>
        <Timeline rule={rule} reverting={reverting} onRevert={revert} />
      </Box>
    </Box>
  )
}
