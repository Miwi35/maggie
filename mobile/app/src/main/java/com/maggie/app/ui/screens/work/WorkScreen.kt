package com.maggie.app.ui.screens.work

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.ChevronRight
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.maggie.app.data.model.Work
import com.maggie.app.ui.UiTags
import com.maggie.app.ui.components.WorkStatusPill
import com.maggie.app.ui.components.WorkStopButton
import org.koin.androidx.compose.koinViewModel

/** Maggie › Travaux (MAG-1094, `Travaux-Tel`): reached from the activity line of the chat only. */
@Composable
fun WorkScreen(
    viewModel: WorkViewModel = koinViewModel(),
    onBack: () -> Unit,
) {
    val uiState by viewModel.uiState.collectAsState()

    Column(modifier = Modifier.fillMaxSize().statusBarsPadding()) {
        WorkHeader(onBack)
        when {
            uiState.isLoading && uiState.active.isEmpty() && uiState.finished.isEmpty() -> Box(
                modifier = Modifier.fillMaxSize(),
                contentAlignment = Alignment.Center,
            ) { CircularProgressIndicator() }
            uiState.active.isEmpty() && uiState.finished.isEmpty() -> Box(
                modifier = Modifier.fillMaxSize(),
                contentAlignment = Alignment.Center,
            ) { Text("Aucun travail", color = MaterialTheme.colorScheme.onSurfaceVariant) }
            else -> LazyColumn(
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(16.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                if (uiState.active.isNotEmpty()) {
                    item(key = "h_active") { SectionTitle("En cours") }
                    items(uiState.active, key = { "a_${it.id}" }) { work ->
                        WorkCard(work, onStop = { viewModel.stop(work.id) })
                    }
                }
                if (uiState.finished.isNotEmpty()) {
                    item(key = "h_finished") { SectionTitle("Terminés", modifier = Modifier.padding(top = 10.dp)) }
                    items(uiState.finished, key = { "f_${it.id}" }) { work ->
                        FinishedRow(work)
                        HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                    }
                }
            }
        }
    }
}

@Composable
private fun WorkHeader(onBack: () -> Unit) {
    Row(
        modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp).padding(horizontal = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        IconButton(onClick = onBack) {
            Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Retour")
        }
        Text("Maggie", fontSize = 16.sp, fontWeight = FontWeight.Medium)
        Icon(Icons.Default.ChevronRight, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
        Text("Travaux", fontSize = 16.sp, fontWeight = FontWeight.Medium, color = MaterialTheme.colorScheme.primary)
    }
}

@Composable
private fun SectionTitle(text: String, modifier: Modifier = Modifier) {
    Text(
        text = text,
        style = MaterialTheme.typography.labelLarge,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
        modifier = modifier,
    )
}

@Composable
private fun WorkCard(work: Work, onStop: () -> Unit) {
    Card(
        modifier = Modifier.fillMaxWidth().testTag(UiTags.WORK_CARD),
        shape = RoundedCornerShape(18.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceContainer),
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Text(
                    text = work.title,
                    fontSize = 16.sp,
                    fontWeight = FontWeight.Medium,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f),
                )
                WorkStatusPill(work)
            }
            if (work.isWaiting) {
                KeyValue("En attente de", work.waitingFor)
                KeyValue("Prochaine vérif.", Work.upcomingLabel(work.nextCheck))
            } else {
                KeyValue("Maintenant", work.now)
                KeyValue("Étapes", work.stepsDetail())
            }
            WorkStopButton(onClick = onStop, tag = UiTags.WORK_STOP, height = 40.dp, modifier = Modifier.fillMaxWidth())
        }
    }
}

@Composable
private fun KeyValue(key: String, value: String?) {
    if (value.isNullOrBlank()) return
    Row(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = key,
            fontSize = 13.sp,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.width(112.dp),
        )
        Text(text = value, fontSize = 13.sp, modifier = Modifier.weight(1f))
    }
}

@Composable
private fun FinishedRow(work: Work) {
    Column(
        modifier = Modifier.fillMaxWidth().height(56.dp),
        verticalArrangement = Arrangement.Center,
    ) {
        Text(work.title, style = MaterialTheme.typography.bodyMedium, maxLines = 1, overflow = TextOverflow.Ellipsis)
        Text(
            text = work.finishedLine(),
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
    }
}
