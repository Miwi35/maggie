import { useEffect, useMemo, useState } from 'react'
import Box from '@mui/material/Box'
import type { EventInput } from '@fullcalendar/core'
import { dayRows } from './dayAgenda'
import { TripLine } from './TripLine'
import { hourOf, type Trip } from './trips'
import { alpha } from '@mui/material/styles'
import { untilLabel, type Period } from './periodsApi'

export type DayEntryInput = EventInput & { calendarId?: string }

interface DayAgendaProps {
  entries: DayEntryInput[]
  trips: Trip[]
  /** The name of the agenda an entry belongs to, drawn under its title. */
  agendaName: (entry: DayEntryInput) => string
  onOpen: (entry: DayEntryInput, anchor: HTMLElement) => void
  /** The periods covering the day, drawn as chips under the date (MAG-1072). */
  periods?: Period[]
  /** The agenda's colour of a period. */
  periodColor?: (period: Period) => string | undefined
  onOpenPeriod?: (period: Period) => void
}

/** The day as the « Admin-Trajets » mockup draws it: the entries by hour, the trips at their departure (MAG-858). */
export const DayAgenda = ({ entries, trips, agendaName, onOpen, periods = [], periodColor, onOpenPeriod }: DayAgendaProps) => {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 30_000)

    return () => clearInterval(timer)
  }, [])
  const rows = useMemo(() => dayRows(entries, trips, now), [entries, trips, now])

  const chips = periods.length > 0 && (
    <Box data-testid="day-period-chips" sx={{ display: 'flex', flexWrap: 'wrap', gap: 1, m: '6px 14px' }}>
      {periods.map((period, index) => {
        const color = periodColor?.(period)

        return (
          <Box
            key={`${period.id}-${index}`}
            component="button"
            type="button"
            data-testid="day-period-chip"
            data-period={period.name}
            onClick={() => onOpenPeriod?.(period)}
            sx={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 1,
              height: 28,
              px: 1.25,
              border: 0,
              borderRadius: '8px',
              cursor: 'pointer',
              font: 'inherit',
              fontSize: 13,
              color: 'text.primary',
              ...(color
                ? {
                    backgroundImage: `repeating-linear-gradient(135deg, ${alpha(color, 0.12)} 0 6px, transparent 6px 12px)`,
                    boxShadow: `inset 0 0 0 1px ${alpha(color, 0.45)}`,
                  }
                : { backgroundColor: 'action.hover' }),
            }}
          >
            <Box aria-hidden sx={{ width: 10, height: 10, borderRadius: 0.5, flexShrink: 0, backgroundColor: color ?? 'divider' }} />
            <Box component="span" sx={{ fontWeight: 600 }}>
              {period.name}
            </Box>
            <Box component="span" sx={{ color: 'text.secondary', whiteSpace: 'nowrap' }}>
              {untilLabel(period)}
            </Box>
          </Box>
        )
      })}
    </Box>
  )

  if (rows.length === 0) {
    return (
      <Box className="day-agenda" sx={{ color: 'text.secondary' }}>
        {chips}
        <Box sx={{ p: 3 }}>Rien de prévu ce jour.</Box>
      </Box>
    )
  }

  return (
    <Box className="day-agenda" sx={{ height: '100%', overflowY: 'auto', py: 1 }}>
      {chips}
      {rows.map((row) => {
        if (row.kind === 'trip') {
          return (
            <TripLine
              key={`trip-${row.trip.id}`}
              trip={row.trip}
              title={String(row.entry.title ?? '')}
              next={row.next}
              past={row.past}
              now={now}
            />
          )
        }
        const { entry } = row
        const classNames = Array.isArray(entry.classNames) ? entry.classNames : []
        const place = [(entry.extendedProps?.location as string | undefined) || '', agendaName(entry)].filter(Boolean).join(' · ')
        const emphasised = row.kind === 'event' && row.highlighted

        return (
          <Box
            key={String(entry.id)}
            className={['day-row', ...classNames].join(' ')}
            role="button"
            tabIndex={0}
            onClick={(event) => onOpen(entry, event.currentTarget)}
            onKeyDown={(event) => {
              if (event.key === 'Enter' || event.key === ' ') {
                event.preventDefault()
                onOpen(entry, event.currentTarget)
              }
            }}
            sx={{
              display: 'grid',
              gridTemplateColumns: '64px 4px 1fr',
              columnGap: '14px',
              alignItems: 'center',
              minHeight: 56,
              m: '6px 14px',
              borderRadius: '14px',
              cursor: 'pointer',
              opacity: row.past ? 0.6 : 1,
              '&:hover': { bgcolor: 'action.hover' },
              '&.event-tentative .day-row__title': { fontStyle: 'italic' },
            }}
          >
            <Box
              className="day-row__time"
              sx={{
                fontVariantNumeric: 'tabular-nums',
                fontWeight: emphasised ? 500 : 400,
                color: row.past ? 'text.secondary' : 'text.primary',
                textAlign: 'right',
              }}
            >
              {row.kind === 'allDay' ? 'Journée' : hourOf(row.at.toISOString())}
            </Box>
            <Box sx={{ width: 4, height: 30, borderRadius: '2px', bgcolor: String(entry.backgroundColor ?? 'primary.main') }} />
            <Box sx={{ minWidth: 0 }}>
              <Box className="day-row__title" sx={{ fontWeight: emphasised ? 500 : 400 }}>
                {entry.title}
              </Box>
              {place && <Box sx={{ fontSize: 13, color: 'text.secondary' }}>{place}</Box>}
            </Box>
          </Box>
        )
      })}
    </Box>
  )
}
