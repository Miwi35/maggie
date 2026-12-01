package com.maggie.app.ui.screens.calendar

import com.maggie.app.data.auth.AuthRepository
import com.maggie.app.data.mercure.MercureEvent
import com.maggie.app.data.mercure.MercureService
import com.maggie.app.data.mercure.MercureTopics
import com.maggie.app.data.model.Agenda
import com.maggie.app.data.model.Event
import com.maggie.app.data.model.Meal
import com.maggie.app.data.model.Period
import com.maggie.app.data.model.MealSlot
import com.maggie.app.data.model.Proaction
import com.maggie.app.ui.screens.shared.RecurrenceAction
import com.maggie.app.data.model.Task
import com.maggie.app.data.model.UserPreference
import com.maggie.app.data.repository.AgendaRepository
import com.maggie.app.data.repository.EventRepository
import com.maggie.app.data.repository.MealRepository
import com.maggie.app.data.model.Trip
import com.maggie.app.data.model.TripStep
import com.maggie.app.data.repository.ProactionRepository
import com.maggie.app.data.repository.CalendarVisibility
import com.maggie.app.data.repository.PeriodRepository
import com.maggie.app.data.repository.TripRepository
import com.maggie.app.data.repository.TaskRepository
import com.maggie.app.data.repository.UserPreferenceRepository
import com.maggie.app.ui.screens.fullcalendar.CalendarViewType
import com.maggie.app.ui.screens.fullcalendar.FullCalendarViewModel
import com.maggie.app.util.DateRanges
import com.maggie.app.util.DayPeriod
import io.mockk.coEvery
import io.mockk.coVerify
import io.mockk.every
import io.mockk.mockk
import io.mockk.verify
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.emptyFlow
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.After
import org.junit.Assert.*
import org.junit.Before
import org.junit.Test
import java.time.Clock
import java.time.Instant
import java.time.ZoneOffset

@OptIn(ExperimentalCoroutinesApi::class)
class CalendarViewModelTest {
    private val testDispatcher = StandardTestDispatcher()
    private lateinit var eventRepository: EventRepository
    private lateinit var taskRepository: TaskRepository
    private lateinit var agendaRepository: AgendaRepository
    private lateinit var mealRepository: MealRepository
    private lateinit var proactionRepository: ProactionRepository
    private lateinit var tripRepository: TripRepository
    private lateinit var periodRepository: PeriodRepository
    private lateinit var mercureService: MercureService
    private lateinit var authRepository: AuthRepository
    private lateinit var userPreferenceRepository: UserPreferenceRepository
    private lateinit var preference: MutableStateFlow<UserPreference?>

    // The cache the screen observes: what a read, a push or an edit puts in the tables.
    private val cachedEvents = MutableStateFlow<List<Event>>(emptyList())
    private val cachedAgendas = MutableStateFlow<List<Agenda>>(emptyList())
    private val cachedModuleAgendas = MutableStateFlow<List<Agenda>>(emptyList())

    @Before
    fun setup() {
        Dispatchers.setMain(testDispatcher)
        eventRepository = mockk()
        taskRepository = mockk()
        agendaRepository = mockk()
        mealRepository = mockk()
        coEvery { mealRepository.getMeals(any(), any()) } returns Result.success(emptyList())
        proactionRepository = mockk()
        coEvery { proactionRepository.getProactions(any(), any()) } returns Result.success(emptyList())
        tripRepository = mockk()
        coEvery { tripRepository.getTrips(any()) } returns Result.success(emptyList())
        periodRepository = mockk()
        coEvery { periodRepository.getPeriodsExpanded(any(), any()) } returns Result.success(emptyList())
        every { eventRepository.observeEvents() } returns cachedEvents
        every { agendaRepository.observeAgendas() } returns cachedAgendas
        every { agendaRepository.moduleAgendas } returns cachedModuleAgendas
        coEvery { agendaRepository.loadModuleAgendas() } returns Result.success(emptyList())
        mercureService = mockk()
        authRepository = mockk(relaxed = true)
        every { authRepository.token } returns flowOf("test-jwt")
        every { mercureService.subscribe(any()) } returns emptyFlow()
        preference = MutableStateFlow(null)
        userPreferenceRepository = mockk()
        every { userPreferenceRepository.preference } returns preference
        coEvery { userPreferenceRepository.refresh() } returns Result.failure(RuntimeException("offline"))
    }

    private var visibilityStore = com.maggie.app.screentest.FakeCalendarVisibilityStore()

    private fun createViewModel(module: String? = null, clock: Clock = Clock.systemUTC()) = FullCalendarViewModel(
        eventRepository,
        taskRepository,
        agendaRepository,
        mercureService,
        authRepository,
        userPreferenceRepository,
        mealRepository,
        proactionRepository,
        tripRepository,
        periodRepository,
        visibilityStore,
        module,
        clock,
    )

    @After
    fun tearDown() {
        Dispatchers.resetMain()
    }

    private fun stubRepositories(
        events: List<Event> = emptyList(),
        tasks: List<Task> = emptyList(),
        agendas: List<Agenda> = emptyList(),
    ) {
        cachedEvents.value = events
        cachedAgendas.value = agendas
        coEvery { agendaRepository.loadAgendas(any()) } returns Result.success(agendas)
        coEvery { eventRepository.loadPeriod(any(), any()) } returns Result.success(Unit)
        coEvery { taskRepository.refreshTasks() } returns Result.success(tasks)
        coEvery { taskRepository.getUndoneTasks(any()) } returns tasks
    }

    @Test
    fun `refresh loads agendas and events`() = runTest {
        val agendas = listOf(
            Agenda(id = "a1", name = "Work", color = "#FF0000"),
        )
        val events = listOf(
            Event(id = "1", summary = "Meeting", startAt = "2026-03-01T10:00:00Z", endAt = "2026-03-01T11:00:00Z"),
        )
        stubRepositories(events = events, agendas = agendas)

        val viewModel = createViewModel()
        advanceUntilIdle()

        val state = viewModel.uiState.value
        assertFalse(state.isLoading)
        assertNull(state.error)
        assertEquals(1, state.agendas.size)
        assertEquals("Work", state.agendas[0].name)
    }

    @Test
    fun `refresh failure sets error`() = runTest {
        coEvery { agendaRepository.loadAgendas(any()) } returns Result.failure(RuntimeException("Network error"))
        every { mercureService.subscribe(any()) } returns emptyFlow()

        val viewModel = createViewModel()
        advanceUntilIdle()

        val state = viewModel.uiState.value
        assertFalse(state.isLoading)
        assertEquals("Network error", state.error)
    }

    @Test
    fun `navigateToDate updates currentDate`() = runTest {
        stubRepositories()

        val viewModel = createViewModel()
        advanceUntilIdle()

        val target = java.time.LocalDate.of(2026, 6, 15)
        viewModel.navigateToDate(target)

        assertEquals(target, viewModel.uiState.value.currentDate)
    }

    private fun trip(id: String = "t1", event: String = "e1", departAt: String = "2026-06-15T13:34:00+02:00") = Trip(
        id = id,
        event = "/api/events/$event",
        mode = "drive",
        steps = listOf(TripStep("walk", 4), TripStep("drive", 14), TripStep("walk", 3)),
        durationMinutes = 21,
        departAt = departAt,
        originLabel = "la maison",
    )

    private fun TestScope.openDayView(): FullCalendarViewModel {
        val viewModel = createViewModel()
        advanceUntilIdle()
        viewModel.navigateToDate(june15)
        viewModel.setViewType(CalendarViewType.DAY)
        advanceUntilIdle()
        return viewModel
    }

    private fun tripsTopic(): MutableSharedFlow<MercureEvent> {
        coEvery { authRepository.getUserId() } returns "u1"
        return MutableSharedFlow<MercureEvent>().also {
            every { mercureService.subscribe(MercureTopics.userScoped("u1", MercureTopics.TRIPS)) } returns it
        }
    }

    @Test
    fun `the day view reads the trips of the day on screen`() = runTest {
        stubRepositories()
        coEvery { tripRepository.getTrips(june15) } returns Result.success(listOf(trip()))

        val viewModel = openDayView()

        assertEquals(listOf(trip()), viewModel.uiState.value.trips)
    }

    @Test
    fun `the trips are not read outside the day view`() = runTest {
        stubRepositories()

        createViewModel()
        advanceUntilIdle()

        coVerify(exactly = 0) { tripRepository.getTrips(any()) }
    }

    @Test
    fun `a trip written by Maggie moves the line to its new time`() = runTest {
        stubRepositories()
        val topic = tripsTopic()
        coEvery { tripRepository.getTrips(june15) } returns Result.success(listOf(trip()))
        val viewModel = openDayView()

        coEvery { tripRepository.getTrips(june15) } returns Result.success(listOf(trip(departAt = "2026-06-15T14:34:00+02:00")))
        topic.emit(MercureEvent())
        advanceUntilIdle()

        assertEquals(listOf("2026-06-15T14:34:00+02:00"), viewModel.uiState.value.trips.map { it.departAt })
    }

    @Test
    fun `a deleted trip takes its line away`() = runTest {
        stubRepositories()
        val topic = tripsTopic()
        coEvery { tripRepository.getTrips(june15) } returns Result.success(listOf(trip()))
        val viewModel = openDayView()

        coEvery { tripRepository.getTrips(june15) } returns Result.success(emptyList())
        topic.emit(MercureEvent(data = "{\"deleted\": true}"))
        advanceUntilIdle()

        assertTrue(viewModel.uiState.value.trips.isEmpty())
    }

    @Test
    fun `a failing trips read leaves the agenda without lines, and without an error`() = runTest {
        stubRepositories(events = listOf(Event(id = "e1", summary = "Dentiste", startAt = "2026-06-15T12:00:00Z", endAt = "2026-06-15T13:00:00Z")))
        coEvery { tripRepository.getTrips(any()) } returns Result.failure(RuntimeException("Network error"))

        val viewModel = openDayView()

        val state = viewModel.uiState.value
        assertTrue(state.trips.isEmpty())
        assertNull(state.error)
        assertEquals(listOf("Dentiste"), state.expandedEvents.map { it.summary })
    }

    @Test
    fun `leaving the day view drops the lines`() = runTest {
        stubRepositories()
        coEvery { tripRepository.getTrips(june15) } returns Result.success(listOf(trip()))
        val viewModel = openDayView()

        viewModel.setViewType(CalendarViewType.WEEK)
        advanceUntilIdle()

        assertTrue(viewModel.uiState.value.trips.isEmpty())
    }

    private fun period(id: String = "p1", name: String = "Garde") = Period(
        id = id, name = name, allDay = true, startDate = "2026-06-14", endDate = "2026-06-18",
    )

    private fun periodsTopic(): MutableSharedFlow<MercureEvent> {
        coEvery { authRepository.getUserId() } returns "u1"
        return MutableSharedFlow<MercureEvent>().also {
            every { mercureService.subscribe(MercureTopics.userScoped("u1", MercureTopics.PERIODS)) } returns it
        }
    }

    @Test
    fun `the day view reads the periods of the day on screen`() = runTest {
        stubRepositories()
        val day = DateRanges.periodOfDate(june15).asRange()
        coEvery { periodRepository.getPeriodsExpanded(day.start.toString(), day.end.toString()) } returns Result.success(listOf(period()))

        val viewModel = openDayView()

        assertEquals(listOf("Garde"), viewModel.uiState.value.periods.map { it.name })
    }

    @Test
    fun `the week view reads the periods of its week`() = runTest {
        stubRepositories()
        val week = DateRanges.periodOfWeek(june15).asRange()
        coEvery { periodRepository.getPeriodsExpanded(week.start.toString(), week.end.toString()) } returns Result.success(listOf(period()))
        val viewModel = createViewModel()
        advanceUntilIdle()

        viewModel.navigateToDate(june15)
        viewModel.setViewType(CalendarViewType.WEEK)
        advanceUntilIdle()

        assertEquals(listOf("Garde"), viewModel.uiState.value.periods.map { it.name })
    }

    @Test
    fun `month view loads the periods of the month`() = runTest {
        stubRepositories()
        val grid = DateRanges.periodOfMonthGrid(june15).asRange()
        coEvery { periodRepository.getPeriodsExpanded(grid.start.toString(), grid.end.toString()) } returns Result.success(listOf(period()))
        val viewModel = createViewModel()
        advanceUntilIdle()

        viewModel.navigateToDate(june15)
        viewModel.setViewType(CalendarViewType.MONTH)
        advanceUntilIdle()

        assertEquals(listOf("Garde"), viewModel.uiState.value.periods.map { it.name })
    }

    @Test
    fun `a module view reads no period`() = runTest {
        val viewModel = createViewModel(module = "cookbook")
        advanceUntilIdle()
        viewModel.navigateToDate(june15)
        advanceUntilIdle()

        coVerify(exactly = 0) { periodRepository.getPeriodsExpanded(any(), any()) }
        assertTrue(viewModel.uiState.value.periods.isEmpty())
    }

    @Test
    fun `a failing periods read keeps the chips on screen, and reports nothing`() = runTest {
        stubRepositories()
        coEvery { periodRepository.getPeriodsExpanded(any(), any()) } returns Result.success(listOf(period()))
        val viewModel = openDayView()

        coEvery { periodRepository.getPeriodsExpanded(any(), any()) } returns Result.failure(RuntimeException("offline"))
        viewModel.navigateToDate(june15.plusDays(1))
        advanceUntilIdle()

        assertEquals(listOf("Garde"), viewModel.uiState.value.periods.map { it.name })
        assertNull(viewModel.uiState.value.error)
    }

    @Test
    fun `a slow reply for a range the user has left does not replace the periods on screen`() = runTest {
        stubRepositories()
        val juneReplies = CompletableDeferred<Unit>()
        val june = DateRanges.periodOfDate(june15).asRange()
        coEvery { periodRepository.getPeriodsExpanded(june.start.toString(), june.end.toString()) } coAnswers {
            juneReplies.await()
            Result.success(listOf(period(name = "Juin")))
        }
        val july = DateRanges.periodOfDate(java.time.LocalDate.of(2026, 7, 15)).asRange()
        coEvery { periodRepository.getPeriodsExpanded(july.start.toString(), july.end.toString()) } returns
            Result.success(listOf(period(id = "p2", name = "Juillet")))
        val viewModel = createViewModel(clock = juneNoon)
        advanceUntilIdle()
        viewModel.setViewType(CalendarViewType.DAY)
        viewModel.navigateToDate(june15)
        advanceUntilIdle()
        viewModel.navigateToDate(java.time.LocalDate.of(2026, 7, 15))
        advanceUntilIdle()
        juneReplies.complete(Unit)
        advanceUntilIdle()

        assertEquals(listOf("Juillet"), viewModel.uiState.value.periods.map { it.name })
    }

    @Test
    fun `a period pushed on Mercure reloads the periods`() = runTest {
        stubRepositories()
        val topic = periodsTopic()
        var onServer = emptyList<Period>()
        coEvery { periodRepository.getPeriodsExpanded(any(), any()) } answers { Result.success(onServer) }
        val viewModel = openDayView()
        assertTrue(viewModel.uiState.value.periods.isEmpty())

        onServer = listOf(period())
        topic.emit(MercureEvent())
        advanceTimeBy(600)

        assertEquals(listOf("Garde"), viewModel.uiState.value.periods.map { it.name })
    }

    @Test
    fun `subscribes to the tasks, the meals and the proactions once the user has logged in, the events go through the cache feed`() = runTest {
        stubRepositories()
        val token = MutableStateFlow<String?>(null)
        every { authRepository.token } returns token
        coEvery { authRepository.getUserId() } returns null

        createViewModel()
        advanceUntilIdle()
        verify(exactly = 0) { mercureService.subscribe(any()) }

        coEvery { authRepository.getUserId() } returns "u1"
        token.value = "jwt"
        advanceUntilIdle()

        listOf(MercureTopics.TASKS, MercureTopics.MEALS, MercureTopics.PROACTIONS).forEach { collection ->
            verify(exactly = 1) { mercureService.subscribe(MercureTopics.userScoped("u1", collection)) }
        }
        listOf(MercureTopics.EVENTS, MercureTopics.AGENDAS).forEach { collection ->
            verify(exactly = 0) { mercureService.subscribe(MercureTopics.userScoped("u1", collection)) }
        }
    }

    private fun mercureTopics(): Map<String, MutableSharedFlow<MercureEvent>> {
        coEvery { authRepository.getUserId() } returns "u1"
        return listOf(MercureTopics.TASKS, MercureTopics.MEALS, MercureTopics.PROACTIONS).associateWith { collection ->
            MutableSharedFlow<MercureEvent>().also {
                every { mercureService.subscribe(MercureTopics.userScoped("u1", collection)) } returns it
            }
        }
    }

    @Test
    fun `an agenda left open without interaction loads each list once`() = runTest {
        stubRepositories()
        mercureTopics()

        createViewModel()
        advanceTimeBy(10_000)

        coVerify(exactly = 1) { eventRepository.loadPeriod(any(), any()) }
        coVerify(exactly = 1) { taskRepository.refreshTasks() }
        coVerify(exactly = 1) { agendaRepository.loadAgendas(any()) }
    }

    @Test
    fun `a task update reloads the tasks after the burst window, then once more, and never the period`() = runTest {
        stubRepositories()
        val topics = mercureTopics()

        createViewModel()
        advanceUntilIdle()
        coVerify(exactly = 1) { taskRepository.refreshTasks() }

        topics.getValue(MercureTopics.TASKS).emit(MercureEvent())
        advanceTimeBy(100)
        coVerify(exactly = 1) { taskRepository.refreshTasks() }

        advanceTimeBy(500)
        coVerify(exactly = 2) { taskRepository.refreshTasks() }

        advanceTimeBy(10_000)
        coVerify(exactly = 3) { taskRepository.refreshTasks() }
        coVerify(exactly = 1) { eventRepository.loadPeriod(any(), any()) }
        coVerify(exactly = 1) { agendaRepository.loadAgendas(any()) }
    }

    @Test
    fun `ten Mercure updates within 200 ms reload once, then once more for the index`() = runTest {
        stubRepositories()
        val topics = mercureTopics()

        createViewModel()
        advanceUntilIdle()

        repeat(10) {
            topics.getValue(MercureTopics.TASKS).emit(MercureEvent())
            advanceTimeBy(20)
        }
        advanceTimeBy(600)
        coVerify(exactly = 2) { taskRepository.refreshTasks() }

        advanceTimeBy(10_000)
        coVerify(exactly = 3) { taskRepository.refreshTasks() }
    }

    @Test
    fun `one change announced on tasks and meals reloads once`() = runTest {
        stubRepositories()
        val topics = mercureTopics()

        createViewModel()
        advanceUntilIdle()

        topics.values.forEach { it.emit(MercureEvent()) }
        advanceTimeBy(600)
        coVerify(exactly = 2) { taskRepository.refreshTasks() }

        advanceTimeBy(10_000)
        coVerify(exactly = 3) { taskRepository.refreshTasks() }
    }

    @Test
    fun `a new burst replaces the pending index re-check`() = runTest {
        stubRepositories()
        val topics = mercureTopics()

        createViewModel()
        advanceUntilIdle()

        topics.getValue(MercureTopics.TASKS).emit(MercureEvent())
        advanceTimeBy(1_000)
        topics.getValue(MercureTopics.TASKS).emit(MercureEvent())
        advanceTimeBy(10_000)

        coVerify(exactly = 4) { taskRepository.refreshTasks() }
    }

    @Test
    fun `updates a second apart each reload`() = runTest {
        stubRepositories()
        val topics = mercureTopics()

        createViewModel()
        advanceUntilIdle()

        topics.getValue(MercureTopics.TASKS).emit(MercureEvent())
        advanceTimeBy(1_000)
        topics.getValue(MercureTopics.TASKS).emit(MercureEvent())
        advanceTimeBy(1_000)

        coVerify(exactly = 3) { taskRepository.refreshTasks() }
    }

    private val juneEvents = (1..37).map { n ->
        val day = 1 + (n - 1) % 28
        Event(
            id = "01E%02d".format(n),
            summary = "Rendez-vous $n",
            startAt = "2026-06-%02dT10:00:00Z".format(day),
            endAt = "2026-06-%02dT11:00:00Z".format(day),
        )
    }

    // MAG-430: the month held 37 events and the screen drew the first 30.
    @Test
    fun `a month holding more than a page of events draws every one`() = runTest {
        stubRepositories(events = juneEvents)

        val viewModel = createViewModel()
        advanceUntilIdle()
        viewModel.navigateToDate(java.time.LocalDate.of(2026, 6, 15))
        advanceUntilIdle()

        assertEquals(37, viewModel.uiState.value.expandedEvents.count { it.summary.startsWith("Rendez-vous") })
    }

    @Test
    fun `changing the month asks for the period of that month, grid included`() = runTest {
        stubRepositories()
        val viewModel = createViewModel()
        advanceUntilIdle()

        viewModel.navigateToDate(java.time.LocalDate.of(2026, 6, 15))
        advanceUntilIdle()

        // June 2026 is drawn from Monday 1 June to Sunday 5 July.
        coVerify {
            eventRepository.loadPeriod(
                DayPeriod(java.time.LocalDate.of(2026, 6, 1), java.time.LocalDate.of(2026, 7, 6)),
                false,
            )
        }
    }

    @Test
    fun `the week and the day views ask for their own days`() = runTest {
        stubRepositories()
        val viewModel = createViewModel()
        advanceUntilIdle()
        viewModel.navigateToDate(java.time.LocalDate.of(2026, 6, 17))
        advanceUntilIdle()

        viewModel.setViewType(CalendarViewType.WEEK)
        advanceUntilIdle()
        coVerify {
            eventRepository.loadPeriod(DayPeriod(java.time.LocalDate.of(2026, 6, 15), java.time.LocalDate.of(2026, 6, 22)), false)
        }

        viewModel.setViewType(CalendarViewType.DAY)
        advanceUntilIdle()
        coVerify {
            eventRepository.loadPeriod(DayPeriod(java.time.LocalDate.of(2026, 6, 17), java.time.LocalDate.of(2026, 6, 18)), false)
        }
    }

    @Test
    fun `pull-to-refresh reads the period and the agendas again whatever the cache holds`() = runTest {
        stubRepositories()
        val viewModel = createViewModel()
        advanceUntilIdle()
        coVerify(exactly = 0) { eventRepository.loadPeriod(any(), true) }

        viewModel.refresh()
        advanceUntilIdle()

        coVerify(exactly = 1) { eventRepository.loadPeriod(any(), true) }
        coVerify(exactly = 1) { agendaRepository.loadAgendas(true) }
    }

    @Test
    fun `an event pushed into the cache shows without the period being read again`() = runTest {
        stubRepositories(events = listOf(event))
        val viewModel = createViewModel()
        advanceUntilIdle()
        viewModel.navigateToDate(java.time.LocalDate.of(2026, 6, 15))
        advanceUntilIdle()
        assertEquals(listOf("Dentiste"), viewModel.uiState.value.expandedEvents.map { it.summary })
        val reads = 2

        cachedEvents.value = listOf(event, Event(id = "01NEW", summary = "Coiffeur", startAt = "2026-06-16T08:00:00Z", endAt = "2026-06-16T09:00:00Z"))
        advanceUntilIdle()

        assertEquals(listOf("Dentiste", "Coiffeur"), viewModel.uiState.value.expandedEvents.map { it.summary })
        coVerify(exactly = reads) { eventRepository.loadPeriod(any(), any()) }
    }

    @Test
    fun `an agenda pushed into the cache is listed and enabled`() = runTest {
        stubRepositories(agendas = listOf(work))
        val viewModel = createViewModel()
        advanceUntilIdle()

        cachedAgendas.value = listOf(work, home)
        advanceUntilIdle()

        assertEquals(listOf("Home", "Work"), viewModel.uiState.value.agendas.map { it.name }.sorted())
        assertEquals(setOf("01WORK", "01HOME"), viewModel.uiState.value.enabledAgendas)
    }

    @Test
    fun `refreshes asked while a load is running fold into one follow-up load`() = runTest {
        stubRepositories()
        val gate = CompletableDeferred<Unit>()
        var calls = 0
        coEvery { agendaRepository.loadAgendas(any()) } coAnswers {
            if (calls++ == 0) gate.await()
            Result.success(emptyList())
        }

        val viewModel = createViewModel()
        runCurrent()
        repeat(5) { viewModel.refresh() }
        gate.complete(Unit)
        advanceUntilIdle()

        coVerify(exactly = 2) { agendaRepository.loadAgendas(any()) }
    }

    private val dinner = Meal(id = "01MEAL", summary = "Gratin", date = "2026-06-15", slot = MealSlot.DINNER)
    private val event = Event(id = "01RDV", summary = "Dentiste", startAt = "2026-06-15T10:00:00Z", endAt = "2026-06-15T11:00:00Z")

    @Test
    fun `the general calendar draws the meals on their day, under one Repas line`() = runTest {
        stubRepositories(events = listOf(event))
        coEvery { mealRepository.getMeals(any(), any()) } returns Result.success(listOf(dinner))

        val viewModel = createViewModel()
        advanceUntilIdle()
        viewModel.navigateToDate(java.time.LocalDate.of(2026, 6, 15))
        advanceUntilIdle()

        val titles = viewModel.uiState.value.expandedEvents.map { it.summary }
        assertTrue("Dentiste" in titles)
        assertTrue("Dîner: Gratin" in titles)
        assertEquals(listOf("__meals__"), viewModel.uiState.value.expandedEvents.mapNotNull { it.agendaIri }.distinct())
        assertTrue(viewModel.uiState.value.agendas.none { it.name == "Repas" })
    }

    /** MAG-718: a scheduled task is on its scheduled day, not its due day; at its time when it has one. */
    @Test
    fun `the day view holds the tasks scheduled that day, at their time or as day items, not those only due then`() = runTest {
        val atSix = Task(id = "01SIX", title = "Appeler le garage", dueDate = "2026-06-20", scheduledDate = "2026-06-15", scheduledMoment = "time", scheduledTime = "18:00", reminders = listOf(0))
        val evening = Task(id = "01EVE", title = "Préparer le weekend", scheduledDate = "2026-06-15", scheduledMoment = "evening")
        val dueOnly = Task(id = "01DUE", title = "Payer la cantine", dueDate = "2026-06-15")
        val otherDay = Task(id = "01OTH", title = "Tondre", dueDate = "2026-06-15", scheduledDate = "2026-06-16", scheduledMoment = "morning")
        stubRepositories(tasks = listOf(atSix, evening, dueOnly, otherDay))

        val viewModel = createViewModel()
        advanceUntilIdle()
        viewModel.setViewType(CalendarViewType.DAY)
        viewModel.navigateToDate(java.time.LocalDate.of(2026, 6, 15))
        advanceUntilIdle()

        val shown = viewModel.uiState.value.expandedEvents.associateBy { it.id }
        assertEquals(setOf("01SIX", "01EVE"), shown.keys)
        // 18:00 in Paris, summer time: 16:00 UTC, half an hour long without an estimate.
        assertEquals("2026-06-15T16:00:00Z", shown.getValue("01SIX").startAt)
        assertEquals("2026-06-15T16:30:00Z", shown.getValue("01SIX").endAt)
        assertEquals("Appeler le garage", shown.getValue("01SIX").summary)
        assertTrue(shown.getValue("01EVE").allDay)
        assertEquals(java.time.LocalDate.of(2026, 6, 15), shown.getValue("01EVE").startDate)
        assertEquals("Soir : Préparer le weekend", shown.getValue("01EVE").summary)
        assertEquals(setOf("__tasks__"), shown.values.mapNotNull { it.agendaIri }.toSet())
    }

    /** MAG-820: the modules' agendas are lines of the filter and give their layers their colour and name. */
    @Test
    fun `module agendas are listed and enabled`() = runTest {
        stubRepositories()
        val viewModel = createViewModel()
        advanceUntilIdle()

        cachedModuleAgendas.value = listOf(
            Agenda(id = "T", name = "Tâches", color = "#E8A9D9", module = "tasks"),
            Agenda(id = "S", name = "Santé", color = "#FF8A80", module = "health"),
        )
        advanceUntilIdle()

        assertEquals(listOf("Tâches", "Santé"), viewModel.uiState.value.moduleAgendas.map { it.name })
        assertTrue(viewModel.uiState.value.enabledAgendas.containsAll(listOf("T", "S")))
        assertTrue(viewModel.uiState.value.agendas.isEmpty())
    }

    @Test
    fun `tasks layer takes the tasks agenda colour and name`() = runTest {
        val task = Task(id = "01T", title = "Appeler", scheduledDate = "2026-06-15", scheduledMoment = "evening")
        stubRepositories(tasks = listOf(task))
        cachedModuleAgendas.value = listOf(Agenda(id = "T", name = "À faire", color = "#123456", module = "tasks"))

        val viewModel = createViewModel()
        advanceUntilIdle()
        viewModel.setViewType(CalendarViewType.DAY)
        viewModel.navigateToDate(java.time.LocalDate.of(2026, 6, 15))
        advanceUntilIdle()

        val shown = viewModel.uiState.value.expandedEvents.single()
        assertEquals("T", shown.agendaIri)
        assertEquals("#123456", shown.agendaColor)
        assertEquals("À faire", shown.agendaName)
        assertEquals("tasks", viewModel.layerOf(shown.agendaIri))
    }

    @Test
    fun `unticking tasks agenda hides scheduled tasks`() = runTest {
        val task = Task(id = "01T", title = "Appeler", scheduledDate = "2026-06-15", scheduledMoment = "evening")
        stubRepositories(tasks = listOf(task))
        cachedModuleAgendas.value = listOf(Agenda(id = "T", name = "Tâches", color = "#E8A9D9", module = "tasks"))

        val viewModel = createViewModel()
        advanceUntilIdle()
        viewModel.setViewType(CalendarViewType.DAY)
        viewModel.navigateToDate(java.time.LocalDate.of(2026, 6, 15))
        advanceUntilIdle()
        assertEquals(1, viewModel.uiState.value.expandedEvents.size)

        viewModel.toggleAgenda("T")
        assertTrue(viewModel.uiState.value.expandedEvents.isEmpty())
        viewModel.toggleAgenda("T")
        assertEquals(1, viewModel.uiState.value.expandedEvents.size)
    }

    @Test
    fun `health events show once its agenda is known`() = runTest {
        val session = Event(id = "H1", summary = "Séance", startAt = "2026-06-15T10:00:00Z", endAt = "2026-06-15T11:00:00Z", agenda = "/api/agendas/H")
        stubRepositories(events = listOf(session))

        val viewModel = createViewModel()
        advanceUntilIdle()
        viewModel.setViewType(CalendarViewType.DAY)
        viewModel.navigateToDate(java.time.LocalDate.of(2026, 6, 15))
        advanceUntilIdle()
        assertTrue(viewModel.uiState.value.expandedEvents.isEmpty())

        cachedModuleAgendas.value = listOf(Agenda(id = "H", name = "Santé", color = "#FF8A80", module = "health"))
        advanceUntilIdle()

        assertEquals(listOf("Séance"), viewModel.uiState.value.expandedEvents.map { it.summary })
    }

    /** MAG-382: a day is its dates. The 14th's event, which midnight UTC used to drag into the 15th, stays on the 14th. */
    @Test
    fun `the day view holds the all-day events of its date only, and the meals as dates`() = runTest {
        val birthday = Event(id = "01BDAY", summary = "Anniversaire", allDay = true, startDate = "2026-06-15", endDate = "2026-06-16")
        val dayBefore = Event(id = "01EVE", summary = "Veille", allDay = true, startDate = "2026-06-14", endDate = "2026-06-15")
        stubRepositories(events = listOf(birthday, dayBefore))
        coEvery { mealRepository.getMeals(any(), any()) } returns Result.success(listOf(dinner))

        val viewModel = createViewModel()
        advanceUntilIdle()
        viewModel.setViewType(com.maggie.app.ui.screens.fullcalendar.CalendarViewType.DAY)
        viewModel.navigateToDate(java.time.LocalDate.of(2026, 6, 15))
        advanceUntilIdle()

        val shown = viewModel.uiState.value.expandedEvents
        assertEquals(listOf("01BDAY", "01MEAL"), shown.map { it.id }.sorted())
        val day = java.time.LocalDate.of(2026, 6, 15)
        for (event in shown) {
            assertEquals(event.id, day, event.startDate)
            assertEquals(event.id, day.plusDays(1), event.endDate)
            assertNull(event.id, event.startAt)
        }
    }

    @Test
    fun `unticking Repas hides the meals and leaves the events`() = runTest {
        stubRepositories(events = listOf(event))
        coEvery { mealRepository.getMeals(any(), any()) } returns Result.success(listOf(dinner))
        val viewModel = createViewModel()
        advanceUntilIdle()
        viewModel.navigateToDate(java.time.LocalDate.of(2026, 6, 15))
        advanceUntilIdle()

        viewModel.toggleMeals()

        assertFalse(viewModel.uiState.value.mealsEnabled)
        assertEquals(listOf("Dentiste"), viewModel.uiState.value.expandedEvents.map { it.summary })

        viewModel.toggleMeals()

        assertTrue(viewModel.uiState.value.mealsEnabled)
        assertEquals(2, viewModel.uiState.value.expandedEvents.size)
    }

    private val june15 = java.time.LocalDate.of(2026, 6, 15)
    private val juneNoon = Clock.fixed(Instant.parse("2026-06-15T10:00:00Z"), ZoneOffset.UTC)
    private fun proaction(
        id: String = "01PRO",
        summary: String = "Rappel école",
        startAt: String = "2026-06-15T08:30:00+02:00",
        executionStatus: String = Proaction.STATUS_PENDING,
    ) = Proaction(
        id = id,
        summary = summary,
        startAt = startAt,
        endAt = java.time.OffsetDateTime.parse(startAt).plusMinutes(5).toString(),
        prompt = "Rappelle de déposer Tom à l'école",
        executionStatus = executionStatus,
    )

    private fun TestScope.openJune(clock: Clock = juneNoon): FullCalendarViewModel {
        val viewModel = createViewModel(clock = clock)
        advanceUntilIdle()
        viewModel.navigateToDate(june15)
        advanceUntilIdle()
        return viewModel
    }

    @Test
    fun `the proactions of the visible range are read and drawn as timed events of the Maggie line`() = runTest {
        stubRepositories(events = listOf(event))
        coEvery { proactionRepository.getProactions(any(), any()) } returns Result.success(listOf(proaction()))

        val viewModel = openJune()

        val range = DateRanges.periodOfMonthGrid(june15).asRange()
        coVerify { proactionRepository.getProactions(range.start.toString(), range.end.toString()) }
        val drawn = viewModel.uiState.value.expandedEvents.single { it.agendaIri == "__proactions__" }
        assertEquals("01PRO", drawn.id)
        assertEquals("08:30 Rappel école", drawn.summary)
        assertEquals("#7C4DFF", drawn.agendaColor)
        assertEquals("Maggie", drawn.agendaName)
        assertFalse(drawn.allDay)
        assertEquals("2026-06-15T06:30:00Z", drawn.startAt)
        assertEquals("2026-06-15T06:35:00Z", drawn.endAt)
        assertTrue("Dentiste" in viewModel.uiState.value.expandedEvents.map { it.summary })
    }

    @Test
    fun `a past run shows a tick when completed and a warning when failed, a pending or future one nothing`() = runTest {
        stubRepositories()
        coEvery { proactionRepository.getProactions(any(), any()) } returns Result.success(
            listOf(
                proaction(id = "01DONE", summary = "Faite", startAt = "2026-06-14T08:30:00+02:00", executionStatus = Proaction.STATUS_COMPLETED),
                proaction(id = "01FAIL", summary = "Ratée", startAt = "2026-06-14T09:30:00+02:00", executionStatus = Proaction.STATUS_FAILED),
                proaction(id = "01LATE", summary = "Attend", startAt = "2026-06-14T10:30:00+02:00", executionStatus = Proaction.STATUS_PENDING),
                proaction(id = "01NEXT", summary = "Demain", startAt = "2026-06-16T08:30:00+02:00", executionStatus = Proaction.STATUS_COMPLETED),
            ),
        )

        val viewModel = openJune()

        val summaries = viewModel.uiState.value.expandedEvents.associate { it.id to it.summary }
        assertEquals("08:30 Faite ✓", summaries["01DONE"])
        assertEquals("09:30 Ratée ⚠", summaries["01FAIL"])
        assertEquals("10:30 Attend", summaries["01LATE"])
        assertEquals("08:30 Demain", summaries["01NEXT"])
    }

    @Test
    fun `unticking Maggie hides the proactions and leaves the events, ticking it brings them back`() = runTest {
        stubRepositories(events = listOf(event))
        coEvery { proactionRepository.getProactions(any(), any()) } returns Result.success(listOf(proaction()))
        val viewModel = openJune()

        viewModel.toggleProactions()

        assertFalse(viewModel.uiState.value.proactionsEnabled)
        assertEquals(listOf("Dentiste"), viewModel.uiState.value.expandedEvents.map { it.summary })

        viewModel.toggleProactions()

        assertTrue(viewModel.uiState.value.proactionsEnabled)
        assertEquals(2, viewModel.uiState.value.expandedEvents.size)
    }

    @Test
    fun `a proaction outside the visible range is not drawn`() = runTest {
        stubRepositories()
        coEvery { proactionRepository.getProactions(any(), any()) } returns
            Result.success(listOf(proaction(startAt = "2026-08-15T08:30:00+02:00")))

        val viewModel = openJune()

        assertTrue(viewModel.uiState.value.expandedEvents.isEmpty())
    }

    @Test
    fun `moving to another range reads the proactions of that range`() = runTest {
        stubRepositories()
        val viewModel = openJune()

        viewModel.setViewType(CalendarViewType.DAY)
        advanceUntilIdle()

        val day = DateRanges.periodOfDate(june15).asRange()
        coVerify { proactionRepository.getProactions(day.start.toString(), day.end.toString()) }
    }

    @Test
    fun `a slow reply for a range the user has left does not replace the proactions on screen`() = runTest {
        stubRepositories()
        val juneReplies = CompletableDeferred<Unit>()
        val juneRange = DateRanges.periodOfMonthGrid(june15).asRange()
        coEvery { proactionRepository.getProactions(juneRange.start.toString(), juneRange.end.toString()) } coAnswers {
            juneReplies.await()
            Result.success(listOf(proaction(summary = "Juin")))
        }
        val julyRange = DateRanges.periodOfMonthGrid(java.time.LocalDate.of(2026, 7, 15)).asRange()
        coEvery { proactionRepository.getProactions(julyRange.start.toString(), julyRange.end.toString()) } returns
            Result.success(listOf(proaction(id = "01JULY", summary = "Juillet", startAt = "2026-07-15T08:30:00+02:00")))
        val viewModel = createViewModel(clock = juneNoon)
        advanceUntilIdle()

        viewModel.navigateToDate(june15)
        advanceUntilIdle()
        viewModel.navigateToDate(java.time.LocalDate.of(2026, 7, 15))
        advanceUntilIdle()
        juneReplies.complete(Unit)
        advanceUntilIdle()

        assertEquals(listOf("08:30 Juillet"), viewModel.uiState.value.expandedEvents.map { it.summary })
    }

    @Test
    fun `a proactions failure is reported and keeps the user's own calendar`() = runTest {
        stubRepositories(events = listOf(event), agendas = listOf(work))
        coEvery { proactionRepository.getProactions(any(), any()) } returns Result.failure(RuntimeException("proactions down"))

        val viewModel = openJune()

        val state = viewModel.uiState.value
        assertEquals("proactions down", state.error)
        assertEquals(listOf("Work"), state.agendas.map { it.name })
        assertEquals(listOf("Dentiste"), state.expandedEvents.map { it.summary })
        assertFalse(state.isLoading)
    }

    @Test
    fun `moving a proaction patches its start as an instant, then reads the range again`() = runTest {
        stubRepositories()
        var onServer = proaction()
        coEvery { proactionRepository.getProactions(any(), any()) } answers { Result.success(listOf(onServer)) }
        coEvery { proactionRepository.move("01PRO", any()) } answers {
            onServer = proaction(startAt = "2026-06-16T09:15:00+02:00")
            Result.success(Unit)
        }
        val viewModel = openJune()
        assertEquals(listOf("08:30 Rappel école"), viewModel.uiState.value.expandedEvents.map { it.summary })

        viewModel.moveProaction("01PRO", Instant.parse("2026-06-16T07:15:00Z"))
        advanceUntilIdle()

        coVerify(exactly = 1) { proactionRepository.move("01PRO", "2026-06-16T07:15:00Z") }
        val moved = viewModel.uiState.value.expandedEvents.single()
        assertEquals("09:15 Rappel école", moved.summary)
        assertEquals("2026-06-16T07:15:00Z", moved.startAt)
    }

    @Test
    fun `a move the API refuses is reported and the proaction stays where it was`() = runTest {
        stubRepositories()
        coEvery { proactionRepository.getProactions(any(), any()) } returns Result.success(listOf(proaction()))
        coEvery { proactionRepository.move(any(), any()) } returns Result.failure(RuntimeException("move refused"))
        val viewModel = openJune()

        viewModel.moveProaction("01PRO", Instant.parse("2026-06-16T07:15:00Z"))
        advanceUntilIdle()

        assertEquals("move refused", viewModel.uiState.value.error)
        assertEquals(listOf("08:30 Rappel école"), viewModel.uiState.value.expandedEvents.map { it.summary })
    }

    @Test
    fun `deleting a proaction removes it from the agenda`() = runTest {
        stubRepositories(events = listOf(event))
        var onServer = listOf(proaction())
        coEvery { proactionRepository.getProactions(any(), any()) } answers { Result.success(onServer) }
        coEvery { proactionRepository.delete("01PRO") } answers {
            onServer = emptyList()
            Result.success(Unit)
        }
        val viewModel = openJune()
        assertEquals(2, viewModel.uiState.value.expandedEvents.size)

        viewModel.deleteProaction("01PRO")
        advanceUntilIdle()

        coVerify(exactly = 1) { proactionRepository.delete("01PRO") }
        assertEquals(listOf("Dentiste"), viewModel.uiState.value.expandedEvents.map { it.summary })
        assertTrue(viewModel.uiState.value.proactions.isEmpty())
        assertNull(viewModel.uiState.value.error)
    }

    @Test
    fun `a delete the API refuses is reported and the proaction stays`() = runTest {
        stubRepositories()
        coEvery { proactionRepository.getProactions(any(), any()) } returns Result.success(listOf(proaction()))
        coEvery { proactionRepository.delete(any()) } returns Result.failure(RuntimeException("delete refused"))
        val viewModel = openJune()

        viewModel.deleteProaction("01PRO")
        advanceUntilIdle()

        assertEquals("delete refused", viewModel.uiState.value.error)
        assertEquals(listOf("08:30 Rappel école"), viewModel.uiState.value.expandedEvents.map { it.summary })
    }

    private fun series(id: String = "01SER", startAt: String = "2026-05-29T18:00:00+02:00") =
        proaction(id = id, summary = "Rappel hebdo", startAt = startAt).copy(rrule = "FREQ=WEEKLY;BYDAY=FR")

    private fun instance(
        status: String = "confirmed",
        original: String = "2026-06-12T18:00:00+02:00",
        startAt: String = original,
        executionStatus: String = Proaction.STATUS_PENDING,
    ) = proaction(id = "01INST", summary = "Rappel hebdo", startAt = startAt, executionStatus = executionStatus)
        .copy(recurringEvent = "/api/proactions/01SER", originalStartAt = original, status = status)

    private fun drawn(viewModel: FullCalendarViewModel) =
        viewModel.uiState.value.expandedEvents.filter { it.agendaIri == "__proactions__" }

    @Test
    fun `a series of proactions that started before the range is read with the range`() = runTest {
        stubRepositories()
        coEvery { proactionRepository.getProactions(any(), any()) } returns Result.success(listOf(series(startAt = "2026-01-02T18:00:00+01:00")))

        val viewModel = openJune()

        val range = DateRanges.periodOfMonthGrid(june15).asRange()
        coVerify { proactionRepository.getProactions(range.start.toString(), range.end.toString()) }
        assertTrue(drawn(viewModel).isNotEmpty())
    }

    @Test
    fun `a weekly series of proactions is drawn at each occurrence of the range`() = runTest {
        stubRepositories()
        coEvery { proactionRepository.getProactions(any(), any()) } returns Result.success(listOf(series()))

        val viewModel = openJune()

        val events = drawn(viewModel)
        assertEquals(listOf("2026-06-05", "2026-06-12", "2026-06-19", "2026-06-26"), events.map { it.startAt!!.take(10) })
        assertTrue(events.all { it.summary == "18:00 Rappel hebdo" && it.agendaName == "Maggie" })
        assertEquals("01SER__2026-06-12T16:00:00Z", events[1].id)
        assertEquals("2026-06-12T16:05:00Z", events[1].endAt)
    }

    @Test
    fun `an instance replaces its occurrence and a cancelled one is not drawn`() = runTest {
        stubRepositories()
        val done = instance(executionStatus = Proaction.STATUS_COMPLETED)
        val cancelled = instance(original = "2026-06-19T18:00:00+02:00", status = "cancelled").copy(id = "01CANC")
        val moved = instance(original = "2026-06-26T18:00:00+02:00", startAt = "2026-06-27T09:00:00+02:00").copy(id = "01MOVED")
        coEvery { proactionRepository.getProactions(any(), any()) } returns Result.success(listOf(series(), done, cancelled, moved))

        val viewModel = openJune()

        val summaries = drawn(viewModel).associate { it.startAt!!.take(16) to it.summary }
        assertEquals("18:00 Rappel hebdo ✓", summaries["2026-06-12T16:00"])
        assertEquals(1, drawn(viewModel).count { it.startAt!!.startsWith("2026-06-12") })
        assertFalse("2026-06-19T16:00" in summaries)
        assertFalse("2026-06-26T16:00" in summaries)
        assertEquals("09:00 Rappel hebdo", summaries["2026-06-27T07:00"])
    }

    @Test
    fun `moving an occurrence of a series files its exception and leaves the series`() = runTest {
        stubRepositories()
        coEvery { proactionRepository.getProactions(any(), any()) } returns Result.success(listOf(series()))
        coEvery { proactionRepository.moveOccurrence(any(), any(), any()) } returns Result.success(Unit)
        val viewModel = openJune()

        viewModel.moveProaction("01SER__2026-06-19T16:00:00Z", Instant.parse("2026-06-20T07:15:00Z"))
        advanceUntilIdle()

        coVerify(exactly = 1) { proactionRepository.moveOccurrence(match { it.id == "01SER" }, "2026-06-19T16:00:00Z", "2026-06-20T07:15:00Z") }
        coVerify(exactly = 0) { proactionRepository.move(any(), any()) }
    }

    @Test
    fun `deleting this occurrence files a cancelled exception and the next one stays`() = runTest {
        stubRepositories()
        var onServer = listOf(series())
        coEvery { proactionRepository.getProactions(any(), any()) } answers { Result.success(onServer) }
        coEvery { proactionRepository.cancelOccurrence(any(), any()) } answers {
            onServer = listOf(series(), instance(original = "2026-06-19T18:00:00+02:00", status = "cancelled"))
            Result.success(Unit)
        }
        val viewModel = openJune()

        viewModel.deleteProaction("01SER__2026-06-19T16:00:00Z", RecurrenceAction.THIS)
        advanceUntilIdle()

        coVerify(exactly = 1) { proactionRepository.cancelOccurrence(match { it.id == "01SER" }, "2026-06-19T16:00:00Z") }
        coVerify(exactly = 0) { proactionRepository.delete(any()) }
        val days = drawn(viewModel).map { it.startAt!!.take(10) }
        assertFalse("2026-06-19" in days)
        assertTrue("2026-06-26" in days)
    }

    @Test
    fun `deleting all of a series deletes the series`() = runTest {
        stubRepositories()
        var onServer = listOf(series())
        coEvery { proactionRepository.getProactions(any(), any()) } answers { Result.success(onServer) }
        coEvery { proactionRepository.delete("01SER") } answers {
            onServer = emptyList()
            Result.success(Unit)
        }
        val viewModel = openJune()

        viewModel.deleteProaction("01SER__2026-06-19T16:00:00Z", RecurrenceAction.ALL)
        advanceUntilIdle()

        coVerify(exactly = 1) { proactionRepository.delete("01SER") }
        coVerify(exactly = 0) { proactionRepository.cancelOccurrence(any(), any()) }
        assertTrue(drawn(viewModel).isEmpty())
    }

    @Test
    fun `the sheet of an occurrence opens on the series at the time of the occurrence`() = runTest {
        stubRepositories()
        coEvery { proactionRepository.getProactions(any(), any()) } returns Result.success(listOf(series()))
        val viewModel = openJune()

        val opened = viewModel.proactionFor("01SER__2026-06-19T16:00:00Z")!!

        assertEquals("2026-06-19T16:00:00Z", opened.startAt)
        assertEquals(Proaction.STATUS_PENDING, opened.executionStatus)
        assertTrue(viewModel.isOccurrence("01SER__2026-06-19T16:00:00Z"))
        assertFalse(viewModel.isOccurrence("01SER"))
    }

    @Test
    fun `a proaction pushed on Mercure reloads the proactions and not the period`() = runTest {
        stubRepositories()
        val topics = mercureTopics()
        var onServer = emptyList<Proaction>()
        coEvery { proactionRepository.getProactions(any(), any()) } answers { Result.success(onServer) }
        val viewModel = openJune()
        assertTrue(viewModel.uiState.value.expandedEvents.isEmpty())
        val periodReads = 2

        onServer = listOf(proaction())
        topics.getValue(MercureTopics.PROACTIONS).emit(MercureEvent())
        advanceTimeBy(600)

        assertEquals(listOf("08:30 Rappel école"), viewModel.uiState.value.expandedEvents.map { it.summary })
        coVerify(exactly = periodReads) { eventRepository.loadPeriod(any(), any()) }
    }

    @Test
    fun `a module view reads no proaction`() = runTest {
        val viewModel = createViewModel(module = "cookbook")
        advanceUntilIdle()
        viewModel.navigateToDate(june15)
        advanceUntilIdle()

        coVerify(exactly = 0) { proactionRepository.getProactions(any(), any()) }
        assertTrue(viewModel.uiState.value.expandedEvents.isEmpty())
    }

    @Test
    fun `moving to another range fetches the meals of that range`() = runTest {
        stubRepositories()
        val viewModel = createViewModel()
        advanceUntilIdle()

        viewModel.navigateToDate(java.time.LocalDate.of(2026, 6, 15))
        advanceUntilIdle()

        coVerify { mealRepository.getMeals("2026-06-01", "2026-06-30") }

        viewModel.setViewType(CalendarViewType.WEEK)
        advanceUntilIdle()

        coVerify { mealRepository.getMeals("2026-06-15", "2026-06-21") }
    }

    @Test
    fun `a module view shows its meals only and reads nothing of the user's calendar`() = runTest {
        coEvery { mealRepository.getMeals(any(), any()) } returns Result.success(listOf(dinner))

        val viewModel = createViewModel(module = "cookbook")
        advanceUntilIdle()
        viewModel.navigateToDate(java.time.LocalDate.of(2026, 6, 15))
        advanceUntilIdle()

        assertEquals(listOf("Dîner: Gratin"), viewModel.uiState.value.expandedEvents.map { it.summary })
        assertTrue(viewModel.uiState.value.agendas.isEmpty())
        coVerify(exactly = 0) { agendaRepository.loadAgendas(any()) }
        coVerify(exactly = 0) { eventRepository.loadPeriod(any(), any()) }
        coVerify(exactly = 0) { taskRepository.refreshTasks() }
    }

    @Test
    fun `a meals failure is reported and keeps the calendar`() = runTest {
        stubRepositories(events = listOf(event))
        val viewModel = createViewModel()
        advanceUntilIdle()
        coEvery { mealRepository.getMeals(any(), any()) } returns Result.failure(RuntimeException("meals down"))

        viewModel.navigateToDate(java.time.LocalDate.of(2026, 6, 15))
        advanceUntilIdle()

        assertEquals("meals down", viewModel.uiState.value.error)
    }

    @Test
    fun `a meals failure on refresh keeps the agendas and the events of the user`() = runTest {
        stubRepositories(events = listOf(event), agendas = listOf(Agenda(id = "01WORK", name = "Work", color = "#FF0000")))
        coEvery { mealRepository.getMeals(any(), any()) } returns Result.failure(RuntimeException("meals down"))

        val viewModel = createViewModel()
        advanceUntilIdle()

        val state = viewModel.uiState.value
        assertEquals(listOf("Work"), state.agendas.map { it.name })
        assertFalse(state.isLoading)
        assertEquals("meals down", state.error)
    }

    @Test
    fun `a slow reply for a range the user has left does not replace the meals on screen`() = runTest {
        val june = Meal(id = "01JUNE", summary = "Juin", date = "2026-06-15", slot = MealSlot.DINNER)
        val july = Meal(id = "01JULY", summary = "Juillet", date = "2026-07-15", slot = MealSlot.DINNER)
        val juneReplies = CompletableDeferred<Unit>()
        coEvery { mealRepository.getMeals("2026-06-01", "2026-06-30") } coAnswers {
            juneReplies.await()
            Result.success(listOf(june))
        }
        coEvery { mealRepository.getMeals("2026-07-01", "2026-07-31") } returns Result.success(listOf(july))
        val viewModel = createViewModel(module = "cookbook")
        advanceUntilIdle()

        viewModel.navigateToDate(java.time.LocalDate.of(2026, 6, 15))
        advanceUntilIdle()
        viewModel.navigateToDate(java.time.LocalDate.of(2026, 7, 15))
        advanceUntilIdle()
        juneReplies.complete(Unit)
        advanceUntilIdle()

        assertEquals(listOf("Dîner: Juillet"), viewModel.uiState.value.expandedEvents.map { it.summary })
    }

    @Test
    fun `a module view fetches the meals of the range it moves to`() = runTest {
        val viewModel = createViewModel(module = "cookbook")
        advanceUntilIdle()

        viewModel.navigateToDate(java.time.LocalDate.of(2026, 6, 15))
        advanceUntilIdle()
        viewModel.setViewType(CalendarViewType.WEEK)
        advanceUntilIdle()

        coVerify { mealRepository.getMeals("2026-06-01", "2026-06-30") }
        coVerify { mealRepository.getMeals("2026-06-15", "2026-06-21") }
        coVerify(exactly = 0) { eventRepository.loadPeriod(any(), any()) }
    }

    private val work = Agenda(id = "01WORK", name = "Work", color = "#FF0000")
    private val home = Agenda(id = "01HOME", name = "Home", color = "#00FF00")

    private fun preferenceOf(view: String = "month", agendaIds: List<String> = emptyList()) =
        UserPreference(defaultCalendarView = view, enabledAgendaIds = agendaIds)

    @Test
    fun `starts on the month view and every agenda when no preference was saved`() = runTest {
        stubRepositories(agendas = listOf(work, home))
        preference.value = preferenceOf()

        val viewModel = createViewModel()
        advanceUntilIdle()

        assertEquals(CalendarViewType.MONTH, viewModel.uiState.value.viewType)
        assertEquals(setOf("01WORK", "01HOME"), viewModel.uiState.value.enabledAgendas)
    }

    @Test
    fun `default view week is applied as the initial view`() = runTest {
        stubRepositories()
        preference.value = preferenceOf(view = "week")

        val viewModel = createViewModel()
        advanceUntilIdle()

        assertEquals(CalendarViewType.WEEK, viewModel.uiState.value.viewType)
    }

    @Test
    fun `default view day is applied as the initial view`() = runTest {
        stubRepositories()
        preference.value = preferenceOf(view = "day")

        val viewModel = createViewModel()
        advanceUntilIdle()

        assertEquals(CalendarViewType.DAY, viewModel.uiState.value.viewType)
    }

    @Test
    fun `default view month is applied as the initial view`() = runTest {
        stubRepositories()
        preference.value = preferenceOf(view = "month")

        val viewModel = createViewModel()
        advanceUntilIdle()

        assertEquals(CalendarViewType.MONTH, viewModel.uiState.value.viewType)
    }

    @Test
    fun `an unknown default view falls back to month`() = runTest {
        stubRepositories()
        preference.value = preferenceOf(view = "agenda")

        val viewModel = createViewModel()
        advanceUntilIdle()

        assertEquals(CalendarViewType.MONTH, viewModel.uiState.value.viewType)
    }

    @Test
    fun `enabled agenda ids saved as IRIs filter the initial agendas`() = runTest {
        stubRepositories(agendas = listOf(work, home))
        preference.value = preferenceOf(agendaIds = listOf("/api/agendas/01HOME"))

        val viewModel = createViewModel()
        advanceUntilIdle()

        assertEquals(setOf("01HOME"), viewModel.uiState.value.enabledAgendas)
    }

    @Test
    fun `enabled agenda ids saved as bare ids filter the initial agendas`() = runTest {
        stubRepositories(agendas = listOf(work, home))
        preference.value = preferenceOf(agendaIds = listOf("01WORK"))

        val viewModel = createViewModel()
        advanceUntilIdle()

        assertEquals(setOf("01WORK"), viewModel.uiState.value.enabledAgendas)
    }

    @Test
    fun `an empty list of enabled agendas means every agenda`() = runTest {
        stubRepositories(agendas = listOf(work, home))
        preference.value = preferenceOf(agendaIds = emptyList())

        val viewModel = createViewModel()
        advanceUntilIdle()

        assertEquals(setOf("01WORK", "01HOME"), viewModel.uiState.value.enabledAgendas)
    }

    @Test
    fun `enabled agenda ids matching no agenda fall back to every agenda`() = runTest {
        stubRepositories(agendas = listOf(work, home))
        preference.value = preferenceOf(agendaIds = listOf("/api/agendas/01GONE"))

        val viewModel = createViewModel()
        advanceUntilIdle()

        assertEquals(setOf("01WORK", "01HOME"), viewModel.uiState.value.enabledAgendas)
    }

    @Test
    fun `preferences arriving after the agendas narrow the initial state`() = runTest {
        stubRepositories(agendas = listOf(work, home))
        val viewModel = createViewModel()
        advanceUntilIdle()
        assertEquals(setOf("01WORK", "01HOME"), viewModel.uiState.value.enabledAgendas)

        preference.value = preferenceOf(view = "day", agendaIds = listOf("01WORK"))
        advanceUntilIdle()

        assertEquals(CalendarViewType.DAY, viewModel.uiState.value.viewType)
        assertEquals(setOf("01WORK"), viewModel.uiState.value.enabledAgendas)
    }

    @Test
    fun `agendas arriving after the preferences are filtered the same way`() = runTest {
        val agendas = CompletableDeferred<Result<List<Agenda>>>()
        stubRepositories()
        coEvery { agendaRepository.loadAgendas(any()) } coAnswers { agendas.await() }
        preference.value = preferenceOf(agendaIds = listOf("01HOME"))

        val viewModel = createViewModel()
        advanceUntilIdle()
        agendas.complete(Result.success(listOf(work, home)))
        advanceUntilIdle()

        assertEquals(setOf("01HOME"), viewModel.uiState.value.enabledAgendas)
    }

    @Test
    fun `fetches the preferences itself when the repository holds none`() = runTest {
        stubRepositories(agendas = listOf(work, home))
        coEvery { userPreferenceRepository.refresh() } coAnswers {
            val pref = preferenceOf(view = "week", agendaIds = listOf("01WORK"))
            preference.value = pref
            Result.success(pref)
        }

        val viewModel = createViewModel()
        advanceUntilIdle()

        coVerify(exactly = 1) { userPreferenceRepository.refresh() }
        assertEquals(CalendarViewType.WEEK, viewModel.uiState.value.viewType)
        assertEquals(setOf("01WORK"), viewModel.uiState.value.enabledAgendas)
    }

    @Test
    fun `does not fetch the preferences again when the repository already holds them`() = runTest {
        stubRepositories()
        preference.value = preferenceOf(view = "week")

        createViewModel()
        advanceUntilIdle()

        coVerify(exactly = 0) { userPreferenceRepository.refresh() }
    }

    @Test
    fun `a failing preferences request keeps the defaults`() = runTest {
        stubRepositories(agendas = listOf(work, home))
        coEvery { userPreferenceRepository.refresh() } throws RuntimeException("boom")

        val viewModel = createViewModel()
        advanceUntilIdle()

        val state = viewModel.uiState.value
        assertEquals(CalendarViewType.MONTH, state.viewType)
        assertEquals(setOf("01WORK", "01HOME"), state.enabledAgendas)
        assertNull(state.error)
        assertFalse(state.isLoading)
    }

    @Test
    fun `a view chosen before the preferences arrive is kept`() = runTest {
        stubRepositories(agendas = listOf(work, home))
        val viewModel = createViewModel()
        advanceUntilIdle()

        viewModel.setViewType(CalendarViewType.WEEK)
        preference.value = preferenceOf(view = "day")
        advanceUntilIdle()

        assertEquals(CalendarViewType.WEEK, viewModel.uiState.value.viewType)
    }

    @Test
    fun `an agenda toggled before the preferences arrive is kept`() = runTest {
        stubRepositories(agendas = listOf(work, home))
        val viewModel = createViewModel()
        advanceUntilIdle()

        viewModel.toggleAgenda("01HOME")
        preference.value = preferenceOf(agendaIds = listOf("01HOME"))
        advanceUntilIdle()

        assertEquals(setOf("01WORK"), viewModel.uiState.value.enabledAgendas)
    }

    @Test
    fun `preferences saved later do not override the initial state again`() = runTest {
        stubRepositories(agendas = listOf(work, home))
        preference.value = preferenceOf(view = "week", agendaIds = listOf("01WORK"))
        val viewModel = createViewModel()
        advanceUntilIdle()

        viewModel.setViewType(CalendarViewType.DAY)
        viewModel.toggleAgenda("01HOME")
        preference.value = preferenceOf(view = "month", agendaIds = listOf("01HOME"))
        advanceUntilIdle()

        assertEquals(CalendarViewType.DAY, viewModel.uiState.value.viewType)
        assertEquals(setOf("01WORK", "01HOME"), viewModel.uiState.value.enabledAgendas)
    }

    @Test
    fun `togglePeriods flips showPeriods`() = runTest {
        stubRepositories()
        val viewModel = createViewModel()
        advanceUntilIdle()
        assertTrue(viewModel.uiState.value.showPeriods)

        viewModel.togglePeriods()
        assertFalse(viewModel.uiState.value.showPeriods)
        viewModel.togglePeriods()
        assertTrue(viewModel.uiState.value.showPeriods)
    }

    @Test
    fun `toggleAgenda saves the hidden agenda`() = runTest {
        stubRepositories(agendas = listOf(work, home))
        val viewModel = createViewModel()
        advanceUntilIdle()

        viewModel.toggleAgenda("01HOME")
        advanceUntilIdle()

        assertEquals(setOf("01HOME"), visibilityStore.state.value?.hidden)
    }

    @Test
    fun `a stored hidden agenda starts unchecked`() = runTest {
        visibilityStore = com.maggie.app.screentest.FakeCalendarVisibilityStore(CalendarVisibility(setOf("01HOME"), true))
        stubRepositories(agendas = listOf(work, home))
        val viewModel = createViewModel()
        advanceUntilIdle()

        assertEquals(setOf("01WORK"), viewModel.uiState.value.enabledAgendas)
    }

    @Test
    fun `a stored showPeriods false starts unchecked`() = runTest {
        visibilityStore = com.maggie.app.screentest.FakeCalendarVisibilityStore(CalendarVisibility(emptySet(), false))
        stubRepositories(agendas = listOf(work, home))
        val viewModel = createViewModel()
        advanceUntilIdle()

        assertFalse(viewModel.uiState.value.showPeriods)
    }

    @Test
    fun `an agenda unknown to the stored state starts checked`() = runTest {
        visibilityStore = com.maggie.app.screentest.FakeCalendarVisibilityStore(CalendarVisibility(setOf("01GONE"), true))
        stubRepositories(agendas = listOf(work, home))
        val viewModel = createViewModel()
        advanceUntilIdle()

        assertEquals(setOf("01WORK", "01HOME"), viewModel.uiState.value.enabledAgendas)
    }

    @Test
    fun `the account preference applies only when nothing is stored`() = runTest {
        visibilityStore = com.maggie.app.screentest.FakeCalendarVisibilityStore(CalendarVisibility(emptySet(), true))
        stubRepositories(agendas = listOf(work, home))
        preference.value = preferenceOf(agendaIds = listOf("01WORK"))
        val viewModel = createViewModel()
        advanceUntilIdle()

        assertEquals(setOf("01WORK", "01HOME"), viewModel.uiState.value.enabledAgendas)
    }
}
