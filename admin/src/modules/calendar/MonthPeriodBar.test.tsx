import type { ReactElement } from 'react'
import { render, screen } from '@testing-library/react'
import { ThemeProvider, createTheme } from '@mui/material/styles'
import type { EventContentArg } from '@fullcalendar/core'
import { describe, expect, it } from 'vitest'
import { renderPeriod } from './MonthPeriodBar'

const arg = { event: { title: 'Garde', extendedProps: { periodId: 'p1', agendaColor: '#7B1FA2' } } } as unknown as EventContentArg

describe('renderPeriod', () => {
  it('writes the name in the theme text colour, not the white FullCalendar sets on .fc-event-main', () => {
    const theme = createTheme()
    render(<ThemeProvider theme={theme}>{renderPeriod(arg) as ReactElement}</ThemeProvider>)

    const bar = screen.getByTestId('month-period')
    expect(getComputedStyle(bar).color).toBe('rgba(0, 0, 0, 0.87)')
  })
})
