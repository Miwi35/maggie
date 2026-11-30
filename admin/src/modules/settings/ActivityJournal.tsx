import { useCallback, useEffect, useRef, useState } from 'react'
import { useNotify } from 'react-admin'
import { alpha } from '@mui/material/styles'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import IconButton from '@mui/material/IconButton'
import Typography from '@mui/material/Typography'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import ReplayIcon from '@mui/icons-material/Replay'
import { agentFetch } from './agentFetch'
import {
  authorizedLabel,
  callSegments,
  dayTitle,
  formatDuration,
  formatEuros,
  formatTime,
  formatTokens,
  type Activity,
  type ActivityDay,
  type ActivityEntry,
  type Trigger,
} from './activityJournal'

const JOURNAL_DAYS = 30
const COLUMNS = '64px 130px minmax(0, 1fr) 190px 70px 90px 70px 24px'

const TRIGGERS: Record<Trigger, { label: string; color: string }> = {
  message: { label: 'Message', color: '#0f9d9a' },
  proaction: { label: 'Proaction', color: '#d6457f' },
  planning: { label: 'Planification', color: '#7c4dff' },
  night: { label: 'Nuit', color: '#7a7f87' },
}

const tabular = { fontVariantNumeric: 'tabular-nums' } as const
const ellipsis = { overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' } as const

const Pill = ({ trigger }: { trigger: Trigger }) => {
  const { label, color } = TRIGGERS[trigger] ?? TRIGGERS.night
  return (
    <Box
      component="span"
      sx={{ px: 1, py: 0.25, borderRadius: 4, fontSize: 12, fontWeight: 500, color, bgcolor: alpha(color, 0.14), width: 'fit-content' }}
    >
      {label}
    </Box>
  )
}

interface RelaunchProps {
  relaunching: boolean
  onRelaunch: () => void
}

const RelaunchButton = ({ relaunching, onRelaunch }: RelaunchProps) => (
  <Button
    variant="contained"
    size="small"
    startIcon={relaunching ? <CircularProgress size={16} /> : <ReplayIcon />}
    onClick={onRelaunch}
    disabled={relaunching}
    sx={{ flexShrink: 0 }}
  >
    Relancer la planification maintenant
  </Button>
)

const Details = ({ entry, relaunching, onRelaunch }: { entry: ActivityEntry } & RelaunchProps) => (
  <Box
    sx={{
      display: 'grid',
      gridTemplateColumns: 'minmax(0, 1fr) minmax(0, 1fr) auto',
      gap: 3,
      pl: '88px',
      pr: 2,
      py: 1.5,
      bgcolor: 'action.hover',
      fontSize: 13,
    }}
  >
    <Box>
      <Typography variant="caption" color="text.secondary">
        Appels
      </Typography>
      <Typography variant="body2">
        {callSegments(entry).map((segment, index) => (
          <span key={index}>
            {index > 0 && ' · '}
            <Box component="span" data-testid="activity-call" sx={{ color: segment.error ? 'error.main' : undefined }}>
              {segment.text}
            </Box>
          </span>
        ))}
      </Typography>
    </Box>
    <Box>
      <Box sx={{ display: 'grid', gridTemplateColumns: '1fr auto auto', columnGap: 2 }} role="table" aria-label="Coût par modèle">
        <Box role="row" sx={{ display: 'contents', color: 'text.secondary', fontSize: 12 }}>
          <span role="columnheader">Modèle</span>
          <span role="columnheader">Tokens</span>
          <span role="columnheader">Coût</span>
        </Box>
        {entry.models.map((model) => (
          <Box role="row" key={model.model} sx={{ display: 'contents', ...tabular }}>
            <span role="cell">{model.label}</span>
            <span role="cell">{formatTokens(model.tokens)}</span>
            <span role="cell">{formatEuros(model.costEur)}</span>
          </Box>
        ))}
      </Box>
    </Box>
    <Box>
      {entry.trigger === 'planning' && <RelaunchButton relaunching={relaunching} onRelaunch={onRelaunch} />}
    </Box>
  </Box>
)

const Row = ({
  entry,
  open,
  onToggle,
  relaunching,
  onRelaunch,
}: { entry: ActivityEntry; open: boolean; onToggle: () => void } & RelaunchProps) => {
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (open) ref.current?.scrollIntoView?.({ block: 'center' })
    // only on arrival: a toggle by hand does not move the page
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  const authorized = authorizedLabel(entry.authorizedBy)
  return (
    <Box ref={ref} data-testid="activity-row" sx={{ borderTop: 1, borderColor: 'divider' }}>
      <Box
        onClick={onToggle}
        sx={{ display: 'grid', gridTemplateColumns: COLUMNS, alignItems: 'center', columnGap: 1, py: 1.25, cursor: 'pointer', fontSize: 14, ...tabular }}
      >
        <span>{formatTime(entry.startedAt)}</span>
        <Pill trigger={entry.trigger} />
        <Box sx={{ ...ellipsis, color: entry.status === 'failed' ? 'error.main' : undefined }} title={entry.what}>
          {entry.status === 'failed' && entry.error ? entry.error : entry.what}
        </Box>
        <Box sx={ellipsis} title={authorized}>
          {authorized}
        </Box>
        <span>{formatDuration(entry.durationMs)}</span>
        <span>{formatTokens(entry.tokens)}</span>
        <span>{formatEuros(entry.costEur)}</span>
        <IconButton size="small" aria-label={open ? 'Replier' : 'Déplier'} aria-expanded={open}>
          <ExpandMoreIcon fontSize="small" sx={{ transform: open ? 'rotate(180deg)' : undefined }} />
        </IconButton>
      </Box>
      {open && <Details entry={entry} relaunching={relaunching} onRelaunch={onRelaunch} />}
    </Box>
  )
}

const DayHeader = ({ day }: { day: ActivityDay }) => (
  <Box sx={{ display: 'flex', alignItems: 'baseline', gap: 2, mb: 1 }}>
    <Typography component="h3" sx={{ fontSize: 15, fontWeight: 500 }}>
      {dayTitle(day.day)}
    </Typography>
    <Typography color="text.secondary" sx={{ fontSize: 13, ...tabular }}>
      {day.turns} tour{day.turns > 1 ? 's' : ''}
    </Typography>
    <Typography color="text.secondary" sx={{ fontSize: 13, ...tabular }}>
      {formatTokens(day.tokens)} tokens
    </Typography>
    <Typography color="text.secondary" sx={{ fontSize: 13, ...tabular }}>
      {formatEuros(day.costEur)}
    </Typography>
  </Box>
)

const HEADERS = ['Heure', 'Déclencheur', 'Actions', 'Autorisé par', 'Durée', 'Tokens', 'Coût', '']

/**
 * The activity journal (MAG-1086): one line per turn of Maggie — time, trigger, actions, what authorized it,
 * duration, tokens, cost — the totals of each day on top, a turn unfolding into its calls and its cost by model.
 * `focusTurn` unfolds that turn on arrival and brings it into view.
 */
export const ActivityJournal = ({ focusTurn }: { focusTurn?: string }) => {
  const notify = useNotify()
  const [activity, setActivity] = useState<Activity | null>(null)
  const [expanded, setExpanded] = useState<string | null>(focusTurn ?? null)
  const [relaunching, setRelaunching] = useState(false)

  const load = useCallback(async () => {
    try {
      const res = await agentFetch(`/activity?days=${JOURNAL_DAYS}`)
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      setActivity((await res.json()) as Activity)
    } catch {
      setActivity({ days: [], entries: [] })
      notify('Le journal n’a pas pu être chargé', { type: 'error' })
    }
  }, [notify])

  useEffect(() => {
    void load()
  }, [load])

  const relaunch = async () => {
    setRelaunching(true)
    try {
      const res = await agentFetch('/journal/planning', { method: 'POST' })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const run = (await res.json()) as { id: string }
      await load()
      setExpanded(run.id)
    } catch {
      notify('La planification a échoué : son erreur est au journal', { type: 'error' })
      await load()
    } finally {
      setRelaunching(false)
    }
  }

  if (activity === null) {
    return (
      <Box display="flex" justifyContent="center" py={2}>
        <CircularProgress size={24} />
      </Box>
    )
  }

  if (activity.entries.length === 0) {
    return (
      <Box>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          Rien au journal pour le moment.
        </Typography>
        <RelaunchButton relaunching={relaunching} onRelaunch={relaunch} />
      </Box>
    )
  }

  return (
    <Box>
      {activity.days.map((day) => (
        <Box key={day.day} component="section" aria-label={dayTitle(day.day)} sx={{ mb: 3 }}>
          <DayHeader day={day} />
          <Box sx={{ display: 'grid', gridTemplateColumns: COLUMNS, columnGap: 1, pb: 0.75, fontSize: 12, color: 'text.secondary' }}>
            {HEADERS.map((header, index) => (
              <span key={index}>{header}</span>
            ))}
          </Box>
          {activity.entries
            .filter((entry) => entry.day === day.day)
            .map((entry) => (
              <Row
                key={entry.id}
                entry={entry}
                open={expanded === entry.id}
                onToggle={() => setExpanded(expanded === entry.id ? null : entry.id)}
                relaunching={relaunching}
                onRelaunch={relaunch}
              />
            ))}
        </Box>
      ))}
    </Box>
  )
}
