import Box from '@mui/material/Box'
import { alpha } from '@mui/material/styles'
import type { EventContentArg } from '@fullcalendar/core'

const isPeriod = (input: unknown) => (input as { extendedProps?: { periodId?: unknown } } | undefined)?.extendedProps?.periodId !== undefined

/** `eventOrder` of the month grid: the periods above the events of the day (MAG-1072). */
export const periodsFirst = (a: unknown, b: unknown): number => Number(isPeriod(b)) - Number(isPeriod(a))

/** The hatched bar of a period, in its agenda's colour as `WeekPeriodBands` draws it; `true` leaves an event to FullCalendar. */
export const renderPeriod = (arg: EventContentArg) => {
  if (!isPeriod(arg.event)) return true as unknown as undefined
  const color = arg.event.extendedProps.agendaColor as string | undefined

  return (
    <Box
      data-testid="month-period"
      data-period={arg.event.title}
      sx={{
        display: 'flex',
        alignItems: 'center',
        gap: 0.75,
        minWidth: 0,
        px: 0.75,
        borderRadius: 'inherit',
        color: 'text.primary',
        ...(color
          ? {
              backgroundImage: `repeating-linear-gradient(135deg, ${alpha(color, 0.12)} 0 6px, transparent 6px 12px)`,
              boxShadow: `inset 0 0 0 1px ${alpha(color, 0.45)}`,
            }
          : { backgroundColor: 'action.hover' }),
      }}
    >
      <Box aria-hidden sx={{ width: 8, height: 8, borderRadius: 0.5, flexShrink: 0, backgroundColor: color ?? 'divider' }} />
      <Box component="span" sx={{ fontWeight: 600, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
        {arg.event.title}
      </Box>
    </Box>
  )
}
