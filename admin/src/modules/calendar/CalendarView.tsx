import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useDataProvider, useNotify } from 'react-admin'
import { useSearchParams } from 'react-router-dom'
import { useTheme } from '@mui/material/styles'
import Box from '@mui/material/Box'
import { SOURCE_COLORS, TOKENS } from '../../design/tokens'
import { addDays, daysBetween, localDay, parseDay } from '../../dates'
import { useMercure } from '../../hooks/useMercure'
import { lazyPage } from '../../lazyPage'
import { ALL_LIVE_KINDS, useLiveRead, type LiveKind } from './calendarLive'
import { useUserPreferences } from '../../hooks/useUserPreferences'
import Button from '@mui/material/Button'
import ButtonGroup from '@mui/material/ButtonGroup'
import Checkbox from '@mui/material/Checkbox'
import ClickAwayListener from '@mui/material/ClickAwayListener'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Fab from '@mui/material/Fab'
import FormControlLabel from '@mui/material/FormControlLabel'
import Grow from '@mui/material/Grow'
import IconButton from '@mui/material/IconButton'
import ListItemIcon from '@mui/material/ListItemIcon'
import ListItemText from '@mui/material/ListItemText'
import MenuItem from '@mui/material/MenuItem'
import MenuList from '@mui/material/MenuList'
import Paper from '@mui/material/Paper'
import Popper from '@mui/material/Popper'
import Radio from '@mui/material/Radio'
import RadioGroup from '@mui/material/RadioGroup'
import Typography from '@mui/material/Typography'
import AddIcon from '@mui/icons-material/Add'
import ArrowDropDownIcon from '@mui/icons-material/ArrowDropDown'
import AutoAwesomeIcon from '@mui/icons-material/AutoAwesome'
import ChecklistIcon from '@mui/icons-material/Checklist'
import ChevronLeftIcon from '@mui/icons-material/ChevronLeft'
import ChevronRightIcon from '@mui/icons-material/ChevronRight'
import CloudUploadIcon from '@mui/icons-material/CloudUpload'
import DateRangeIcon from '@mui/icons-material/DateRange'
import DeleteIcon from '@mui/icons-material/Delete'
import EventIcon from '@mui/icons-material/Event'
import MoreVertIcon from '@mui/icons-material/MoreVert'
import RestaurantIcon from '@mui/icons-material/Restaurant'
import StarIcon from '@mui/icons-material/Star'
import StarBorderIcon from '@mui/icons-material/StarBorder'
import SyncIcon from '@mui/icons-material/Sync'
import CircularProgress from '@mui/material/CircularProgress'
import Menu from '@mui/material/Menu'
import TextField from '@mui/material/TextField'
import FullCalendar from '@fullcalendar/react'
import dayGridPlugin from '@fullcalendar/daygrid'
import timeGridPlugin from '@fullcalendar/timegrid'
import interactionPlugin from '@fullcalendar/interaction'
import type { EventClickArg, EventDropArg } from '@fullcalendar/core'
import type { EventResizeDoneArg } from '@fullcalendar/interaction'
import frLocale from '@fullcalendar/core/locales/fr'
import type { DatesSetArg, EventInput } from '@fullcalendar/core'
import { DayAgenda, type DayEntryInput } from './DayAgenda'
import { entriesOfDay } from './dayAgenda'
import type { Trip } from './trips'
import { EventCreateDialog } from './EventCreateDialog'
import { TaskFormDialog, type TaskData } from './TaskFormDialog'
import { EventDetailPopover } from './EventDetailPopover'
import { REVIEW_ACTIVITY, eventTitle } from '../finance/reviewActivity'
import { WeekPeriodBands } from './WeekPeriodBands'
import { monthPeriodEvents, PERIOD_EVENT_PREFIX } from './monthPeriodEvents'
import { periodsFirst, renderPeriod } from './MonthPeriodBar'
import { readCalendarVisibility, writeCalendarVisibility, type CalendarVisibility } from './calendarVisibility'
import { fetchPeriods, PERIODS_PATH, PERIODS_TOPICS, periodDays, periodIri } from './periodsApi'
import type { Period } from './periodsApi'
import { EventEditDialog } from './EventEditDialog'
import type { EditableEvent, EventEditValues } from './EventEditDialog'
import { statusClassNames, toEventStatus } from './eventStatus'
import type { EventStatus } from './eventStatus'
import type { EventReminders } from './ReminderPicker'
import type { PopoverEvent } from './EventDetailPopover'
import { getCalendarThemeSx, getEventTextColor } from './calendarTheme'
import { addUntilToRrule, expandRrule, expandRruleDays } from './recurrenceUtils'
import { PROACTION_COLOR } from './proaction'
import { PORTRAIT_MARGIN, PORTRAIT_SIZE } from '../../components/maggie/MaggiePortrait'

const apiUrl = import.meta.env.VITE_API_URL || 'http://localhost/api'

function authFetch(path: string, options: RequestInit = {}) {
  const token = localStorage.getItem('token')
  return fetch(`${apiUrl}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers,
    },
  })
}

// react-admin's Hydra provider puts the IRI in `record.id` (`/api/events/01M3…`)
const bareId = (id: string) => id.split('/').pop() ?? id
const eventIri = (id: string) => (id.startsWith('/') ? id : `/api/events/${id}`)
const mealIri = (id: string) => (id.startsWith('/') ? id : `/api/meals/${id}`)

const PROACTION_LINE = '__proactions__'
const PROACTION_PREFIX = 'proaction-'
/** The ULID, from the bare id or the IRI the Hydra provider puts in `record.id`. */
const proactionUlid = (id: string) => bareId(id.startsWith(PROACTION_PREFIX) ? id.slice(PROACTION_PREFIX.length) : id)
/** A mark in front of the label once the run is over: done, or failed. */
const PROACTION_MARKS: Record<string, string> = { completed: '\u2713 ', failed: '\u26A0 ' }

const MEAL_COLOR = SOURCE_COLORS.meals
/** The tasks' own line, until the « Tâches » agenda exists (MAG-820); same for `__meals__` and the Maggie line. */
const TASKS_LINE = '__tasks__'
const MEALS_LINE = '__meals__'
const TASKS_FALLBACK_COLOR = TOKENS.module.taches.dark
const DEFAULT_TASK_MINUTES = 30

/** A local `YYYY-MM-DDTHH:mm:ss` moved by some minutes: FullCalendar reads it in the calendar's zone. */
const localDateTime = (date: Date) => {
  const pad = (n: number) => String(n).padStart(2, '0')

  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}:00`
}
const MEAL_SLOT_LABELS: Record<string, string> = { lunch: 'Déj', dinner: 'Dîner' }
const mealTitle = (m: CalendarMeal) => {
  const label = MEAL_SLOT_LABELS[m.slot] || m.slot
  // An IRI has no name to show: the summary, titled after the recipes, stands in.
  const names = (m.recipes ?? []).flatMap((r) => ('object' === typeof r && r.name ? [r.name] : []))
  const recipeName = names.length ? names.join(', ') : m.summary
  return `${label}: ${recipeName}`
}

/**
 * A module's own view of the calendar (MAG-354): only what the module files in its
 * internal agenda, in the module's menu. The general calendar shows the same items
 * through one line of its filters, so the two never list the module twice.
 */
export interface ModuleCalendar {
  label: string
  color: string
}

export const MODULE_CALENDARS: Record<string, ModuleCalendar> = {
  cookbook: { label: 'Repas', color: MEAL_COLOR },
}

/** A planned training session, filed in the « Santé » module agenda (MAG-777). */
export const SPORT_ACTIVITY = 'sport'

/**
 * The agendas the API keeps out of the list but whose events it serves: the review's
 * appointment sits in the « Finance » module agenda (MAG-456), drawn in the accounts' mint;
 * a planned session in the « Santé » one (MAG-777), in the sport hue.
 */
const ACTIVITY_AGENDAS: Record<string, { name: string; color: string }> = {
  [REVIEW_ACTIVITY]: { name: 'Finance', color: TOKENS.module.comptes.dark },
  [SPORT_ACTIVITY]: { name: 'Santé', color: TOKENS.module.sport.dark },
}

const activityAgenda = (activity: string | null | undefined) => (activity ? ACTIVITY_AGENDAS[activity] : undefined)

interface GoogleCalendar {
  id: string
  /** The name the agenda will carry — "Défaut" for the primary calendar (MAG-148). */
  name: string
  summary: string
  description?: string
  primary: boolean
  backgroundColor?: string
}

const CALENDAR_TOPICS = ['/api/events/{id}', '/api/tasks/{id}', '/api/meals/{id}', '/api/proactions/{id}', '/api/trips/{id}']
/** A trip is read for one day at a time: the day view's range is a day, give or take the clock change. */
const DAY_RANGE_MS = 25 * 3600 * 1000
const SIDEBAR_WIDTH = 230
const DAY_LABELS = ['L', 'M', 'M', 'J', 'V', 'S', 'D']

type CalendarView = 'dayGridMonth' | 'timeGridWeek' | 'timeGridDay' | 'timeGrid' | 'dayGrid'

const PREFERRED_VIEWS: Record<string, CalendarView> = {
  month: 'dayGridMonth',
  week: 'timeGridWeek',
  day: 'timeGridDay',
}

const VIEW_BUTTONS: { label: string; view: CalendarView }[] = [
  { label: 'Mois', view: 'dayGridMonth' },
  { label: 'Semaine', view: 'timeGridWeek' },
  { label: 'Jour', view: 'timeGridDay' },
]

// Loaded when a period is opened: the dialog is the week's only need of react-admin's mutations.
const PeriodDialog = lazyPage(() => import('./PeriodDialog'), 'PeriodDialog')

interface CalendarEvent {
  id: string
  summary: string
  description?: string
  location?: string
  /** An instant on a timed event; null on an all-day one (MAG-382). */
  startAt: string | null
  endAt: string | null
  /** `YYYY-MM-DD` on an all-day event, the end excluded as in Google; null on a timed one. */
  startDate?: string | null
  endDate?: string | null
  allDay: boolean
  agenda: string
  timeZone?: string
  rrule?: string
  recurringEvent?: string
  originalStartAt?: string
  status?: string
  reminders?: EventReminders | null
  /** The activity the event opens (`finance-review`, MAG-456). */
  activity?: string | null
}

/** `dueDate` is a day, `YYYY-MM-DD`: FullCalendar draws it on that day as is (MAG-404). */
type CalendarTask = TaskData

interface CalendarMeal {
  id: string
  /** The day, `YYYY-MM-DD`. A meal has no time (MAG-251). */
  date: string
  slot: string
  summary: string
  /** Objects when the API embeds them, IRIs (strings) when it does not. */
  recipes: ({ id: string; name: string } | string)[] | null
}

/** One run of Maggie, served by `/api/proactions` and filed in her « Maggie » agenda (MAG-328). */
interface CalendarProaction {
  id: string
  summary: string
  startAt: string
  endAt: string
  prompt: string
  executionStatus: string
  response: string | null
  error: string | null
  /** A series carries `rrule`; an instance names its series and the occurrence it replaces (MAG-974). */
  rrule?: string | null
  recurringEvent?: string | null
  originalStartAt?: string | null
  status?: string
  timeZone?: string
  agenda?: string
}

type RecurrenceAction = 'this' | 'thisAndFollowing' | 'all'

interface RecurrenceConfirm {
  type: 'update' | 'delete'
  eventId: string
  masterEventId: string
  occurrenceStart: string
  calendarIri: string
  summary: string
  rrule: string
  allDay: boolean
  timeZone: string
  /** A series of Maggie's proactions: only « this one » and « all » exist. */
  isProaction?: boolean
  // For updates only:
  newStart?: string
  newEnd?: string
  newAllDay?: boolean
  // Set when the change comes from the edit dialog (a drag changes times only)
  edit?: {
    summary: string
    description: string | null
    location: string | null
    reminders: EventReminders | null
    status: EventStatus
    agenda: string
  }
}

interface EditingEvent {
  eventId: string
  masterEventId: string
  occurrenceStart: string
  calendarIri: string
  rrule: string
  recurring: boolean
  event: EditableEvent
}

interface CalendarData {
  id: string
  name: string
  color: string | null
  default: boolean
  googleCalendarId?: string
  /** Set on the agenda a module keeps for itself: it has its own line and its own view. */
  module?: string | null
}

// ---------------------------------------------------------------------------
// All-day events are pairs of dates (MAG-382)
// ---------------------------------------------------------------------------

/**
 * Start and end date of an all-day event, the end excluded as the API and Google
 * store it (MAG-382). Nothing in this file shows the last day: the card and the
 * dialogs do, through `lastDayOf`/`endDateOf`.
 */
const eventDays = (e: CalendarEvent): { start: string; end: string } => {
  const start = e.startDate ?? (e.startAt ?? '').slice(0, 10)
  return { start, end: e.endDate ?? addDays(start, 1) }
}

/** The event as FullCalendar wants it. Its all-day end is exclusive, like ours: passed as it is. */
const toFullCalendarTiming = (e: CalendarEvent): Pick<EventInput, 'start' | 'end' | 'allDay'> => {
  if (!e.allDay) return { start: e.startAt ?? undefined, end: e.endAt ?? undefined, allDay: false }
  const { start, end } = eventDays(e)
  return { start, end, allDay: true }
}

/**
 * Start and end of a FullCalendar event: dates, the end excluded, when all-day —
 * FullCalendar's own convention, so taken as it is — and instants otherwise.
 */
const fromFullCalendar = (
  start: Date | null,
  end: Date | null,
  allDay: boolean,
): { start: string; end: string } => {
  if (allDay) {
    const first = start ? localDay(start) : ''
    return { start: first, end: end ? localDay(end) : first && addDays(first, 1) }
  }
  const startIso = start?.toISOString() || ''
  return { start: startIso, end: end?.toISOString() || startIso }
}

/** An occurrence of an all-day series is keyed by its date at midnight UTC — a key, not a time. */
const occurrenceKey = (occurrenceStart: string): string =>
  occurrenceStart.length === 10 ? `${occurrenceStart}T00:00:00+00:00` : occurrenceStart

/** The local day an occurrence falls on, for the UNTIL that ends a series before it. */
const occurrenceDay = (occurrenceStart: string): Date =>
  occurrenceStart.length === 10 ? parseDay(occurrenceStart) : new Date(occurrenceStart)

/**
 * The timing fields of a write. All-day: dates only; timed: instants only. A PATCH
 * also nulls the other pair, or switching kinds is refused (MAG-382).
 */
const timingFields = (allDay: boolean, start: string, end: string, patch: boolean) =>
  allDay
    ? {
        allDay: true,
        startDate: start.slice(0, 10),
        // Exclusive: an end missing, or not after the start, is the day after the start.
        endDate: end && end.slice(0, 10) > start.slice(0, 10) ? end.slice(0, 10) : addDays(start.slice(0, 10), 1),
        ...(patch ? { startAt: null, endAt: null } : {}),
      }
    : {
        allDay: false,
        startAt: start,
        endAt: end || start,
        ...(patch ? { startDate: null, endDate: null } : {}),
      }

// ---------------------------------------------------------------------------
// Mini Calendar
// ---------------------------------------------------------------------------
const toDateKey = (d: Date) => `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`

/** Snap a date back to Monday of its week. */
const toMonday = (d: Date): Date => {
  const day = d.getDay()
  const off = day === 0 ? 6 : day - 1
  return new Date(d.getFullYear(), d.getMonth(), d.getDate() - off)
}

/** Snap a date forward to the next Monday (exclusive week end). */
const toNextMonday = (d: Date): Date => {
  const day = d.getDay()
  const off = day === 0 ? 1 : day === 1 ? 7 : 8 - day
  return new Date(d.getFullYear(), d.getMonth(), d.getDate() + off)
}

/**
 * Given a raw drag range (both inclusive), return the effective selection.
 * - 1-7 days: exact days, end is exclusive (+1 day)
 * - >7 days: snap to full weeks (Monday boundaries)
 */
const snapRange = (a: Date, b: Date): { start: Date; end: Date } => {
  const s = a <= b ? a : b
  const e = a <= b ? b : a
  const days = Math.round((e.getTime() - s.getTime()) / 86_400_000) + 1
  if (days <= 7) {
    return { start: s, end: new Date(e.getFullYear(), e.getMonth(), e.getDate() + 1) }
  }
  return { start: toMonday(s), end: toNextMonday(e) }
}

const MiniCalendar = ({
  viewDate,
  activeStart,
  activeEnd,
  onRangeSelect,
  onMonthChange,
}: {
  viewDate: Date
  activeStart: Date | null
  activeEnd: Date | null
  onRangeSelect: (start: Date, end: Date) => void
  onMonthChange: (date: Date) => void
}) => {
  const year = viewDate.getFullYear()
  const month = viewDate.getMonth()

  const firstOfMonth = new Date(year, month, 1)
  const dow = firstOfMonth.getDay()
  const mondayOffset = dow === 0 ? 6 : dow - 1
  const gridStart = new Date(year, month, 1 - mondayOffset)

  const days: Date[] = []
  for (let i = 0; i < 42; i++) {
    days.push(new Date(gridStart.getFullYear(), gridStart.getMonth(), gridStart.getDate() + i))
  }

  const today = new Date()

  // --- Drag selection state ---
  const [dragStart, setDragStart] = useState<Date | null>(null)
  const [dragEnd, setDragEnd] = useState<Date | null>(null)
  const dragging = useRef(false)

  const handleMouseDown = useCallback((d: Date) => {
    dragging.current = true
    setDragStart(d)
    setDragEnd(d)
  }, [])

  const handleMouseEnter = useCallback((d: Date) => {
    if (dragging.current) setDragEnd(d)
  }, [])

  const handleMouseUp = useCallback(() => {
    if (!dragging.current || !dragStart || !dragEnd) {
      dragging.current = false
      return
    }
    dragging.current = false
    const { start, end } = snapRange(dragStart, dragEnd)
    onRangeSelect(start, end)
    setDragStart(null)
    setDragEnd(null)
  }, [dragStart, dragEnd, onRangeSelect])

  // Cancel drag if mouse leaves the grid
  const handleMouseLeave = useCallback(() => {
    if (dragging.current) {
      dragging.current = false
      setDragStart(null)
      setDragEnd(null)
    }
  }, [])

  // Compute highlight range: use snapped drag preview if dragging, otherwise the main view's active range
  const { highlightStart, highlightEnd } = useMemo(() => {
    if (dragStart && dragEnd) {
      const snapped = snapRange(dragStart, dragEnd)
      return { highlightStart: snapped.start, highlightEnd: snapped.end }
    }
    const hs = activeStart ? new Date(activeStart.getFullYear(), activeStart.getMonth(), activeStart.getDate()) : null
    const he = activeEnd ? new Date(activeEnd.getFullYear(), activeEnd.getMonth(), activeEnd.getDate()) : null
    return { highlightStart: hs, highlightEnd: he }
  }, [dragStart, dragEnd, activeStart, activeEnd])

  const isInRange = useCallback(
    (d: Date): boolean => {
      if (!highlightStart || !highlightEnd) return false
      const t = new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime()
      return t >= highlightStart.getTime() && t < highlightEnd.getTime()
    },
    [highlightStart, highlightEnd],
  )

  return (
    <Box>
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 0.5, px: 0.5 }}>
        <Typography variant="body2" fontWeight={500} sx={{ textTransform: 'capitalize' }}>
          {viewDate.toLocaleDateString('fr-FR', { month: 'long', year: 'numeric' })}
        </Typography>
        <Box>
          <IconButton size="small" onClick={() => onMonthChange(new Date(year, month - 1, 1))}>
            <ChevronLeftIcon sx={{ fontSize: 16 }} />
          </IconButton>
          <IconButton size="small" onClick={() => onMonthChange(new Date(year, month + 1, 1))}>
            <ChevronRightIcon sx={{ fontSize: 16 }} />
          </IconButton>
        </Box>
      </Box>
      <Box
        sx={{ display: 'grid', gridTemplateColumns: 'repeat(7, 1fr)', textAlign: 'center', userSelect: 'none' }}
        onMouseLeave={handleMouseLeave}
        onMouseUp={handleMouseUp}
      >
        {DAY_LABELS.map((d, i) => (
          <Typography key={i} variant="caption" color="text.secondary" sx={{ py: 0.25, fontSize: '0.65rem' }}>
            {d}
          </Typography>
        ))}
        {days.map((d, idx) => {
          const isToday = d.toDateString() === today.toDateString()
          const isCurMonth = d.getMonth() === month
          const active = isInRange(d)
          const col = idx % 7
          const prevActive = active && (col === 0 || (idx > 0 && isInRange(days[idx - 1])))
          const nextActive = active && (col === 6 || (idx < days.length - 1 && isInRange(days[idx + 1])))
          const roundL = active && !prevActive
          const roundR = active && !nextActive
          return (
            <Box
              key={toDateKey(d)}
              onMouseDown={(e) => { e.preventDefault(); handleMouseDown(d) }}
              onMouseEnter={() => handleMouseEnter(d)}
              sx={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                height: 26,
                cursor: 'pointer',
                bgcolor: active ? 'action.selected' : 'transparent',
                borderTopLeftRadius: roundL ? 13 : 0,
                borderBottomLeftRadius: roundL ? 13 : 0,
                borderTopRightRadius: roundR ? 13 : 0,
                borderBottomRightRadius: roundR ? 13 : 0,
              }}
            >
              <Box
                sx={{
                  width: 26,
                  height: 26,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  borderRadius: '50%',
                  fontSize: '0.7rem',
                  fontWeight: isToday ? 600 : 400,
                  color: isToday ? '#fff' : isCurMonth ? 'text.primary' : 'text.disabled',
                  bgcolor: isToday ? 'primary.main' : 'transparent',
                  '&:hover': { bgcolor: isToday ? 'primary.dark' : active ? undefined : 'action.hover' },
                }}
              >
                {d.getDate()}
              </Box>
            </Box>
          )
        })}
      </Box>
    </Box>
  )
}

// ---------------------------------------------------------------------------
// Toolbar title helper
// ---------------------------------------------------------------------------
const formatDateRange = (start: Date, end: Date): string => {
  // end is exclusive, show up to the day before
  const last = new Date(end)
  last.setDate(last.getDate() - 1)
  if (start.toDateString() === last.toDateString()) {
    return start.toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })
  }
  const startDay = start.getDate()
  const endDay = last.getDate()
  const endMonth = last.toLocaleDateString('fr-FR', { month: 'short', year: 'numeric' })
  if (start.getMonth() === last.getMonth() && start.getFullYear() === last.getFullYear()) {
    return `${startDay} – ${endDay} ${endMonth}`
  }
  const startMonth = start.toLocaleDateString('fr-FR', { month: 'short' })
  return `${startDay} ${startMonth} – ${endDay} ${endMonth}`
}

interface OpenableEvent {
  id: string
  title: string
  allDay: boolean
  start: Date | null
  end: Date | null
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  extendedProps: Record<string, any>
}

const getToolbarTitle = (view: CalendarView, range: { start: Date; end: Date } | null): string => {
  if (!range) return ''
  if (view === 'dayGridMonth') {
    return range.start.toLocaleDateString('fr-FR', { month: 'long', year: 'numeric' })
  }
  if (view === 'timeGridDay') {
    const day = range.start.toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long' })

    return day.charAt(0).toUpperCase() + day.slice(1)
  }
  return formatDateRange(range.start, range.end)
}

// ---------------------------------------------------------------------------
// Agenda View
// ---------------------------------------------------------------------------
export const CalendarView = ({ moduleKey }: { moduleKey?: keyof typeof MODULE_CALENDARS } = {}) => {
  const moduleCalendar = moduleKey ? MODULE_CALENDARS[moduleKey] : undefined
  const theme = useTheme()
  const dataProvider = useDataProvider()
  const notify = useNotify()
  const [searchParams, setSearchParams] = useSearchParams()
  const calendarRef = useRef<FullCalendar>(null)
  const calendarBoxRef = useRef<HTMLDivElement>(null)
  const dateRangeRef = useRef<{ start: string; end: string } | null>(null)
  const fetchSeqRef = useRef<Record<LiveKind, number>>({ events: 0, tasks: 0, meals: 0, proactions: 0, trips: 0 })
  const appliedRef = useRef<Partial<Record<LiveKind | 'agendas', string>>>({})
  const seriesRef = useRef<{ id: string }[]>([])
  const proactionSeriesRef = useRef<{ id: string }[]>([])
  const lastMouseYRef = useRef(0)
  const selectFiredRef = useRef(false)
  const lastSelectionRef = useRef<{ start: Date; end: Date } | null>(null)

  const [rawEvents, setRawEvents] = useState<CalendarEvent[]>([])
  const [rawTasks, setRawTasks] = useState<CalendarTask[]>([])
  const [rawMeals, setRawMeals] = useState<CalendarMeal[]>([])
  const [rawProactions, setRawProactions] = useState<CalendarProaction[]>([])
  const [rawTrips, setRawTrips] = useState<Trip[]>([])
  const [calendars, setCalendars] = useState<CalendarData[]>([])
  const [rawPeriods, setRawPeriods] = useState<Period[]>([])
  const [periodDialog, setPeriodDialog] = useState<{ open: boolean; period: Period | null }>({ open: false, period: null })
  const periodsSeqRef = useRef(0)
  const periodsAppliedRef = useRef('')
  // The agendas the modules keep: a line each in the filter, whatever the module (MAG-820).
  const [moduleAgendas, setModuleAgendas] = useState<CalendarData[]>([])
  const moduleIdsRef = useRef<string[]>([])
  const storedVisibilityRef = useRef<CalendarVisibility | null | undefined>(undefined)
  if (storedVisibilityRef.current === undefined) storedVisibilityRef.current = readCalendarVisibility()
  const hiddenIds = useMemo(() => new Set(storedVisibilityRef.current?.hidden ?? []), [])
  const notHidden = useCallback((ids: string[]) => ids.filter((id) => !hiddenIds.has(bareId(id))), [hiddenIds])
  const visibilityTouchedRef = useRef(false)
  const [enabledCalendars, setEnabledCalendars] = useState<Set<string> | null>(null)
  const [showPeriods, setShowPeriods] = useState(storedVisibilityRef.current?.showPeriods ?? true)
  const [miniCalDate, setMiniCalDate] = useState(new Date())
  const [currentView, setCurrentView] = useState<CalendarView>('dayGridMonth')
  const [activeRange, setActiveRange] = useState<{ start: Date; end: Date } | null>(null)
  const [axisWidth, setAxisWidth] = useState(52)
  const [dialogOpen, setDialogOpen] = useState(false)
  const [dialogStart, setDialogStart] = useState<Date | undefined>()
  const [dialogEnd, setDialogEnd] = useState<Date | undefined>()
  const [dialogAllDay, setDialogAllDay] = useState(false)
  const [taskDialogOpen, setTaskDialogOpen] = useState(false)
  const [editingTask, setEditingTask] = useState<CalendarTask | null>(null)
  const [editingEvent, setEditingEvent] = useState<EditingEvent | null>(null)
  const [createMenuOpen, setCreateMenuOpen] = useState(false)
  const createMenuAnchorRef = useRef<HTMLDivElement>(null)

  // Popover state
  const [popoverEvent, setPopoverEvent] = useState<PopoverEvent | null>(null)
  const [popoverAnchorEl, setPopoverAnchorEl] = useState<HTMLElement | null>(null)

  // Recurrence confirmation dialog state
  const [recurrenceConfirm, setRecurrenceConfirm] = useState<RecurrenceConfirm | null>(null)
  const [recurrenceAction, setRecurrenceAction] = useState<RecurrenceAction>('this')

  // Agenda sidebar state
  const [agendaMenuAnchor, setAgendaMenuAnchor] = useState<HTMLElement | null>(null)
  const [agendaMenuTarget, setAgendaMenuTarget] = useState<CalendarData | null>(null)
  const [deleteDialogAgenda, setDeleteDialogAgenda] = useState<CalendarData | null>(null)
  const [addMenuAnchor, setAddMenuAnchor] = useState<HTMLElement | null>(null)
  const [createAgendaDialogOpen, setCreateAgendaDialogOpen] = useState(false)
  const [newAgendaName, setNewAgendaName] = useState('')
  const [newAgendaColor, setNewAgendaColor] = useState('#1976d2')
  const [importDialogOpen, setImportDialogOpen] = useState(false)
  const [googleCalendars, setGoogleCalendars] = useState<GoogleCalendar[]>([])
  const [importLoading, setImportLoading] = useState(false)
  const [exportLoading, setExportLoading] = useState(false)
  const [deleteLoading, setDeleteLoading] = useState(false)
  const [createAgendaLoading, setCreateAgendaLoading] = useState(false)

  // --- Fetch calendars ---
  const knownCalendarIds = useRef(new Set<string>())
  const loadCalendars = useCallback(() => {
    // A module view lists no agenda: its items are all the module's own.
    if (moduleCalendar) return Promise.resolve(false)
    dataProvider
      .getList('agendas', {
        pagination: { page: 1, perPage: 50 },
        sort: { field: 'name', order: 'ASC' },
        filter: { 'exists[module]': true },
      })
      .then(({ data }) => {
        const modules = (data as unknown as CalendarData[]).filter((c) => c.module)
        moduleIdsRef.current = modules.map((c) => c.id)
        setModuleAgendas(modules)
        const fresh = modules.filter((c) => !knownCalendarIds.current.has(c.id))
        for (const c of fresh) knownCalendarIds.current.add(c.id)
        setEnabledCalendars((prev) => (prev === null || 0 === fresh.length ? prev : new Set([...prev, ...notHidden(fresh.map((c) => c.id))])))
      })
      .catch((error) => console.error(error))

    return dataProvider
      .getList('agendas', {
        pagination: { page: 1, perPage: 50 },
        sort: { field: 'name', order: 'ASC' },
        filter: {},
      })
      .then(({ data }) => {
        // The API leaves the module agendas out; this keeps a stale answer from listing one twice.
        const cals = (data as unknown as CalendarData[]).filter((c) => !c.module)
        const json = JSON.stringify(cals)
        const changed = json !== appliedRef.current.agendas
        appliedRef.current.agendas = json
        setCalendars(cals)
        const known = knownCalendarIds.current
        const fresh = cals.filter((c) => !known.has(c.id))
        for (const c of fresh) known.add(c.id)
        setEnabledCalendars((prev) => {
          if (prev === null) return new Set(notHidden([...cals.map((c) => c.id), ...moduleIdsRef.current, TASKS_LINE, MEALS_LINE, PROACTION_LINE]))
          // Keep existing toggles (a hidden agenda stays hidden), show the agendas never seen before
          const next = new Set(prev)
          for (const id of notHidden(fresh.map((c) => c.id))) next.add(id)
          return next
        })

        return changed
      })
      .catch((error) => {
        console.error(error)

        return false
      })
  }, [dataProvider, moduleCalendar, notHidden])

  useEffect(() => { loadCalendars() }, [loadCalendars])

  // --- Saved preferences: the view the grid opens on and the agendas it shows ---
  const { preferences } = useUserPreferences()
  const preferencesApplied = useRef({ view: false, agendas: false })

  useEffect(() => {
    const view = preferences ? PREFERRED_VIEWS[preferences.defaultCalendarView] : undefined
    if (!view || preferencesApplied.current.view) return
    preferencesApplied.current.view = true
    calendarRef.current?.getApi().changeView(view)
  }, [preferences])

  useEffect(() => {
    const saved = preferences?.enabledAgendaIds
    if (storedVisibilityRef.current || !Array.isArray(saved) || 0 === saved.length || 0 === calendars.length || preferencesApplied.current.agendas) return
    preferencesApplied.current.agendas = true
    const savedIds = new Set(saved.map(bareId))
    const shown = calendars.filter((c) => savedIds.has(bareId(c.id)))
    // Every saved agenda deleted since: an empty screen would look broken, not filtered.
    if (0 === shown.length) return
    setEnabledCalendars(new Set([...shown.map((c) => c.id), ...moduleIdsRef.current, TASKS_LINE, MEALS_LINE, PROACTION_LINE]))
  }, [preferences, calendars])

  // --- Agenda sidebar handlers ---
  const handleAgendaMenuOpen = useCallback((e: React.MouseEvent<HTMLElement>, cal: CalendarData) => {
    e.stopPropagation()
    setAgendaMenuAnchor(e.currentTarget)
    setAgendaMenuTarget(cal)
  }, [])

  const handleAgendaMenuClose = useCallback(() => {
    setAgendaMenuAnchor(null)
    setAgendaMenuTarget(null)
  }, [])

  const handleExportToGoogle = useCallback(async () => {
    if (!agendaMenuTarget) return
    handleAgendaMenuClose()
    setExportLoading(true)
    try {
      const res = await authFetch('/calendar/google/export', {
        method: 'POST',
        body: JSON.stringify({ agendaId: bareId(agendaMenuTarget.id) }),
      })
      if (res.ok) {
        notify('Agenda exporté vers Google Calendar', { type: 'success' })
        loadCalendars()
      } else {
        const data = await res.json()
        notify(data.error || "Erreur lors de l'export", { type: 'error' })
      }
    } catch {
      notify('Erreur réseau', { type: 'error' })
    } finally {
      setExportLoading(false)
    }
  }, [agendaMenuTarget, handleAgendaMenuClose, notify, loadCalendars])

  const handleSetDefaultAgenda = useCallback(async () => {
    if (!agendaMenuTarget) return
    const target = agendaMenuTarget
    handleAgendaMenuClose()
    try {
      await dataProvider.update('agendas', {
        id: target.id,
        data: { isDefault: true },
        previousData: { id: target.id },
      })
      notify(`« ${target.name} » est maintenant l'agenda par défaut`, { type: 'success' })
      loadCalendars()
    } catch (error) {
      notify(`Erreur: ${(error as Error).message}`, { type: 'error' })
    }
  }, [agendaMenuTarget, handleAgendaMenuClose, dataProvider, notify, loadCalendars])

  const handleCreateAgenda = useCallback(async () => {
    if (!newAgendaName.trim()) return
    setCreateAgendaLoading(true)
    try {
      await dataProvider.create('agendas', {
        data: { name: newAgendaName.trim(), color: newAgendaColor },
      })
      notify('Agenda créé', { type: 'success' })
      setCreateAgendaDialogOpen(false)
      setNewAgendaName('')
      setNewAgendaColor('#1976d2')
      loadCalendars()
    } catch (error) {
      notify(`Erreur: ${(error as Error).message}`, { type: 'error' })
    } finally {
      setCreateAgendaLoading(false)
    }
  }, [newAgendaName, newAgendaColor, dataProvider, notify, loadCalendars])

  const handleOpenImportDialog = useCallback(async () => {
    setAddMenuAnchor(null)
    setImportDialogOpen(true)
    setImportLoading(true)
    try {
      const res = await authFetch('/calendar/google/calendars')
      if (res.ok) {
        setGoogleCalendars(await res.json())
      } else {
        notify('Impossible de charger les calendriers Google', { type: 'error' })
      }
    } catch {
      notify('Erreur réseau', { type: 'error' })
    } finally {
      setImportLoading(false)
    }
  }, [notify])

  const handleImportCalendar = useCallback(async (googleCalendarId: string) => {
    setImportLoading(true)
    try {
      const res = await authFetch('/calendar/google/import', {
        method: 'POST',
        body: JSON.stringify({ googleCalendarId }),
      })
      if (res.ok) {
        notify('Calendrier importé avec succès', { type: 'success' })
        setImportDialogOpen(false)
        loadCalendars()
      } else {
        const data = await res.json()
        notify(data.error || "Erreur lors de l'import", { type: 'error' })
      }
    } catch {
      notify('Erreur réseau', { type: 'error' })
    } finally {
      setImportLoading(false)
    }
  }, [notify, loadCalendars])

  // --- Calendar maps ---
  const calendarColorMap = useMemo(() => {
    const map = new Map<string, string>()
    ;[...calendars, ...moduleAgendas].forEach((cal) => {
      map.set(cal.id, cal.color || theme.palette.primary.main)
    })
    return map
  }, [calendars, moduleAgendas, theme.palette.primary.main])

  const calendarNameMap = useMemo(() => {
    const map = new Map<string, string>()
    ;[...calendars, ...moduleAgendas].forEach((cal) => {
      map.set(cal.id, cal.name)
    })
    return map
  }, [calendars, moduleAgendas])

  // The three layers the client draws itself take their agenda's id, name and colour; before it exists, their own.
  const layers = useMemo(() => {
    const of = (module: string, fallback: CalendarData): CalendarData => moduleAgendas.find((a) => a.module === module) ?? fallback
    return {
      agent: of('agent', { id: PROACTION_LINE, name: 'Maggie', color: PROACTION_COLOR, default: false, module: 'agent' }),
      cookbook: of('cookbook', { id: MEALS_LINE, name: 'Repas', color: MEAL_COLOR, default: false, module: 'cookbook' }),
      tasks: of('tasks', { id: TASKS_LINE, name: 'Tâches', color: TASKS_FALLBACK_COLOR, default: false, module: 'tasks' }),
    }
  }, [moduleAgendas])
  const filterLines = useMemo(
    () => [
      layers.agent,
      layers.cookbook,
      layers.tasks,
      ...moduleAgendas.filter((a) => !['agent', 'cookbook', 'tasks'].includes(a.module ?? '')),
    ],
    [layers, moduleAgendas],
  )

  // --- Fetch events + tasks ---
  // `kinds` narrows the read to what a live update touched. Answers come back in any
  // order: only the newest request of a kind may fill it, or a slow reply for a range
  // already left takes the task out from under the pencil. Resolves `true` when a kind
  // now holds something other than what it held. A `retry` of the events asks only for
  // the range: the series that started before it keep what the first read brought.
  const fetchKinds = useCallback(
    (kinds: LiveKind[], start: string, end: string, retry = false): Promise<boolean> => {
      const nothing = Promise.resolve({ data: [], total: 0 })
      const day = { after: localDay(new Date(start)), before: localDay(new Date(end)) }
      const list = (resource: string, field: string, filter: Record<string, unknown>) =>
        dataProvider.getList(resource, {
          pagination: { page: 1, perPage: 200 },
          sort: { field, order: 'ASC' },
          filter,
        })

      const loaders: Record<LiveKind, () => Promise<unknown[]>> = {
        // What meets the range, a multi-day event that started before it included, and the
        // series that started before it (their occurrences are expanded here).
        events: () =>
          moduleCalendar
            ? nothing.then((r) => r.data)
            : Promise.all([
                list('events', 'startAt', { 'startAt[before]': end, 'endAt[after]': start }),
                retry
                  ? Promise.resolve({ data: seriesRef.current })
                  : list('events', 'startAt', { 'exists[rrule]': true, 'startAt[strictly_before]': start }),
              ]).then(([range, series]) => {
                seriesRef.current = series.data
                const seen = new Set<string>()

                return [...range.data, ...series.data].filter((e) => !seen.has(e.id) && seen.add(e.id))
              }),
        // By day, like meals, and by the scheduled day, not the deadline: the Agenda is where the task is done (MAG-820).
        tasks: () =>
          moduleCalendar
            ? nothing.then((r) => r.data)
            : list('tasks', 'scheduledDate', {
                'scheduledDate[after]': day.after,
                'scheduledDate[before]': day.before,
                'exists[completedAt]': false,
              }).then((r) => r.data),
        // A meal is a day and a slot, and `date` is a day-typed field: an instant would not
        // even parse against it (MAG-251).
        meals: () => list('meals', 'date', { 'date[after]': day.after, 'date[before]': day.before }).then((r) => r.data),
        // Maggie's runs of the range: instants, like events, but their own index.
        // Plus the series that started before the range, expanded here like the events' ones.
        proactions: () =>
          moduleCalendar
            ? nothing.then((r) => r.data)
            : Promise.all([
                list('proactions', 'startAt', { 'startAt[after]': start, 'startAt[before]': end }),
                retry
                  ? Promise.resolve({ data: proactionSeriesRef.current })
                  : list('proactions', 'startAt', { 'exists[rrule]': true, 'startAt[strictly_before]': start }),
              ]).then(([range, series]) => {
                proactionSeriesRef.current = series.data
                const seen = new Set<string>()

                return [...range.data, ...series.data].filter((p) => !seen.has(p.id) && seen.add(p.id))
              }),
        // The trips leaving on the day shown; no other view draws them. A trip that cannot be
        // read leaves the day without its line, never without its events.
        trips: () =>
          moduleCalendar || Date.parse(end) - Date.parse(start) > DAY_RANGE_MS
            ? nothing.then((r) => r.data)
            : dataProvider
                .getList('trips', { pagination: { page: 1, perPage: 100 }, filter: { date: day.after } })
                .then((r) => r.data)
                .catch((error) => {
                  console.error(error)

                  return []
                }),
      }
      const setters: Record<LiveKind, (data: unknown[]) => void> = {
        events: (data) => setRawEvents(data as CalendarEvent[]),
        tasks: (data) => setRawTasks(data as CalendarTask[]),
        meals: (data) => setRawMeals(data as CalendarMeal[]),
        proactions: (data) => setRawProactions(data as CalendarProaction[]),
        trips: (data) => setRawTrips(data as Trip[]),
      }

      const seqs = Object.fromEntries(kinds.map((kind) => [kind, ++fetchSeqRef.current[kind]]))

      return Promise.all(kinds.map((kind) => loaders[kind]()))
        .then((answers) => {
          let changed = false
          kinds.forEach((kind, index) => {
            // A newer read of this kind is on its way: it will say what changed, not this one.
            if (seqs[kind] !== fetchSeqRef.current[kind]) {
              changed = true

              return
            }
            const json = JSON.stringify(answers[index])
            if (json !== appliedRef.current[kind]) changed = true
            appliedRef.current[kind] = json
            setters[kind](answers[index])
          })

          return changed
        })
        .catch((error) => {
          console.error(error)

          return false
        })
    },
    [dataProvider, moduleCalendar],
  )

  const fetchEvents = useCallback(
    (start: string, end: string) => {
      void fetchKinds(ALL_LIVE_KINDS, start, end)
    },
    [fetchKinds],
  )

  const handleDeleteAgenda = useCallback(async (deleteGoogleCalendar: boolean) => {
    if (!deleteDialogAgenda) return
    setDeleteLoading(true)
    try {
      const qs = deleteGoogleCalendar ? '?deleteGoogleCalendar=true' : ''
      const res = await authFetch(`/agendas/${bareId(deleteDialogAgenda.id)}${qs}`, {
        method: 'DELETE',
      })
      if (res.ok || res.status === 204) {
        notify('Agenda supprimé', { type: 'success' })
        setDeleteDialogAgenda(null)
        loadCalendars()
        if (dateRangeRef.current) {
          fetchEvents(dateRangeRef.current.start, dateRangeRef.current.end)
        }
      } else {
        const data = await res.json().catch(() => ({ error: 'Erreur' }))
        notify(data.error || 'Erreur lors de la suppression', { type: 'error' })
      }
    } catch {
      notify('Erreur réseau', { type: 'error' })
    } finally {
      setDeleteLoading(false)
    }
  }, [deleteDialogAgenda, notify, loadCalendars, fetchEvents])

  // --- Map raw events → FullCalendar events with calendar colours + recurrence expansion ---
  const coloredEvents: (EventInput & { calendarId: string })[] = useMemo(() => {
    const result: (EventInput & { calendarId: string })[] = []
    const rangeStart = activeRange?.start
    const rangeEnd = activeRange?.end

    // First pass: build exception map  masterIRI → originalStartAt(epoch ms) → exception event
    const exceptionMap = new Map<string, Map<number, CalendarEvent>>()
    for (const e of rawEvents) {
      if (e.recurringEvent && e.originalStartAt) {
        const key = e.recurringEvent
        if (!exceptionMap.has(key)) exceptionMap.set(key, new Map())
        exceptionMap.get(key)!.set(new Date(e.originalStartAt).getTime(), e)
      }
    }

    // Second pass: expand events
    for (const e of rawEvents) {
      // Skip exception instances — they are rendered inline during master expansion
      if (e.recurringEvent) continue

      const calId = typeof e.agenda === 'string' ? e.agenda : ''
      const color = calendarColorMap.get(calId) ?? activityAgenda(e.activity)?.color
      const masterIri = eventIri(e.id)

      if (e.rrule && rangeStart && rangeEnd) {
        // An all-day series is expanded on its dates, a timed one on instants (MAG-382).
        // Each occurrence: its key against the exceptions, its id, its FullCalendar timing.
        let occurrences: { key: number; isoDate: string; timing: Pick<EventInput, 'start' | 'end' | 'allDay'> }[]
        if (e.allDay) {
          const { start, end } = eventDays(e)
          const length = daysBetween(start, end)
          occurrences = expandRruleDays(e.rrule, start, length, localDay(rangeStart), localDay(rangeEnd)).map((day) => ({
            key: new Date(occurrenceKey(day)).getTime(),
            isoDate: day,
            timing: { start: day, end: addDays(day, length), allDay: true },
          }))
        } else {
          const dtstart = new Date(e.startAt ?? '')
          // No readable end: the occurrence has no length, instead of a NaN that makes toISOString throw.
          const length = new Date(e.endAt ?? '').getTime() - dtstart.getTime()
          const duration = Number.isNaN(length) ? 0 : length
          occurrences = expandRrule(e.rrule, dtstart, rangeStart, rangeEnd, e.timeZone).map((occ) => ({
            key: occ.getTime(),
            isoDate: occ.toISOString().slice(0, 10),
            timing: { start: occ.toISOString(), end: new Date(occ.getTime() + duration).toISOString(), allDay: false },
          }))
        }
        const exceptions = exceptionMap.get(masterIri)

        for (const occ of occurrences) {
          const exception = exceptions?.get(occ.key)

          if (exception) {
            if (exception.status === 'cancelled') {
              // Cancelled exception → skip this occurrence
              continue
            }
            // Modified exception → render the exception as a real event
            const excCalId = typeof exception.agenda === 'string' ? exception.agenda : calId
            const excColor = calendarColorMap.get(excCalId) || color
            result.push({
              id: exception.id,
              title: eventTitle(exception.summary, exception.activity ?? e.activity, exception.startAt ?? occ.isoDate),
              ...toFullCalendarTiming(exception),
              calendarId: excCalId,
              backgroundColor: excColor,
              borderColor: excColor,
              textColor: getEventTextColor(theme, excColor),
              classNames: statusClassNames(exception.status),
              extendedProps: {
                status: exception.status,
                description: exception.description,
                location: exception.location,
                reminders: exception.reminders,
                calendarId: excCalId,
                calendarIri: exception.agenda,
                activity: exception.activity ?? e.activity,
                isException: true,
                masterEventId: e.id,
              },
            })
          } else {
            // No exception → render as virtual occurrence
            result.push({
              id: `${e.id}__${occ.isoDate}`,
              title: eventTitle(e.summary, e.activity, String(occ.timing.start ?? occ.isoDate)),
              ...occ.timing,
              calendarId: calId,
              backgroundColor: color,
              borderColor: color,
              textColor: getEventTextColor(theme, color),
              classNames: statusClassNames(e.status),
              extendedProps: {
                status: e.status,
                description: e.description,
                location: e.location,
                // A virtual occurrence has no row of its own: its reminders are the series'.
                reminders: e.reminders,
                calendarId: calId,
                calendarIri: e.agenda,
                rrule: e.rrule,
                masterEventId: e.id,
                masterSummary: e.summary,
                masterAllDay: e.allDay,
                masterTimeZone: e.agenda,
                activity: e.activity,
                isVirtualOccurrence: true,
              },
            })
          }
        }
      } else {
        // Non-recurring event
        result.push({
          id: e.id,
          title: eventTitle(e.summary, e.activity, e.startAt ?? e.startDate ?? ''),
          ...toFullCalendarTiming(e),
          calendarId: calId,
          backgroundColor: color,
          borderColor: color,
          textColor: getEventTextColor(theme, color),
          classNames: statusClassNames(e.status),
          extendedProps: {
            status: e.status,
            description: e.description,
            location: e.location,
            reminders: e.reminders,
            calendarId: calId,
            calendarIri: e.agenda,
            activity: e.activity,
          },
        })
      }
    }

    return result
  }, [rawEvents, calendarColorMap, activeRange, theme])

  // --- Map tasks → FullCalendar events, on their scheduled day, in the « Tâches » agenda's colour ---
  const taskEvents: (EventInput & { calendarId: string })[] = useMemo(() => {
    const { id, color } = layers.tasks
    const background = color || TASKS_FALLBACK_COLOR
    return rawTasks
      .filter((t) => t.scheduledDate && null == t.completedAt)
      .map((t) => {
        const timed = 'time' === t.scheduledMoment && t.scheduledTime
        const start = timed ? `${t.scheduledDate}T${t.scheduledTime!.slice(0, 5)}:00` : t.scheduledDate!
        const end = timed
          ? localDateTime(new Date(new Date(start).getTime() + (t.estimatedMinutes ?? DEFAULT_TASK_MINUTES) * 60_000))
          : undefined
        return {
          id: `task-${t.id}`,
          title: t.title,
          start,
          end,
          allDay: !timed,
          calendarId: id,
          backgroundColor: background,
          borderColor: background,
          textColor: getEventTextColor(theme, background),
          extendedProps: {
            description: t.description,
            isTask: true,
            priority: t.priority,
            criticality: t.criticality,
            isDone: false,
          },
        }
      })
  }, [rawTasks, theme, layers.tasks])

  // --- Map meals → FullCalendar all-day events ---
  const mealEvents: (EventInput & { calendarId: string })[] = useMemo(() => {
    const mealColor = layers.cookbook.color || MEAL_COLOR
    return rawMeals.map((m) => {
      return {
        id: `meal-${m.id}`,
        title: mealTitle(m),
        // A plain day: FullCalendar places it on that day, with no offset to
        // get wrong (MAG-251).
        start: m.date,
        allDay: true,
        calendarId: layers.cookbook.id,
        backgroundColor: mealColor,
        borderColor: mealColor,
        textColor: getEventTextColor(theme, mealColor),
        extendedProps: { isMeal: true },
      }
    })
  }, [rawMeals, theme, layers.cookbook])

  // --- Map proactions → FullCalendar timed events of the « Maggie » agenda ---
  const proactionEvents: (EventInput & { calendarId: string })[] = useMemo(() => {
    const rangeStart = activeRange?.start
    const rangeEnd = activeRange?.end
    // Instances by series and replaced occurrence, like the events' exceptions.
    const instances = new Map<string, Map<number, CalendarProaction>>()
    for (const p of rawProactions) {
      if (p.recurringEvent && p.originalStartAt) {
        const key = bareId(p.recurringEvent)
        if (!instances.has(key)) instances.set(key, new Map())
        instances.get(key)!.set(new Date(p.originalStartAt).getTime(), p)
      }
    }

    const draw = (p: CalendarProaction, id: string, start: string, end: string, virtual?: { master: CalendarProaction; occurrence: string }) => {
      const status = virtual ? 'pending' : p.executionStatus
      const failed = status === 'failed'
      const color = failed ? theme.palette.error.main : layers.agent.color || PROACTION_COLOR
      return {
        id,
        title: `${PROACTION_MARKS[status] ?? ''}${p.summary}`,
        start,
        end,
        allDay: false,
        calendarId: layers.agent.id,
        backgroundColor: color,
        borderColor: color,
        textColor: getEventTextColor(theme, color),
        // Her run is five minutes long by construction, and is moved only while it has not run.
        durationEditable: false,
        startEditable: status === 'pending',
        classNames: [`proaction-${status}`],
        extendedProps: {
          isProaction: true,
          summary: p.summary,
          calendarId: layers.agent.id,
          proaction: {
            prompt: p.prompt,
            executionStatus: status,
            response: virtual ? null : p.response ?? null,
            error: virtual ? null : p.error ?? null,
          },
          ...(virtual
            ? {
                isVirtualOccurrence: true,
                masterEventId: virtual.master.id,
                occurrenceStart: virtual.occurrence,
                rrule: virtual.master.rrule,
                calendarIri: virtual.master.agenda,
              }
            : {}),
        },
      }
    }

    const result: (EventInput & { calendarId: string })[] = []
    for (const p of rawProactions) {
      // An instance is drawn in place of its occurrence, below, or not at all when cancelled.
      if (p.recurringEvent) {
        if (p.status !== 'cancelled') {
          result.push(draw(p, `${PROACTION_PREFIX}${proactionUlid(p.id)}`, p.startAt, p.endAt))
        }
        continue
      }
      let occurrences: Date[] | null = null
      if (p.rrule && rangeStart && rangeEnd) {
        try {
          occurrences = expandRrule(p.rrule, new Date(p.startAt), rangeStart, rangeEnd, p.timeZone)
        } catch {
          occurrences = null
        }
      }
      if (!occurrences) {
        // A plain run, or a series whose rule cannot be read: drawn once, at its date.
        result.push(draw(p, `${PROACTION_PREFIX}${proactionUlid(p.id)}`, p.startAt, p.endAt))
        continue
      }
      const length = new Date(p.endAt).getTime() - new Date(p.startAt).getTime()
      const duration = Number.isNaN(length) ? 0 : length
      const exceptions = instances.get(bareId(p.id))
      for (const occ of occurrences) {
        if (exceptions?.has(occ.getTime())) continue
        const iso = occ.toISOString()
        result.push(
          draw(p, `${PROACTION_PREFIX}${proactionUlid(p.id)}__${iso}`, iso, new Date(occ.getTime() + duration).toISOString(), {
            master: p,
            occurrence: iso,
          }),
        )
      }
    }
    return result
  }, [rawProactions, theme, layers.agent, activeRange])

  // --- Filter by enabled calendars ---
  const filteredEvents = useMemo(() => {
    if (!enabledCalendars) return [...coloredEvents, ...taskEvents, ...mealEvents, ...proactionEvents]
    // An activity's appointment lives in a module agenda the list leaves out, so no toggle
    // could hide it: it shows whatever is ticked (the review's, MAG-456).
    const listed = new Set([...calendars, ...moduleAgendas].map((c) => c.id))
    const calFiltered = coloredEvents.filter(
      (e) =>
        enabledCalendars.has(e.calendarId) ||
        (!listed.has(e.calendarId) && activityAgenda(e.extendedProps?.activity as string | undefined) !== undefined),
    )
    const tasksVisible = enabledCalendars.has(layers.tasks.id)
    const mealsVisible = enabledCalendars.has(layers.cookbook.id)
    const proactionsVisible = enabledCalendars.has(layers.agent.id)
    return [
      ...calFiltered,
      ...(tasksVisible ? taskEvents : []),
      ...(mealsVisible ? mealEvents : []),
      ...(proactionsVisible ? proactionEvents : []),
    ]
  }, [coloredEvents, enabledCalendars, calendars, moduleAgendas, layers, taskEvents, mealEvents, proactionEvents])

  // A period shows when its agenda is ticked and the « Périodes » line is too.
  const visiblePeriods = useMemo(() => {
    if (!showPeriods) return []
    if (!enabledCalendars) return rawPeriods
    const ticked = new Set([...enabledCalendars].map(bareId))
    return rawPeriods.filter((p) => ticked.has(bareId(p.agenda)))
  }, [rawPeriods, enabledCalendars, showPeriods])

  const isMonthGrid = currentView === 'dayGridMonth' || currentView === 'dayGrid'
  const calendarEvents = useMemo(() => {
    if (currentView === 'timeGridDay') return []
    return isMonthGrid ? [...monthPeriodEvents(visiblePeriods, calendars), ...filteredEvents] : filteredEvents
  }, [currentView, isMonthGrid, visiblePeriods, calendars, filteredEvents])

  const dayPeriods = useMemo(() => {
    if (!activeRange) return []
    const day = localDay(activeRange.start)

    return visiblePeriods.filter((p) => {
      const days = periodDays(p)

      return days !== null && days.first <= day && day <= days.last
    })
  }, [visiblePeriods, activeRange])

  // The periods of a short range, read apart from the events: they hold no slot (MAG-816).
  // Resolves `true` when what it read differs from what the screen holds.
  const loadPeriods = useCallback(
    (start: string, end: string): Promise<boolean> => {
      const seq = ++periodsSeqRef.current
      if (moduleCalendar) {
        periodsAppliedRef.current = ''
        setRawPeriods((previous) => (previous.length === 0 ? previous : []))

        return Promise.resolve(true)
      }

      return fetchPeriods(start, end)
        .then((rows) => {
          if (seq !== periodsSeqRef.current) return true
          const json = JSON.stringify(rows)
          const changed = json !== periodsAppliedRef.current
          periodsAppliedRef.current = json
          setRawPeriods(rows)

          return changed
        })
        .catch((error) => {
          console.error(error)

          return true
        })
    },
    [moduleCalendar],
  )

  const handleOpenPeriod = useCallback(
    (period: Period) => {
      // An occurrence carries its own dates: the dialog edits the series.
      dataProvider
        .getOne('periods', { id: periodIri(period.id) })
        .then(({ data }) => setPeriodDialog({ open: true, period: data as unknown as Period }))
        .catch(() => setPeriodDialog({ open: true, period }))
    },
    [dataProvider],
  )

  // The bands row leaves the room between the box's left edge and Monday's header.
  const measureAxis = useCallback(() => {
    const box = calendarBoxRef.current
    const header = box?.querySelector('.fc-col-header-cell')
    if (!box || !header) return
    const width = Math.round(header.getBoundingClientRect().left - box.getBoundingClientRect().left)
    if (width > 0) setAxisWidth(width)
  }, [])

  useEffect(() => {
    const box = calendarBoxRef.current
    if (!box || typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(measureAxis)
    observer.observe(box)
    return () => observer.disconnect()
  }, [measureAxis])

  // --- FullCalendar callbacks ---
  const handleDatesSet = useCallback(
    (arg: DatesSetArg) => {
      const start = arg.start.toISOString()
      const end = arg.end.toISOString()
      dateRangeRef.current = { start, end }
      setMiniCalDate(arg.view.currentStart)
      setCurrentView(arg.view.type as CalendarView)
      setActiveRange({ start: arg.view.currentStart, end: arg.view.currentEnd })
      requestAnimationFrame(measureAxis)
      fetchEvents(start, end)
      void loadPeriods(start, end)
    },
    [fetchEvents, loadPeriods, measureAxis],
  )

  const handleSelectAllow = useCallback((info: { start: Date; end: Date }) => {
    lastSelectionRef.current = { start: info.start, end: info.end }
    return true
  }, [])

  const handleSelect = useCallback((arg: { start: Date; end: Date; allDay: boolean }) => {
    selectFiredRef.current = true
    lastSelectionRef.current = null
    const { start } = arg
    let { end } = arg

    // Extend past calendar bottom into next day
    if (!arg.allDay) {
      const calEl = calendarBoxRef.current
      if (calEl) {
        const rect = calEl.getBoundingClientRect()
        if (lastMouseYRef.current > rect.bottom + 10) {
          const pixelsBelow = lastMouseYRef.current - rect.bottom
          const extraMinutes = Math.ceil(pixelsBelow / 28) * 30
          end = new Date(end.getTime() + extraMinutes * 60_000)
        }
      }
    }

    setDialogStart(start)
    setDialogEnd(end)
    setDialogAllDay(arg.allDay)
    setDialogOpen(true)
  }, [])

  // The sheet of an event, from FullCalendar's grid or from the day list.
  const openEvent = useCallback(
    (fcEvent: OpenableEvent, anchor: HTMLElement) => {
      const calId = fcEvent.extendedProps.calendarId || ''
      const isProaction = Boolean(fcEvent.extendedProps.isProaction)
      const activity = activityAgenda(fcEvent.extendedProps.activity)
      const color = isProaction
        ? PROACTION_COLOR
        : calendarColorMap.get(calId) || activity?.color || theme.palette.primary.main
      const { start, end } = fromFullCalendar(fcEvent.start, fcEvent.end, fcEvent.allDay)

      setPopoverEvent({
        id: fcEvent.id,
        title: isProaction ? fcEvent.extendedProps.summary : fcEvent.title,
        proaction: fcEvent.extendedProps.proaction,
        start,
        end,
        allDay: fcEvent.allDay,
        color,
        calendarName: isProaction ? 'Maggie' : calendarNameMap.get(calId) || activity?.name || '',
        description: fcEvent.extendedProps.description,
        location: fcEvent.extendedProps.location,
        reminders: fcEvent.extendedProps.reminders,
        status: toEventStatus(fcEvent.extendedProps.status),
        rrule: fcEvent.extendedProps.rrule,
        masterEventId: fcEvent.extendedProps.masterEventId,
        isVirtualOccurrence: fcEvent.extendedProps.isVirtualOccurrence,
        calendarIri: fcEvent.extendedProps.calendarIri,
        activity: fcEvent.extendedProps.activity ?? null,
      })
      setPopoverAnchorEl(anchor)
    },
    [calendarColorMap, calendarNameMap, theme.palette.primary.main],
  )

  const handleEventClick = useCallback(
    (arg: EventClickArg) => {
      arg.jsEvent.preventDefault()
      if (String(arg.event.id).startsWith(PERIOD_EVENT_PREFIX)) {
        const period = visiblePeriods.find((p) => p.id === arg.event.extendedProps.periodId)
        if (period) handleOpenPeriod(period)

        return
      }
      openEvent(arg.event, arg.el)
    },
    [openEvent, visiblePeriods, handleOpenPeriod],
  )

  const openDayEntry = useCallback(
    (entry: DayEntryInput, anchor: HTMLElement) => {
      const allDay = Boolean(entry.allDay)
      const toDate = (value: unknown): Date | null => {
        if (typeof value !== 'string') return value instanceof Date ? value : null

        return allDay && value.length === 10 ? parseDay(value) : new Date(value)
      }
      openEvent(
        {
          id: String(entry.id),
          title: String(entry.title ?? ''),
          allDay,
          start: toDate(entry.start),
          end: toDate(entry.end),
          extendedProps: entry.extendedProps ?? {},
        },
        anchor,
      )
    },
    [openEvent],
  )

  const refreshEvents = useCallback(() => {
    if (dateRangeRef.current) {
      fetchEvents(dateRangeRef.current.start, dateRangeRef.current.end)
    }
  }, [fetchEvents])

  const handleDeleteEvent = useCallback(
    (eventId: string) => {
      // Task deletion
      if (eventId.startsWith('task-')) {
        const taskId = eventId.replace('task-', '')
        setPopoverAnchorEl(null)
        setPopoverEvent(null)
        dataProvider
          .delete('tasks', { id: taskId, previousData: { id: taskId } })
          .then(() => {
            notify('Tâche supprimée', { type: 'success' })
            refreshEvents()
          })
          .catch((error: Error) => {
            notify(`Erreur: ${error.message}`, { type: 'error' })
          })
        return
      }

      // A proaction is cancelled through the event route, which is also the one that moves it
      if (eventId.startsWith(PROACTION_PREFIX)) {
        const id = eventIri(proactionUlid(eventId.split('__')[0]))
        const occurrence = eventId.split('__')[1]
        setPopoverAnchorEl(null)
        setPopoverEvent(null)
        // One occurrence of a series: this one, or all of them
        if (occurrence && popoverEvent?.masterEventId) {
          setRecurrenceAction('this')
          setRecurrenceConfirm({
            type: 'delete',
            eventId,
            masterEventId: popoverEvent.masterEventId,
            occurrenceStart: occurrence,
            calendarIri: popoverEvent.calendarIri ?? '',
            summary: popoverEvent.title,
            rrule: popoverEvent.rrule || '',
            allDay: false,
            timeZone: 'Europe/Paris',
            isProaction: true,
          })
          return
        }
        dataProvider
          .delete('events', { id, previousData: { id } })
          .then(() => {
            notify('Proaction annulée', { type: 'success' })
            refreshEvents()
          })
          .catch((error: Error) => {
            notify(`Erreur: ${error.message}`, { type: 'error' })
          })
        return
      }

      // Meal deletion: the id is `meal-<IRI>`, and a meal is not an event
      if (eventId.startsWith('meal-')) {
        const id = mealIri(eventId.slice('meal-'.length))
        setPopoverAnchorEl(null)
        setPopoverEvent(null)
        dataProvider
          .delete('meals', { id, previousData: { id } })
          .then(() => {
            notify('Repas supprimé', { type: 'success' })
            refreshEvents()
          })
          .catch((error: Error) => {
            notify(`Erreur: ${error.message}`, { type: 'error' })
          })
        return
      }

      // Virtual occurrence → open recurrence confirmation dialog
      if (eventId.includes('__')) {
        if (!popoverEvent) return
        const masterEventId = popoverEvent.masterEventId || eventId.split('__')[0]
        setPopoverAnchorEl(null)
        setPopoverEvent(null)
        setRecurrenceAction('this')
        setRecurrenceConfirm({
          type: 'delete',
          eventId,
          masterEventId,
          occurrenceStart: popoverEvent.start,
          calendarIri: popoverEvent.calendarIri || '',
          summary: popoverEvent.title,
          rrule: popoverEvent.rrule || '',
          allDay: popoverEvent.allDay,
          timeZone: 'Europe/Paris',
        })
        return
      }

      // Check if this is a master recurring event
      const rawEvent = rawEvents.find((e) => e.id === eventId)
      if (rawEvent?.rrule) {
        setPopoverAnchorEl(null)
        setPopoverEvent(null)
        setRecurrenceAction('all')
        setRecurrenceConfirm({
          type: 'delete',
          eventId,
          masterEventId: eventId,
          occurrenceStart: rawEvent.allDay ? eventDays(rawEvent).start : rawEvent.startAt ?? '',
          calendarIri: rawEvent.agenda,
          summary: rawEvent.summary,
          rrule: rawEvent.rrule,
          allDay: rawEvent.allDay,
          timeZone: 'Europe/Paris',
        })
        return
      }

      // Regular non-recurring event → delete directly
      setPopoverAnchorEl(null)
      setPopoverEvent(null)
      dataProvider
        .delete('events', { id: eventId, previousData: { id: eventId } })
        .then(() => {
          notify('Événement supprimé', { type: 'success' })
          refreshEvents()
        })
        .catch((error: Error) => {
          notify(`Erreur: ${error.message}`, { type: 'error' })
        })
    },
    [dataProvider, refreshEvents, notify, popoverEvent, rawEvents],
  )

  const handleEditEvent = useCallback(
    (eventId: string) => {
      const current = popoverEvent
      setPopoverAnchorEl(null)
      setPopoverEvent(null)

      // Task IDs are prefixed with "task-"
      if (eventId.startsWith('task-')) {
        const taskId = eventId.replace('task-', '')
        const task = rawTasks.find((t) => t.id === taskId)
        if (task) {
          setEditingTask(task)
        }
        return
      }

      if (!current || eventId.startsWith('meal-') || eventId.startsWith(PROACTION_PREFIX)) return

      const masterEventId = current.masterEventId || eventId.split('__')[0]
      const master = rawEvents.find((e) => e.id === masterEventId)
      setEditingEvent({
        eventId,
        masterEventId,
        occurrenceStart: current.start,
        calendarIri: current.calendarIri || master?.agenda || '',
        rrule: current.rrule || master?.rrule || '',
        // A modified occurrence is a real event of its own: edited like any other
        recurring: eventId.includes('__'),
        event: {
          summary: current.title,
          start: current.start,
          end: current.end,
          allDay: current.allDay,
          description: current.description,
          location: current.location,
          reminders: current.reminders ?? null,
          status: current.status ?? 'confirmed',
          agenda: current.calendarIri || master?.agenda || '',
          seriesRrule: current.rrule || master?.rrule || null,
        },
      })
    },
    [popoverEvent, rawTasks, rawEvents],
  )

  const handleEventEditSubmit = useCallback(
    (values: EventEditValues) => {
      if (!editingEvent) return
      const { eventId, masterEventId, occurrenceStart, calendarIri, rrule, recurring } = editingEvent
      setEditingEvent(null)

      if (recurring) {
        setRecurrenceAction('this')
        setRecurrenceConfirm({
          type: 'update',
          eventId,
          masterEventId,
          occurrenceStart,
          calendarIri,
          summary: values.summary,
          rrule,
          allDay: values.allDay,
          timeZone: 'Europe/Paris',
          newStart: (values.allDay ? values.startDate : values.startAt) ?? '',
          newEnd: (values.allDay ? values.endDate : values.endAt) ?? '',
          newAllDay: values.allDay,
          edit: {
            summary: values.summary,
            description: values.description,
            location: values.location,
            reminders: values.reminders,
            status: values.status,
            agenda: values.agenda,
          },
        })
        return
      }

      dataProvider
        .update('events', {
          id: eventId,
          data: values,
          previousData: { id: eventId },
        })
        .then(() => {
          notify('Événement modifié', { type: 'success' })
          refreshEvents()
        })
        .catch((error: Error) => {
          notify(`Erreur: ${error.message}`, { type: 'error' })
        })
    },
    [editingEvent, dataProvider, notify, refreshEvents],
  )

  const handleEventUpdate = useCallback(
    (arg: EventDropArg | EventResizeDoneArg) => {
      const { event } = arg

      if (event.extendedProps.isProaction) {
        // A run has a time and nothing else: dropped on the all-day row, it goes back.
        if (event.allDay) {
          arg.revert()
          notify('Une proaction a une heure : elle ne peut pas durer toute la journée', { type: 'warning' })
          return
        }
        // One occurrence of a series moves alone: its instance is filed at the new time.
        if (event.extendedProps.isVirtualOccurrence) {
          dataProvider
            .create('events', {
              data: {
                recurringEvent: eventIri(proactionUlid(event.extendedProps.masterEventId)),
                originalStartAt: event.extendedProps.occurrenceStart,
                summary: event.extendedProps.summary,
                agenda: event.extendedProps.calendarIri,
                startAt: event.start?.toISOString(),
                endAt: event.end?.toISOString() ?? new Date((event.start?.getTime() ?? 0) + 5 * 60_000).toISOString(),
              },
            })
            .then(() => {
              notify('Occurrence déplacée', { type: 'success' })
              refreshEvents()
            })
            .catch((error: Error) => {
              arg.revert()
              notify(`Erreur: ${error.message}`, { type: 'error' })
            })
          return
        }
        const id = eventIri(proactionUlid(event.id))
        dataProvider
          .update('events', {
            id,
            // The end follows the start on the server: only the start is sent.
            data: { startAt: event.start?.toISOString() },
            previousData: { id },
          })
          .then(() => {
            notify('Proaction déplacée', { type: 'success' })
          })
          .catch((error: Error) => {
            arg.revert()
            notify(`Erreur: ${error.message}`, { type: 'error' })
          })
        return
      }

      const isVirtual = event.extendedProps.isVirtualOccurrence

      if (isVirtual) {
        // Revert the visual drag, then open the confirmation dialog
        const { start: newStart, end: newEnd } = fromFullCalendar(event.start, event.end, event.allDay)
        const newAllDay = event.allDay
        const oldEvent = 'oldEvent' in arg ? (arg as EventDropArg).oldEvent : null
        const oldStart = oldEvent ? fromFullCalendar(oldEvent.start, oldEvent.end, oldEvent.allDay).start : ''
        arg.revert()

        const masterEventId = event.extendedProps.masterEventId || event.id.split('__')[0]
        setRecurrenceAction('this')
        setRecurrenceConfirm({
          type: 'update',
          eventId: event.id,
          masterEventId,
          occurrenceStart: oldStart || newStart,
          calendarIri: event.extendedProps.calendarIri || '',
          summary: event.title,
          rrule: event.extendedProps.rrule || '',
          allDay: event.extendedProps.masterAllDay ?? event.allDay,
          timeZone: 'Europe/Paris',
          newStart,
          newEnd,
          newAllDay,
        })
        return
      }

      const { start, end } = fromFullCalendar(event.start, event.end, event.allDay)
      dataProvider
        .update('events', {
          id: event.id,
          data: timingFields(event.allDay, start, end, true),
          previousData: { id: event.id },
        })
        .then(() => {
          notify('Événement modifié', { type: 'success' })
        })
        .catch((error: Error) => {
          arg.revert()
          notify(`Erreur: ${error.message}`, { type: 'error' })
        })
    },
    [dataProvider, notify, refreshEvents],
  )

  const handleRecurrenceConfirm = useCallback(async () => {
    if (!recurrenceConfirm) return
    const { type, masterEventId, occurrenceStart, calendarIri, summary, rrule, allDay, timeZone } = recurrenceConfirm
    const action = recurrenceAction

    try {
      if (type === 'delete' && recurrenceConfirm.isProaction) {
        if (action === 'this') {
          await dataProvider.create('events', {
            data: {
              recurringEvent: eventIri(proactionUlid(masterEventId)),
              originalStartAt: occurrenceStart,
              summary,
              agenda: calendarIri,
              startAt: occurrenceStart,
              endAt: new Date(new Date(occurrenceStart).getTime() + 5 * 60_000).toISOString(),
              status: 'cancelled',
            },
          })
          notify('Occurrence supprimée', { type: 'success' })
        } else {
          const id = eventIri(proactionUlid(masterEventId))
          await dataProvider.delete('events', { id, previousData: { id } })
          notify('Proaction annulée', { type: 'success' })
        }
      } else if (type === 'delete') {
        if (action === 'this') {
          // Create cancelled exception
          await dataProvider.create('events', {
            data: {
              summary,
              ...timingFields(allDay, occurrenceStart, occurrenceStart, false),
              ...(allDay ? {} : { timeZone }),
              agenda: calendarIri,
              recurringEvent: eventIri(masterEventId),
              originalStartAt: occurrenceKey(occurrenceStart),
              status: 'cancelled',
            },
          })
          notify('Occurrence supprimée', { type: 'success' })
        } else if (action === 'thisAndFollowing') {
          // Truncate master rrule with UNTIL before this occurrence
          const newRrule = addUntilToRrule(rrule, occurrenceDay(occurrenceStart))
          await dataProvider.update('events', {
            id: masterEventId,
            data: { rrule: newRrule },
            previousData: { id: masterEventId },
          })
          notify('Occurrences futures supprimées', { type: 'success' })
        } else {
          // Delete master event (cascade deletes exceptions)
          await dataProvider.delete('events', {
            id: masterEventId,
            previousData: { id: masterEventId },
          })
          notify('Événement récurrent supprimé', { type: 'success' })
        }
      } else {
        // type === 'update'
        const { newStart, newEnd, newAllDay, edit } = recurrenceConfirm
        const masterStatus = toEventStatus(rawEvents.find((e) => e.id === masterEventId)?.status)
        const editFields = edit
          ? {
              description: edit.description,
              location: edit.location,
              reminders: edit.reminders,
              status: edit.status,
              agenda: edit.agenda,
            }
          // A drag changes times only, and the exception or new series it writes is
          // a fresh row: without this it would be the one occurrence with no reminder.
          : { reminders: rawEvents.find((e) => e.id === masterEventId)?.reminders ?? null }

        if (action === 'this') {
          // Create exception instance with new times
          const exceptionAllDay = newAllDay ?? allDay
          await dataProvider.create('events', {
            data: {
              summary,
              ...timingFields(exceptionAllDay, newStart ?? '', newEnd ?? '', false),
              ...(exceptionAllDay ? {} : { timeZone }),
              agenda: calendarIri,
              recurringEvent: eventIri(masterEventId),
              originalStartAt: occurrenceKey(occurrenceStart),
              status: masterStatus,
              ...editFields,
            },
          })
          notify('Occurrence modifiée', { type: 'success' })
        } else if (action === 'thisAndFollowing') {
          // Truncate master rrule, then create a new recurring event from this point
          const newRrule = addUntilToRrule(rrule, occurrenceDay(occurrenceStart))
          await dataProvider.update('events', {
            id: masterEventId,
            data: { rrule: newRrule },
            previousData: { id: masterEventId },
          })
          // Create new recurring event starting at the new time
          const seriesAllDay = newAllDay ?? allDay
          await dataProvider.create('events', {
            data: {
              summary,
              ...timingFields(seriesAllDay, newStart ?? '', newEnd ?? '', false),
              ...(seriesAllDay ? {} : { timeZone }),
              agenda: calendarIri,
              rrule,
              status: masterStatus,
              ...editFields,
            },
          })
          notify('Série modifiée', { type: 'success' })
        } else {
          // Shift the master by the amount the occurrence moved, so every
          // occurrence moves with it (not just land on the edited one's date)
          const master = rawEvents.find((e) => e.id === masterEventId)
          const seriesAllDay = newAllDay ?? allDay
          let start = newStart ?? ''
          let end = newEnd ?? ''
          // Only when the kind stays the same: a series switched between all-day and
          // timed lands on the edited occurrence's dates, there is no delta to apply.
          if (master && newStart && newEnd && occurrenceStart && master.allDay === seriesAllDay) {
            if (seriesAllDay) {
              // Days, not milliseconds: an all-day series moves by whole dates.
              const masterStart = addDays(eventDays(master).start, daysBetween(occurrenceStart.slice(0, 10), newStart))
              start = masterStart
              end = addDays(masterStart, daysBetween(newStart, newEnd))
            } else {
              const shift = new Date(newStart).getTime() - new Date(occurrenceStart).getTime()
              const duration = new Date(newEnd).getTime() - new Date(newStart).getTime()
              const masterStart = new Date(master.startAt ?? '').getTime() + shift
              start = new Date(masterStart).toISOString()
              end = new Date(masterStart + duration).toISOString()
            }
          }
          await dataProvider.update('events', {
            id: masterEventId,
            data: {
              ...timingFields(seriesAllDay, start, end, true),
              ...(edit ? { summary: edit.summary, ...editFields } : {}),
            },
            previousData: { id: masterEventId },
          })
          notify('Événement récurrent modifié', { type: 'success' })
        }
      }

      refreshEvents()
      setRecurrenceConfirm(null)
    } catch (error) {
      notify(`Erreur: ${(error as Error).message}`, { type: 'error' })
    }
  }, [recurrenceConfirm, recurrenceAction, dataProvider, notify, refreshEvents, rawEvents])

  const handleCreated = useCallback(() => {
    if (dateRangeRef.current) {
      fetchEvents(dateRangeRef.current.start, dateRangeRef.current.end)
    }
  }, [fetchEvents])

  // --- Mercure live updates ---
  // One read per burst of messages, of what they touched (see `useLiveRead`).
  const readTouched = useCallback(
    (kinds: LiveKind[], retry: boolean) =>
      dateRangeRef.current
        ? fetchKinds(kinds, dateRangeRef.current.start, dateRangeRef.current.end, retry)
        : Promise.resolve(true),
    [fetchKinds],
  )
  useMercure(CALENDAR_TOPICS, useLiveRead(readTouched))

  // Another window or the mobile app can change which agenda is the default; a period or its
  // agenda changed: the periods are read again. One stream for both: over HTTP/1.1 every open
  // stream holds one of the browser's six connections per origin (MAG-473).
  const readAgendasAndPeriods = useCallback(
    () =>
      Promise.all([
        loadCalendars(),
        dateRangeRef.current ? loadPeriods(dateRangeRef.current.start, dateRangeRef.current.end) : Promise.resolve(true),
      ]).then(([agendasChanged, periodsChanged]) => agendasChanged || periodsChanged),
    [loadCalendars, loadPeriods],
  )
  useMercure(PERIODS_TOPICS, useLiveRead(readAgendasAndPeriods))

  // --- Deep-link: open an event or a meal from search (?eventId=… / ?mealId=…) ---
  const deepLinkTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const unmounted = useRef(false)
  useEffect(() => {
    unmounted.current = false
    return () => {
      unmounted.current = true
      if (deepLinkTimer.current) clearTimeout(deepLinkTimer.current)
    }
  }, [])
  const deepLinkEventId = searchParams.get('eventId')
  const deepLinkMealId = searchParams.get('mealId')
  useEffect(() => {
    if (!deepLinkEventId && !deepLinkMealId) return

    // Clear the URL params so they don't re-trigger
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev)
      next.delete('eventId')
      next.delete('mealId')
      return next
    }, { replace: true })

    // Fetch the record and navigate the calendar to its date
    const request = deepLinkEventId
      ? dataProvider.getOne('events', { id: eventIri(deepLinkEventId) })
      : dataProvider.getOne('meals', { id: mealIri(deepLinkMealId as string) })

    request
      .then(({ data }) => {
        const api = calendarRef.current?.getApi()
        // An all-day event has no instant: its first date is where to go (MAG-382).
        const { startAt, startDate } = data as { startAt?: string | null; startDate?: string | null }
        const target = startDate ?? startAt
        if (api && target) {
          api.gotoDate(target)
        }

        if (unmounted.current) return
        // Open the popover after a short delay to let the calendar render
        deepLinkTimer.current = setTimeout(() => {
          if (deepLinkEventId) {
            const event = data as unknown as CalendarEvent
            const calId = typeof event.agenda === 'string' ? event.agenda : ''
            const color = calendarColorMap.get(calId) || activityAgenda(event.activity)?.color || theme.palette.primary.main
            setPopoverEvent({
              id: event.id,
              title: eventTitle(event.summary, event.activity, event.startAt ?? event.startDate ?? ''),
              start: (event.allDay ? eventDays(event).start : event.startAt) ?? '',
              end: (event.allDay ? eventDays(event).end : event.endAt) ?? '',
              allDay: event.allDay,
              color,
              calendarName: calendarNameMap.get(calId) || activityAgenda(event.activity)?.name || '',
              description: event.description,
              location: event.location,
              // The edit form reads them off this card: dropped here, cleared on the next save.
              reminders: event.reminders,
              status: toEventStatus(event.status),
              rrule: event.rrule,
              calendarIri: event.agenda,
              activity: event.activity ?? null,
            })
          } else {
            const meal = data as unknown as CalendarMeal
            setPopoverEvent({
              id: `meal-${meal.id}`,
              title: mealTitle(meal),
              start: meal.date,
              // A meal is one day: the same exclusive end as an all-day event.
              end: addDays(meal.date, 1),
              allDay: true,
              color: MEAL_COLOR,
              calendarName: '',
            })
          }
          // Anchor to the calendar container
          setPopoverAnchorEl(calendarBoxRef.current)
        }, 300)
      })
      .catch(() => {
        notify(deepLinkEventId ? 'Événement introuvable' : 'Repas introuvable', { type: 'warning' })
      })
  }, [deepLinkEventId, deepLinkMealId]) // eslint-disable-line react-hooks/exhaustive-deps

  // --- Wheel navigation (scroll up → prev, scroll down → next) ---
  useEffect(() => {
    const el = calendarBoxRef.current
    if (!el) return
    let cooldown = false
    const handleWheel = (e: WheelEvent) => {
      if (cooldown || Math.abs(e.deltaY) < 30) return
      e.preventDefault()
      cooldown = true
      const api = calendarRef.current?.getApi()
      if (api) {
        if (e.deltaY < 0) api.prev()
        else api.next()
      }
      setTimeout(() => { cooldown = false }, 400)
    }
    el.addEventListener('wheel', handleWheel, { passive: false })
    return () => el.removeEventListener('wheel', handleWheel)
  }, [])

  // --- Track mouse Y + cross-day drag extension ---
  // selectAllow continuously updates lastSelectionRef during drag.
  // If mouse is released outside the calendar (FullCalendar won't fire select),
  // we use the last known selection + mouse Y to compute the extended end time.
  useEffect(() => {
    const el = calendarBoxRef.current
    if (!el) return

    const onMouseMove = (e: MouseEvent) => { lastMouseYRef.current = e.clientY }

    const onMouseDown = (e: MouseEvent) => {
      const target = e.target as HTMLElement
      if (target.closest('.fc-timegrid-slots') || target.closest('.fc-timegrid-col-events') || target.closest('.fc-daygrid-body')) {
        selectFiredRef.current = false
      }
    }

    const onDocMouseUp = () => {
      const sel = lastSelectionRef.current
      if (!sel) return

      // Defer to let FullCalendar's select fire first (synchronous in same event loop)
      setTimeout(() => {
        if (selectFiredRef.current) {
          lastSelectionRef.current = null
          return
        }

        // FullCalendar didn't fire select — mouse was likely outside the grid
        const rect = el.getBoundingClientRect()
        if (lastMouseYRef.current > rect.bottom) {
          const pixelsBelow = lastMouseYRef.current - rect.bottom
          const extraMinutes = Math.ceil(pixelsBelow / 28) * 30 // 28px = 30min slot
          const end = new Date(sel.end.getTime() + extraMinutes * 60_000)
          setDialogStart(sel.start)
          setDialogEnd(end)
          setDialogAllDay(false)
          setDialogOpen(true)
        }
        lastSelectionRef.current = null
      }, 0)
    }

    document.addEventListener('mousemove', onMouseMove)
    el.addEventListener('mousedown', onMouseDown)
    document.addEventListener('mouseup', onDocMouseUp)
    return () => {
      document.removeEventListener('mousemove', onMouseMove)
      el.removeEventListener('mousedown', onMouseDown)
      document.removeEventListener('mouseup', onDocMouseUp)
    }
  }, [])

  // --- Navigation ---
  const handleToday = useCallback(() => calendarRef.current?.getApi().today(), [])
  const handlePrev = useCallback(() => calendarRef.current?.getApi().prev(), [])
  const handleNext = useCallback(() => calendarRef.current?.getApi().next(), [])

  const handleViewChange = useCallback((view: CalendarView) => {
    // A view picked by hand beats the saved one, even if the preferences land afterwards.
    preferencesApplied.current.view = true
    calendarRef.current?.getApi().changeView(view)
  }, [])

  const handleMiniRangeSelect = useCallback((start: Date, end: Date) => {
    const api = calendarRef.current?.getApi()
    if (!api) return
    const days = Math.round((end.getTime() - start.getTime()) / (1000 * 60 * 60 * 24))
    if (days <= 7) {
      // 1-7 days → timegrid
      api.changeView('timeGrid', { start, end })
    } else if (days <= 28) {
      // 8-28 days → daygrid
      api.changeView('dayGrid', { start, end })
    } else {
      // >28 days → standard month view
      api.changeView('dayGridMonth', start)
    }
  }, [])

  const toggleCalendar = useCallback((calId: string) => {
    visibilityTouchedRef.current = true
    setEnabledCalendars((prev) => {
      if (!prev) return prev
      const next = new Set(prev)
      if (next.has(calId)) next.delete(calId)
      else next.add(calId)
      return next
    })
  }, [])

  useEffect(() => {
    if (!visibilityTouchedRef.current || !enabledCalendars) return
    const known = [...calendars.map((c) => c.id), ...moduleAgendas.map((c) => c.id), TASKS_LINE, MEALS_LINE, PROACTION_LINE]
    writeCalendarVisibility({ hidden: known.filter((id) => !enabledCalendars.has(id)).map(bareId), showPeriods })
  }, [enabledCalendars, showPeriods, calendars, moduleAgendas])

  // --- Toolbar title ---
  const title = useMemo(() => getToolbarTitle(currentView, activeRange), [currentView, activeRange])

  // --- Navigation aria labels ---
  const navAriaLabel = currentView === 'dayGridMonth' || currentView === 'dayGrid' ? 'Mois' : currentView === 'timeGridWeek' || currentView === 'timeGrid' ? 'Semaine' : 'Jour'

  // --- FullCalendar theme overrides ---
  const calendarThemeSx = useMemo(() => getCalendarThemeSx(theme), [theme])

  return (
    <Box
      data-testid={moduleCalendar ? 'module-calendar' : undefined}
      sx={{
        display: 'flex',
        flexDirection: 'column',
        // The app bar is react-admin's dense toolbar (48px) — except below
        // `sm`, where it switches to the regular 56px one. Subtracting 48
        // everywhere left the month grid 8px taller than the window on a
        // phone, which is a whole page scroll for nothing.
        height: { xs: 'calc(100vh - 56px)', sm: 'calc(100vh - 48px)' },
      }}
    >
      {/* ---- Top toolbar ----
           Wraps below `md` (MAG-38): "Aujourd'hui", the two arrows, a month
           name and three view buttons do not fit across 393px, and a toolbar
           that overflows takes the view switcher — the one control a phone
           needs most — off the screen. */}
      <Box
        sx={{
          display: 'flex',
          alignItems: 'center',
          flexWrap: { xs: 'wrap', md: 'nowrap' },
          px: { xs: 1, md: 2 },
          py: 1,
          borderBottom: 1,
          borderColor: 'divider',
          gap: 0.5,
          flexShrink: 0,
        }}
      >
        <Button
          variant="outlined"
          size="small"
          onClick={handleToday}
          sx={{ textTransform: 'none', borderRadius: 2, mr: 0.5 }}
        >
          Aujourd&apos;hui
        </Button>
        <IconButton size="small" onClick={handlePrev} aria-label={`${navAriaLabel} précédent(e)`}>
          <ChevronLeftIcon />
        </IconButton>
        <IconButton size="small" onClick={handleNext} aria-label={`${navAriaLabel} suivant(e)`}>
          <ChevronRightIcon />
        </IconButton>
        <Typography
          variant="h6"
          sx={{
            ml: 1,
            minWidth: 0,
            overflow: 'hidden',
            textOverflow: 'ellipsis',
            whiteSpace: 'nowrap',
            textTransform: currentView === 'timeGridDay' ? 'none' : 'capitalize',
            fontWeight: 400,
            fontSize: { xs: '1rem', md: '1.25rem' },
          }}
        >
          {title}
        </Typography>
        <Box sx={{ flex: 1 }} />
        <ButtonGroup size="small" variant="outlined" sx={{ '& .MuiButton-root': { textTransform: 'none', borderRadius: 2 } }}>
          {VIEW_BUTTONS.map(({ label, view }) => (
            <Button
              key={view}
              variant={currentView === view ? 'contained' : 'outlined'}
              onClick={() => handleViewChange(view)}
            >
              {label}
            </Button>
          ))}
          {!moduleCalendar && (
            <Button component="a" href={`#${PERIODS_PATH}`}>
              Périodes
            </Button>
          )}
        </ButtonGroup>
      </Box>

      {/* ---- Body: sidebar + calendar ---- */}
      <Box sx={{ display: 'flex', flex: 1, minHeight: 0 }}>
        {/* Left sidebar */}
        <Box
          sx={{
            width: SIDEBAR_WIDTH,
            flexShrink: 0,
            borderRight: 1,
            borderColor: 'divider',
            overflowY: 'auto',
            p: 1.5,
            display: { xs: 'none', md: 'block' },
          }}
        >
          {moduleCalendar && (
            <Box sx={{ display: 'flex', alignItems: 'center', mb: 2.5, px: 0.5, gap: 1 }}>
              <Box sx={{ width: 12, height: 12, borderRadius: '50%', bgcolor: moduleCalendar.color, flexShrink: 0 }} />
              <Typography variant="subtitle1" component="h2" data-testid="module-calendar-title">
                {moduleCalendar.label}
              </Typography>
            </Box>
          )}

          {/* + Créer (split button) */}
          {!moduleCalendar && (
          <ButtonGroup
            variant="contained"
            ref={createMenuAnchorRef}
            sx={{ mb: 2.5, borderRadius: 6, boxShadow: 2 }}
          >
            <Button
              startIcon={<AddIcon />}
              onClick={() => {
                setDialogStart(undefined)
                setDialogEnd(undefined)
                setDialogAllDay(false)
                setDialogOpen(true)
              }}
              sx={{ textTransform: 'none', borderRadius: '24px 0 0 24px', px: 3 }}
            >
              Créer
            </Button>
            <Button
              size="small"
              onClick={() => setCreateMenuOpen((prev) => !prev)}
              sx={{ borderRadius: '0 24px 24px 0', px: 0.5, minWidth: 32 }}
              aria-label="Options de création"
            >
              <ArrowDropDownIcon />
            </Button>
          </ButtonGroup>
          )}
          <Popper
            open={createMenuOpen}
            anchorEl={createMenuAnchorRef.current}
            transition
            disablePortal
            placement="bottom-start"
            sx={{ zIndex: 1300 }}
          >
            {({ TransitionProps }) => (
              <Grow {...TransitionProps}>
                <Paper elevation={4}>
                  <ClickAwayListener onClickAway={() => setCreateMenuOpen(false)}>
                    <MenuList dense>
                      <MenuItem
                        onClick={() => {
                          setCreateMenuOpen(false)
                          setDialogStart(undefined)
                          setDialogEnd(undefined)
                          setDialogAllDay(false)
                          setDialogOpen(true)
                        }}
                      >
                        <ListItemIcon><EventIcon fontSize="small" /></ListItemIcon>
                        <ListItemText>Événement</ListItemText>
                      </MenuItem>
                      <MenuItem
                        onClick={() => {
                          setCreateMenuOpen(false)
                          setTaskDialogOpen(true)
                        }}
                      >
                        <ListItemIcon><ChecklistIcon fontSize="small" /></ListItemIcon>
                        <ListItemText>Tâche</ListItemText>
                      </MenuItem>
                    </MenuList>
                  </ClickAwayListener>
                </Paper>
              </Grow>
            )}
          </Popper>

          {/* Mini calendar */}
          <MiniCalendar
            viewDate={miniCalDate}
            activeStart={currentView === 'dayGridMonth' ? null : (activeRange?.start ?? null)}
            activeEnd={currentView === 'dayGridMonth' ? null : (activeRange?.end ?? null)}
            onRangeSelect={handleMiniRangeSelect}
            onMonthChange={setMiniCalDate}
          />

          {/* Calendar list */}
          {!moduleCalendar && (
          <Box sx={{ mt: 3 }}>
            <Typography
              variant="caption"
              fontWeight={500}
              color="text.secondary"
              sx={{ px: 0.5, mb: 0.5, display: 'block', letterSpacing: 0.5 }}
            >
              Mes agendas
            </Typography>
            {calendars.map((cal) => (
              <Box
                key={cal.id}
                data-testid="agenda-row"
                onClick={() => toggleCalendar(cal.id)}
                sx={{
                  display: 'flex',
                  alignItems: 'center',
                  py: 0.25,
                  px: 0.5,
                  cursor: 'pointer',
                  borderRadius: 1,
                  '&:hover': { bgcolor: 'action.hover' },
                  '&:hover .agenda-menu-btn': { opacity: 1 },
                }}
              >
                <Checkbox
                  size="small"
                  checked={enabledCalendars?.has(cal.id) ?? true}
                  tabIndex={-1}
                  disableRipple
                  sx={{
                    p: 0.25,
                    color: cal.color || 'primary.main',
                    '&.Mui-checked': { color: cal.color || 'primary.main' },
                  }}
                />
                <Typography variant="body2" data-testid="agenda-name" sx={{ ml: 0.5, flex: 1 }}>
                  {cal.name}
                </Typography>
                {cal.default && (
                  // Named by attributes, not by an SVG <title>: that would put the words
                  // into the row's text, which the agenda journeys match on.
                  <Box
                    component="span"
                    role="img"
                    aria-label="Agenda par défaut"
                    title="Agenda par défaut"
                    data-testid="agenda-default-badge"
                    sx={{ display: 'inline-flex', mr: 0.25 }}
                  >
                    <StarIcon sx={{ fontSize: 14, color: 'warning.main' }} />
                  </Box>
                )}
                {cal.googleCalendarId && (
                  <SyncIcon
                    // A bare icon says nothing to a screen reader, and MUI only
                    // puts a `data-testid` on its icons outside production — so
                    // a journey running against the built bundle needs a handle
                    // of our own (MAG-148).
                    titleAccess="Synchronisé avec Google"
                    data-testid="agenda-sync-badge"
                    sx={{ fontSize: 14, color: 'text.secondary', mr: 0.25 }}
                  />
                )}
                <IconButton
                  className="agenda-menu-btn"
                  size="small"
                  aria-label={`Options de l'agenda ${cal.name}`}
                  onClick={(e) => handleAgendaMenuOpen(e, cal)}
                  sx={{ opacity: 0, p: 0.25 }}
                >
                  <MoreVertIcon sx={{ fontSize: 16 }} />
                </IconButton>
              </Box>
            ))}
            {/* Agenda context menu */}
            <Menu
              anchorEl={agendaMenuAnchor}
              open={Boolean(agendaMenuAnchor)}
              onClose={handleAgendaMenuClose}
              anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }}
              transformOrigin={{ vertical: 'top', horizontal: 'right' }}
            >
              {agendaMenuTarget && !agendaMenuTarget.default && (
                <MenuItem onClick={handleSetDefaultAgenda}>
                  <ListItemIcon><StarBorderIcon fontSize="small" /></ListItemIcon>
                  <ListItemText>Définir comme agenda par défaut</ListItemText>
                </MenuItem>
              )}
              {agendaMenuTarget && !agendaMenuTarget.googleCalendarId && (
                <MenuItem onClick={() => {
                  handleAgendaMenuClose()
                  handleExportToGoogle()
                }} disabled={exportLoading}>
                  <ListItemIcon><CloudUploadIcon fontSize="small" /></ListItemIcon>
                  <ListItemText>Exporter vers Google</ListItemText>
                </MenuItem>
              )}
              <MenuItem onClick={() => {
                const target = agendaMenuTarget
                handleAgendaMenuClose()
                if (target) setDeleteDialogAgenda(target)
              }}>
                <ListItemIcon><DeleteIcon fontSize="small" color="error" /></ListItemIcon>
                <ListItemText sx={{ color: 'error.main' }}>Supprimer</ListItemText>
              </MenuItem>
            </Menu>

            {/* + Ajouter button */}
            <Button
              size="small"
              startIcon={<AddIcon />}
              onClick={(e) => setAddMenuAnchor(e.currentTarget)}
              sx={{ mt: 1, ml: 0.5, textTransform: 'none' }}
            >
              Ajouter
            </Button>
            <Menu
              anchorEl={addMenuAnchor}
              open={Boolean(addMenuAnchor)}
              onClose={() => setAddMenuAnchor(null)}
            >
              <MenuItem onClick={() => {
                setAddMenuAnchor(null)
                setCreateAgendaDialogOpen(true)
              }}>
                <ListItemIcon><EventIcon fontSize="small" /></ListItemIcon>
                <ListItemText>Créer un agenda</ListItemText>
              </MenuItem>
              <MenuItem onClick={handleOpenImportDialog}>
                <ListItemIcon><SyncIcon fontSize="small" /></ListItemIcon>
                <ListItemText>Importer depuis Google</ListItemText>
              </MenuItem>
            </Menu>

            {/* Tasks pseudo-agenda */}
            <Typography
              variant="caption"
              fontWeight={500}
              color="text.secondary"
              sx={{ px: 0.5, mt: 2, mb: 0.5, display: 'block', letterSpacing: 0.5 }}
            >
              Autres agendas
            </Typography>
            {filterLines.map((line) => {
              const color = line.color || theme.palette.primary.main
              const Icon = { agent: AutoAwesomeIcon, cookbook: RestaurantIcon, tasks: ChecklistIcon }[line.module ?? '']
              return (
                <Box
                  key={line.id}
                  data-testid={'agent' === line.module ? 'maggie-agenda-row' : 'module-agenda-row'}
                  onClick={() => toggleCalendar(line.id)}
                  sx={{
                    display: 'flex',
                    alignItems: 'center',
                    py: 0.25,
                    px: 0.5,
                    cursor: 'pointer',
                    borderRadius: 1,
                    '&:hover': { bgcolor: 'action.hover' },
                  }}
                >
                  <Checkbox
                    size="small"
                    checked={enabledCalendars?.has(line.id) ?? true}
                    tabIndex={-1}
                    disableRipple
                    sx={{
                      p: 0.25,
                      color,
                      '&.Mui-checked': { color },
                    }}
                  />
                  {Icon && <Icon sx={{ fontSize: 16, color: 'text.secondary', ml: 0.5, mr: 0.5 }} />}
                  <Typography variant="body2" sx={Icon ? undefined : { ml: 0.5 }}>
                    {line.name}
                  </Typography>
                </Box>
              )
            })}
            <Box
              data-testid="periods-row"
              onClick={() => {
                visibilityTouchedRef.current = true
                setShowPeriods((v) => !v)
              }}
              sx={{
                display: 'flex',
                alignItems: 'center',
                py: 0.25,
                px: 0.5,
                cursor: 'pointer',
                borderRadius: 1,
                '&:hover': { bgcolor: 'action.hover' },
              }}
            >
              <Checkbox
                size="small"
                checked={showPeriods}
                tabIndex={-1}
                disableRipple
                sx={{
                  p: 0.25,
                  color: 'text.secondary',
                  '&.Mui-checked': { color: 'text.secondary' },
                }}
              />
              <DateRangeIcon sx={{ fontSize: 16, color: 'text.secondary', ml: 0.5, mr: 0.5 }} />
              <Typography variant="body2">Périodes</Typography>
            </Box>
          </Box>
          )}
        </Box>

        {/* Main calendar */}
        <Box ref={calendarBoxRef} sx={calendarThemeSx}>
          {currentView === 'timeGridWeek' && activeRange && (
            <WeekPeriodBands
              periods={visiblePeriods}
              weekStart={localDay(activeRange.start)}
              agendas={calendars}
              onOpen={handleOpenPeriod}
              axisWidth={axisWidth}
            />
          )}
          {/* The day is a list, not FullCalendar's grid (MAG-858). FullCalendar stays mounted, empty and hidden:
              it keeps the date, `datesSet` and the range the events and the trips are read for. */}
          {currentView === 'timeGridDay' && (
            <Box sx={{ flex: 1, minHeight: 0 }}>
              <DayAgenda
                entries={activeRange ? entriesOfDay(filteredEvents, activeRange.start, activeRange.end) : []}
                trips={rawTrips}
                agendaName={(entry) => calendarNameMap.get(entry.calendarId ?? '') ?? ''}
                onOpen={openDayEntry}
                periods={dayPeriods}
                periodColor={(period) => calendars.find((a) => String(a.id) === period.agenda)?.color ?? undefined}
                onOpenPeriod={handleOpenPeriod}
              />
            </Box>
          )}
          <Box sx={{ flex: 1, minHeight: 0, display: currentView === 'timeGridDay' ? 'none' : undefined }}>
          <FullCalendar
            ref={calendarRef}
            plugins={[dayGridPlugin, timeGridPlugin, interactionPlugin]}
            initialView="dayGridMonth"
            locale={frLocale}
            events={calendarEvents}
            eventOrder={periodsFirst}
            eventContent={renderPeriod}
            datesSet={handleDatesSet}
            selectable={!moduleCalendar}
            selectMirror={true}
            selectAllow={handleSelectAllow}
            select={handleSelect}
            eventClick={handleEventClick}
            editable={!moduleCalendar}
            eventDrop={handleEventUpdate}
            eventResize={handleEventUpdate}
            headerToolbar={false}
            height="100%"
            dayMaxEvents={true}
            moreLinkText={(n) => `+${n} autre${n > 1 ? 's' : ''}`}
            eventTimeFormat={{ hour: '2-digit', minute: '2-digit', hour12: false }}
            fixedWeekCount={false}
            nowIndicator={true}
            scrollTime="07:00:00"
            slotMaxTime="24:00:00"
          />
          </Box>
        </Box>
      </Box>

      {/* The left column — and with it the "+ Créer" split button — is hidden
          below `md`. Without this, creating an event on a phone meant guessing
          that a long press on an empty slot opens the dialog. */}
      {!moduleCalendar && (
      <Fab
        color="primary"
        aria-label="Créer un événement"
        onClick={() => {
          setDialogStart(undefined)
          setDialogEnd(undefined)
          setDialogAllDay(false)
          setDialogOpen(true)
        }}
        sx={{
          display: { xs: 'flex', md: 'none' },
          position: 'fixed',
          // Above Maggie's 64px portrait, which holds the corner (MAG-624).
          bottom: PORTRAIT_MARGIN + PORTRAIT_SIZE + 16,
          right: 24,
          zIndex: (theme) => theme.zIndex.speedDial,
        }}
      >
        <AddIcon />
      </Fab>
      )}

      {periodDialog.open && (
        <Suspense fallback={null}>
          <PeriodDialog open period={periodDialog.period} onClose={() => setPeriodDialog((d) => ({ ...d, open: false }))} />
        </Suspense>
      )}

      <EventCreateDialog
        open={dialogOpen}
        onClose={() => setDialogOpen(false)}
        onCreated={handleCreated}
        defaultStart={dialogStart}
        defaultEnd={dialogEnd}
        defaultAllDay={dialogAllDay}
      />

      <TaskFormDialog
        open={taskDialogOpen}
        task={null}
        onClose={() => setTaskDialogOpen(false)}
        onSaved={handleCreated}
        defaultDueDate={dialogStart ? localDay(dialogStart) : undefined}
      />

      <EventDetailPopover
        event={popoverEvent}
        anchorEl={popoverAnchorEl}
        onClose={() => {
          setPopoverAnchorEl(null)
          setPopoverEvent(null)
        }}
        onEdit={handleEditEvent}
        onDelete={handleDeleteEvent}
      />

      <EventEditDialog
        open={editingEvent !== null}
        event={editingEvent?.event ?? null}
        onClose={() => setEditingEvent(null)}
        onSubmit={handleEventEditSubmit}
      />

      <TaskFormDialog
        open={editingTask !== null}
        task={editingTask}
        onClose={() => setEditingTask(null)}
        onSaved={handleCreated}
      />

      {/* Recurrence confirmation dialog */}
      <Dialog
        open={recurrenceConfirm !== null}
        onClose={() => setRecurrenceConfirm(null)}
        maxWidth="xs"
        fullWidth
      >
        <DialogTitle>
          {recurrenceConfirm?.type === 'delete'
            ? "Supprimer l'événement récurrent"
            : "Modifier l'événement récurrent"}
        </DialogTitle>
        <DialogContent>
          <RadioGroup
            value={recurrenceAction}
            onChange={(e) => setRecurrenceAction(e.target.value as RecurrenceAction)}
          >
            <FormControlLabel value="this" control={<Radio />} label="Cet événement" />
            {!recurrenceConfirm?.isProaction && (
              <FormControlLabel value="thisAndFollowing" control={<Radio />} label="Cet événement et tous les suivants" />
            )}
            <FormControlLabel value="all" control={<Radio />} label="Tous les événements" />
          </RadioGroup>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setRecurrenceConfirm(null)}>Annuler</Button>
          <Button onClick={handleRecurrenceConfirm} variant="contained">
            OK
          </Button>
        </DialogActions>
      </Dialog>

      {/* Delete agenda dialog */}
      <Dialog
        open={deleteDialogAgenda !== null}
        onClose={() => !deleteLoading && setDeleteDialogAgenda(null)}
        maxWidth="xs"
        fullWidth
      >
        <DialogTitle>Supprimer l&apos;agenda</DialogTitle>
        <DialogContent>
          <Typography variant="body2">
            {deleteDialogAgenda?.googleCalendarId
              ? `L'agenda "${deleteDialogAgenda?.name}" est synchronisé avec Google Calendar. Que souhaitez-vous faire ?`
              : `Supprimer l'agenda "${deleteDialogAgenda?.name}" et tous ses événements ?`}
          </Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDeleteDialogAgenda(null)} disabled={deleteLoading}>
            Annuler
          </Button>
          {deleteDialogAgenda?.googleCalendarId ? (
            <>
              <Button
                onClick={() => handleDeleteAgenda(false)}
                disabled={deleteLoading}
                color="error"
              >
                {deleteLoading ? <CircularProgress size={20} /> : 'Supprimer uniquement Maggie'}
              </Button>
              <Button
                onClick={() => handleDeleteAgenda(true)}
                disabled={deleteLoading}
                color="error"
                variant="contained"
              >
                {deleteLoading ? <CircularProgress size={20} /> : 'Supprimer aussi sur Google'}
              </Button>
            </>
          ) : (
            <Button
              onClick={() => handleDeleteAgenda(false)}
              disabled={deleteLoading}
              color="error"
              variant="contained"
            >
              {deleteLoading ? <CircularProgress size={20} /> : 'Supprimer'}
            </Button>
          )}
        </DialogActions>
      </Dialog>

      {/* Create agenda dialog */}
      <Dialog
        open={createAgendaDialogOpen}
        onClose={() => !createAgendaLoading && setCreateAgendaDialogOpen(false)}
        maxWidth="xs"
        fullWidth
      >
        <DialogTitle>Créer un agenda</DialogTitle>
        <DialogContent>
          <TextField
            autoFocus
            label="Nom"
            fullWidth
            value={newAgendaName}
            onChange={(e) => setNewAgendaName(e.target.value)}
            sx={{ mt: 1 }}
            onKeyDown={(e) => { if (e.key === 'Enter') handleCreateAgenda() }}
          />
          <Box sx={{ mt: 2, display: 'flex', alignItems: 'center', gap: 1 }}>
            <Typography variant="body2">Couleur :</Typography>
            <input
              type="color"
              value={newAgendaColor}
              onChange={(e) => setNewAgendaColor(e.target.value)}
              style={{ width: 36, height: 28, border: 'none', cursor: 'pointer', background: 'transparent' }}
            />
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setCreateAgendaDialogOpen(false)} disabled={createAgendaLoading}>
            Annuler
          </Button>
          <Button
            onClick={handleCreateAgenda}
            variant="contained"
            disabled={createAgendaLoading || !newAgendaName.trim()}
          >
            {createAgendaLoading ? <CircularProgress size={20} /> : 'Créer'}
          </Button>
        </DialogActions>
      </Dialog>

      {/* Import from Google dialog */}
      <Dialog
        open={importDialogOpen}
        onClose={() => !importLoading && setImportDialogOpen(false)}
        maxWidth="sm"
        fullWidth
      >
        <DialogTitle>Importer depuis Google Calendar</DialogTitle>
        <DialogContent>
          {importLoading && googleCalendars.length === 0 ? (
            <Box sx={{ display: 'flex', justifyContent: 'center', py: 3 }}>
              <CircularProgress />
            </Box>
          ) : (
            (() => {
              const connectedIds = new Set(calendars.filter((c) => c.googleCalendarId).map((c) => c.googleCalendarId))
              const available = googleCalendars.filter((gc) => !connectedIds.has(gc.id))
              if (available.length === 0) {
                return (
                  <Typography variant="body2" color="text.secondary" sx={{ py: 2, textAlign: 'center' }}>
                    Tous les calendriers Google sont déjà importés.
                  </Typography>
                )
              }
              return available.map((gc) => (
                <Box
                  key={gc.id}
                  sx={{
                    display: 'flex',
                    alignItems: 'center',
                    py: 1,
                    borderBottom: 1,
                    borderColor: 'divider',
                    '&:last-child': { borderBottom: 0 },
                  }}
                >
                  {gc.backgroundColor && (
                    <Box
                      sx={{
                        width: 12,
                        height: 12,
                        borderRadius: '50%',
                        bgcolor: gc.backgroundColor,
                        flexShrink: 0,
                        mr: 1,
                      }}
                    />
                  )}
                  <Typography variant="body2" sx={{ flex: 1 }}>
                    {gc.name}
                    {gc.primary && ' (principal)'}
                  </Typography>
                  <Button
                    size="small"
                    onClick={() => handleImportCalendar(gc.id)}
                    disabled={importLoading}
                  >
                    {importLoading ? <CircularProgress size={16} /> : 'Importer'}
                  </Button>
                </Box>
              ))
            })()
          )}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setImportDialogOpen(false)} disabled={importLoading}>
            Fermer
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  )
}
