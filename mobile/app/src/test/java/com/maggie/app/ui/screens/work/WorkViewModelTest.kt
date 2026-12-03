package com.maggie.app.ui.screens.work

import com.maggie.app.data.model.Work
import com.maggie.app.data.repository.WorkRepository
import io.mockk.coEvery
import io.mockk.coVerify
import io.mockk.every
import io.mockk.mockk
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.emptyFlow
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Before
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class WorkViewModelTest {

    private val testDispatcher = StandardTestDispatcher()
    private lateinit var repository: WorkRepository

    private val running = Work(id = "w1", title = "Menus de la semaine", status = Work.STATUS_RUNNING, now = "Je compare")
    private val done = Work(
        id = "w2",
        title = "Tri des tâches",
        status = Work.STATUS_DONE,
        finishedAt = "2026-12-02T08:00:00+01:00",
        report = "12 tâches rangées",
        question = "Quelle liste ?",
    )

    @Before
    fun setUp() {
        Dispatchers.setMain(testDispatcher)
        repository = mockk()
        coEvery { repository.getActive() } returns Result.success(listOf(running))
        coEvery { repository.getFinished() } returns Result.success(listOf(done))
        every { repository.observe() } returns emptyFlow()
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
    }

    @Test
    fun `the works in progress and the finished ones are loaded when the screen opens`() = runTest {
        val viewModel = WorkViewModel(repository)
        advanceUntilIdle()

        assertEquals(listOf("w1"), viewModel.uiState.value.active.map { it.id })
        assertEquals(listOf("w2"), viewModel.uiState.value.finished.map { it.id })
    }

    @Test
    fun `a work pushed on Mercure moves to the finished ones`() = runTest {
        val stream = MutableSharedFlow<Work>(extraBufferCapacity = 4)
        every { repository.observe() } returns stream
        val viewModel = WorkViewModel(repository)
        advanceUntilIdle()

        stream.emit(running.copy(status = Work.STATUS_DONE))
        advanceUntilIdle()

        assertEquals(emptyList<String>(), viewModel.uiState.value.active.map { it.id })
        assertEquals(listOf("w1", "w2"), viewModel.uiState.value.finished.map { it.id })
    }

    @Test
    fun `a work pushed running appears as a card, once`() = runTest {
        val stream = MutableSharedFlow<Work>(extraBufferCapacity = 4)
        every { repository.observe() } returns stream
        val viewModel = WorkViewModel(repository)
        advanceUntilIdle()

        stream.emit(Work(id = "w3", title = "Mutuelle", status = Work.STATUS_WAITING))
        stream.emit(Work(id = "w3", title = "Mutuelle", status = Work.STATUS_WAITING, waitingFor = "Le virement"))
        advanceUntilIdle()

        assertEquals(listOf("w1", "w3"), viewModel.uiState.value.active.map { it.id })
        assertEquals("Le virement", viewModel.uiState.value.active.last().waitingFor)
    }

    @Test
    fun `stop moves the work to the finished ones`() = runTest {
        coEvery { repository.stop("w1") } returns Result.success(running.copy(status = Work.STATUS_STOPPED))
        val viewModel = WorkViewModel(repository)
        advanceUntilIdle()

        viewModel.stop("w1")
        advanceUntilIdle()

        coVerify(exactly = 1) { repository.stop("w1") }
        assertEquals(emptyList<String>(), viewModel.uiState.value.active.map { it.id })
        assertEquals("w1", viewModel.uiState.value.finished.first().id)
    }

    @Test
    fun `a 409 on stop removes the card`() = runTest {
        coEvery { repository.stop("w1") } returns Result.success(null)
        val viewModel = WorkViewModel(repository)
        advanceUntilIdle()

        viewModel.stop("w1")
        advanceUntilIdle()

        assertEquals(emptyList<String>(), viewModel.uiState.value.active.map { it.id })
        assertNull(viewModel.uiState.value.error)
    }

    @Test
    fun `an event received while the snapshot is in flight wins over the snapshot`() = runTest {
        val stream = MutableSharedFlow<Work>(extraBufferCapacity = 4)
        val snapshot = kotlinx.coroutines.CompletableDeferred<Result<List<Work>>>()
        every { repository.observe() } returns stream
        coEvery { repository.getActive() } coAnswers { snapshot.await() }
        val viewModel = WorkViewModel(repository)
        advanceUntilIdle()

        stream.emit(running.copy(status = Work.STATUS_DONE))
        advanceUntilIdle()
        snapshot.complete(Result.success(listOf(running)))
        advanceUntilIdle()

        assertEquals(emptyList<String>(), viewModel.uiState.value.active.map { it.id })
        assertEquals("w1", viewModel.uiState.value.finished.first().id)
    }

    @Test
    fun `the finished line says the question waiting`() {
        val now = java.time.Instant.parse("2026-12-03T10:00:00Z")
        assertEquals(
            "hier · 12 tâches rangées · 1 question en attente",
            done.finishedLine(now, java.time.ZoneId.of("Europe/Paris")),
        )
    }
}
