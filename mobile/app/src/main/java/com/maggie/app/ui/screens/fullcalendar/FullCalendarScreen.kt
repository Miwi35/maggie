package com.maggie.app.ui.screens.fullcalendar

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material.icons.outlined.CloudUpload
import androidx.compose.material.icons.outlined.Sync
import androidx.compose.material3.Checkbox
import androidx.compose.material3.DrawerValue
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import com.maggie.app.data.model.Agenda
import com.maggie.app.data.model.MODULE_AGENT
import com.maggie.app.data.model.MODULE_COOKBOOK
import com.maggie.app.data.model.Period
import com.maggie.app.ui.components.ConfirmDeleteDialog
import com.maggie.app.ui.components.FabModule
import com.maggie.app.ui.components.ModuleFab
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalDrawerSheet
import androidx.compose.material3.ModalNavigationDrawer
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.material3.rememberDrawerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.maggie.app.data.model.ExpandedEvent
import com.maggie.app.ui.UiTags
import com.maggie.app.ui.theme.maggieSurface
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale
import com.maggie.app.ui.uiTagRoot
import kotlinx.coroutines.launch
import org.koin.androidx.compose.koinViewModel

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun FullCalendarScreen(
    viewModel: FullCalendarViewModel = koinViewModel(),
    onCreateEvent: () -> Unit = {},
    onCreateTask: () -> Unit = {},
    onEventClick: (ExpandedEvent) -> Unit = {},
    // A chip of a period (MAG-815) opens its form.
    onPeriodClick: (Period) -> Unit = {},
    // The tasks screen (MAG-408), reached from the options menu of the agenda.
    onOpenTasks: (() -> Unit)? = null,
    // A module's own view (MAG-354): its title replaces the agenda drawer, and nothing is created here.
    moduleTitle: String? = null,
) {
    val uiState by viewModel.uiState.collectAsState()
    val context = LocalContext.current
    var fabExpanded by remember { mutableStateOf(false) }
    var showAgendaCreate by remember { mutableStateOf(false) }
    var showGoogleImport by remember { mutableStateOf(false) }
    var moreMenuExpanded by remember { mutableStateOf(false) }
    var exportMenuAgendaId by remember { mutableStateOf<String?>(null) }
    var deletingAgenda by remember { mutableStateOf<Agenda?>(null) }
    val drawerState = rememberDrawerState(DrawerValue.Closed)
    val scope = rememberCoroutineScope()

    ModalNavigationDrawer(
        drawerState = drawerState,
        gesturesEnabled = moduleTitle == null,
        drawerContent = {
            ModalDrawerSheet {
                Text(
                    text = "Agendas",
                    style = MaterialTheme.typography.titleMedium,
                    modifier = Modifier.padding(horizontal = 20.dp, vertical = 16.dp),
                )

                LazyColumn(modifier = Modifier.weight(1f)) {
                    items(uiState.moduleAgendas, key = { it.id }) { agenda ->
                        val color = try {
                            Color(android.graphics.Color.parseColor(agenda.color))
                        } catch (_: Exception) {
                            MaterialTheme.colorScheme.primary
                        }
                        val tag = when (agenda.module) {
                            MODULE_COOKBOOK -> UiTags.CALENDAR_MEALS_FILTER
                            MODULE_AGENT -> UiTags.CALENDAR_PROACTIONS_FILTER
                            else -> "calendar_module_filter_${agenda.module}"
                        }
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .testTag(tag)
                                .clickable { viewModel.toggleAgenda(agenda.id) }
                                .padding(horizontal = 12.dp, vertical = 2.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Checkbox(
                                checked = agenda.id in uiState.enabledAgendas,
                                onCheckedChange = { viewModel.toggleAgenda(agenda.id) },
                            )
                            Box(
                                modifier = Modifier
                                    .size(12.dp)
                                    .clip(CircleShape)
                                    .background(color),
                            )
                            Spacer(modifier = Modifier.width(8.dp))
                            Text(
                                text = agenda.name,
                                style = MaterialTheme.typography.bodyMedium,
                                modifier = Modifier.weight(1f),
                            )
                        }
                    }
                    item(key = "periods-filter") {
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .testTag(UiTags.CALENDAR_PERIODS_FILTER)
                                .clickable { viewModel.togglePeriods() }
                                .padding(horizontal = 12.dp, vertical = 2.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Checkbox(
                                checked = uiState.showPeriods,
                                onCheckedChange = { viewModel.togglePeriods() },
                            )
                            Text(
                                text = "Périodes",
                                style = MaterialTheme.typography.bodyMedium,
                                modifier = Modifier.weight(1f),
                            )
                        }
                    }
                    items(uiState.agendas) { agenda ->
                        val color = try {
                            Color(android.graphics.Color.parseColor(agenda.color))
                        } catch (_: Exception) {
                            MaterialTheme.colorScheme.primary
                        }
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clickable { viewModel.toggleAgenda(agenda.id) }
                                .padding(horizontal = 12.dp, vertical = 2.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Checkbox(
                                checked = agenda.id in uiState.enabledAgendas,
                                onCheckedChange = { viewModel.toggleAgenda(agenda.id) },
                            )
                            Box(
                                modifier = Modifier
                                    .size(12.dp)
                                    .clip(CircleShape)
                                    .background(color),
                            )
                            Spacer(modifier = Modifier.width(8.dp))
                            Text(
                                text = agenda.name,
                                style = MaterialTheme.typography.bodyMedium,
                                modifier = Modifier.weight(1f),
                            )
                            if (agenda.googleCalendarId != null) {
                                Icon(
                                    Icons.Outlined.Sync,
                                    contentDescription = "Synchro Google",
                                    modifier = Modifier.size(16.dp),
                                    tint = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                                Spacer(modifier = Modifier.width(4.dp))
                            }
                            if (!agenda.isDefault) {
                                IconButton(
                                    onClick = { deletingAgenda = agenda },
                                    modifier = Modifier.size(32.dp),
                                ) {
                                    Icon(
                                        Icons.Default.Delete,
                                        contentDescription = "Supprimer",
                                        modifier = Modifier.size(18.dp),
                                        tint = MaterialTheme.colorScheme.error,
                                    )
                                }
                            }
                            if (agenda.googleCalendarId == null) {
                                IconButton(
                                    onClick = {
                                        exportMenuAgendaId = agenda.id
                                        viewModel.exportToGoogleCalendar(agenda.id)
                                    },
                                    modifier = Modifier.size(32.dp),
                                ) {
                                    Icon(
                                        Icons.Outlined.CloudUpload,
                                        contentDescription = "Exporter vers Google",
                                        modifier = Modifier.size(18.dp),
                                    )
                                }
                            }
                        }
                    }
                }

                HorizontalDivider()

                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(12.dp),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    TextButton(onClick = {
                        showAgendaCreate = true
                        scope.launch { drawerState.close() }
                    }) {
                        Text("+ Agenda")
                    }
                    TextButton(onClick = {
                        showGoogleImport = true
                        viewModel.loadGoogleCalendars()
                        scope.launch { drawerState.close() }
                    }) {
                        Text("Importer Google")
                    }
                }
            }
        },
    ) {
        Scaffold(
            floatingActionButton = {
                if (moduleTitle == null) Column {
                    DropdownMenu(
                        expanded = fabExpanded,
                        onDismissRequest = { fabExpanded = false },
                        modifier = Modifier.uiTagRoot(),
                    ) {
                        DropdownMenuItem(
                            modifier = Modifier.testTag(UiTags.CALENDAR_CREATE_EVENT),
                            text = { Text("Événement") },
                            onClick = {
                                fabExpanded = false
                                onCreateEvent()
                            },
                        )
                        DropdownMenuItem(
                            text = { Text("Tâche") },
                            onClick = {
                                fabExpanded = false
                                onCreateTask()
                            },
                        )
                    }
                    ModuleFab(FabModule.AGENDA, "Créer", onClick = { fabExpanded = !fabExpanded }, tag = UiTags.CALENDAR_CREATE)
                }
            },
        ) { padding ->
            PullToRefreshBox(
                isRefreshing = uiState.isLoading,
                onRefresh = { viewModel.refresh() },
                modifier = Modifier
                    .fillMaxSize()
                    .padding(padding),
            ) {
                Column(modifier = Modifier.fillMaxSize()) {
                    if (moduleTitle != null) {
                        Text(
                            text = moduleTitle,
                            style = MaterialTheme.typography.titleLarge,
                            modifier = Modifier
                                .padding(horizontal = 16.dp, vertical = 8.dp)
                                .testTag(UiTags.CALENDAR_MODULE_TITLE),
                        )
                    }
                    // The day is a list under a line of date: one swipes from a day to the next, and the
                    // breadcrumb leads to Semaine and Mois (MAG-859).
                    if (uiState.viewType == CalendarViewType.DAY) {
                        Text(
                            text = uiState.currentDate.format(DAY_DATE),
                            fontSize = 14.sp,
                            color = maggieSurface().textMuted,
                            modifier = Modifier
                                .padding(start = 20.dp, end = 20.dp, bottom = 8.dp)
                                .testTag(UiTags.calendarDayDate(uiState.currentDate)),
                        )
                    } else {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Box(modifier = Modifier.weight(1f)) {
                                CalendarToolbar(
                                    title = viewModel.getTitle(),
                                    viewType = uiState.viewType,
                                    onViewTypeChange = { viewModel.setViewType(it) },
                                    onNavigateBackward = { viewModel.navigateBackward() },
                                    onNavigateForward = { viewModel.navigateForward() },
                                    onGoToToday = { viewModel.goToToday() },
                                )
                            }
                            if (moduleTitle == null) Box {
                                IconButton(
                                    onClick = { moreMenuExpanded = true },
                                    modifier = Modifier.testTag(UiTags.CALENDAR_OPTIONS),
                                ) {
                                    Icon(Icons.Default.MoreVert, contentDescription = "Options")
                                }
                                DropdownMenu(
                                    expanded = moreMenuExpanded,
                                    onDismissRequest = { moreMenuExpanded = false },
                                    modifier = Modifier.uiTagRoot(),
                                ) {
                                    DropdownMenuItem(
                                        text = { Text("Agendas") },
                                        onClick = {
                                            moreMenuExpanded = false
                                            scope.launch { drawerState.open() }
                                        },
                                    )
                                    if (onOpenTasks != null) {
                                        DropdownMenuItem(
                                            modifier = Modifier.testTag(UiTags.CALENDAR_OPEN_TASKS),
                                            text = { Text("Tâches") },
                                            onClick = {
                                                moreMenuExpanded = false
                                                onOpenTasks()
                                            },
                                        )
                                    }
                                    DropdownMenuItem(
                                        modifier = Modifier.testTag(UiTags.CALENDAR_IMPORT_GOOGLE),
                                        text = { Text("Importer Google Calendar") },
                                        onClick = {
                                            moreMenuExpanded = false
                                            showGoogleImport = true
                                            viewModel.loadGoogleCalendars()
                                        },
                                    )
                                }
                            }
                        }
                    }

                    when (uiState.viewType) {
                        CalendarViewType.MONTH -> {
                            val shownPeriods = visiblePeriods(uiState.periods, uiState.enabledAgendas, uiState.showPeriods)
                            val monthZone = remember { ZoneId.of("Europe/Paris") }
                            Column(Modifier.fillMaxSize()) {
                                Box(Modifier.weight(1f)) {
                                    MonthCalendarView(
                                        currentDate = uiState.currentDate,
                                        events = uiState.expandedEvents,
                                        onDateSelected = { date ->
                                            viewModel.navigateToDate(date)
                                            viewModel.setViewType(CalendarViewType.DAY)
                                        },
                                        onEventClick = onEventClick,
                                        onMonthChange = { yearMonth ->
                                            viewModel.navigateToDate(yearMonth.atDay(1))
                                        },
                                        periods = shownPeriods,
                                        agendas = uiState.agendas,
                                        onPeriodClick = onPeriodClick,
                                    )
                                }
                                PeriodChips(
                                    periodsOfTheDay(shownPeriods, uiState.currentDate, Instant.now(), monthZone),
                                    uiState.agendas,
                                    uiState.currentDate,
                                    onPeriodClick,
                                    Modifier.padding(top = 8.dp),
                                )
                            }
                        }
                        CalendarViewType.WEEK -> WeekTimelineView(
                            currentDate = uiState.currentDate,
                            events = uiState.expandedEvents,
                            onNavigateForward = { viewModel.navigateForward() },
                            onNavigateBackward = { viewModel.navigateBackward() },
                            onEventClick = onEventClick,
                            onDayClick = { date ->
                                viewModel.navigateToDate(date)
                                viewModel.setViewType(CalendarViewType.DAY)
                            },
                            periods = visiblePeriods(uiState.periods, uiState.enabledAgendas, uiState.showPeriods),
                            agendas = uiState.agendas,
                            onPeriodClick = onPeriodClick,
                        )
                        CalendarViewType.DAY -> DayTimelineView(
                            currentDate = uiState.currentDate,
                            events = uiState.expandedEvents,
                            onNavigateForward = { viewModel.navigateForward() },
                            onNavigateBackward = { viewModel.navigateBackward() },
                            onEventClick = onEventClick,
                            periods = visiblePeriods(uiState.periods, uiState.enabledAgendas, uiState.showPeriods),
                            agendas = uiState.agendas,
                            onPeriodClick = onPeriodClick,
                            trips = uiState.trips,
                            onTripGo = { openNavigation(context, it) },
                        )
                    }
                }
            }
        }
    }

    if (showAgendaCreate) {
        AgendaCreateDialog(
            onConfirm = { name, color, description ->
                viewModel.createAgenda(name, color, description)
                showAgendaCreate = false
            },
            onDismiss = { showAgendaCreate = false },
        )
    }

    if (showGoogleImport) {
        GoogleCalendarDialog(
            calendars = uiState.googleCalendars,
            isLoading = uiState.isLoadingGoogle,
            onImport = { cal ->
                viewModel.importGoogleCalendar(cal.id)
                showGoogleImport = false
            },
            onDismiss = { showGoogleImport = false },
        )
    }

    deletingAgenda?.let { item ->
        ConfirmDeleteDialog(
            title = "Supprimer l'agenda « ${item.name} » et ses événements ?",
            onConfirm = {
                viewModel.deleteAgenda(item.id)
                deletingAgenda = null
            },
            onDismiss = { deletingAgenda = null },
        )
    }
}

private val DAY_DATE: DateTimeFormatter = DateTimeFormatter.ofPattern("EEEE d MMMM", Locale.FRENCH)
