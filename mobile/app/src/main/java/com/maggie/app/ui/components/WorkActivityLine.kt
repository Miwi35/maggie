package com.maggie.app.ui.components

import android.provider.Settings
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.maggie.app.data.model.Work
import com.maggie.app.ui.UiTags
import com.maggie.app.ui.theme.MaggieTokens

/** The violet of « En cours », the amber of « En attente » (`Chat-Travail-Tel`, `Travaux-Tel`). */
@Composable
internal fun workStatusColor(work: Work): Color =
    if (work.isWaiting) MaggieTokens.Signal.dueToday else MaterialTheme.colorScheme.primary

@Composable
fun WorkStatusPill(work: Work, modifier: Modifier = Modifier) {
    val color = workStatusColor(work)
    Text(
        text = if (work.isWaiting) "En attente" else "En cours",
        color = color,
        fontSize = 12.sp,
        fontWeight = FontWeight.Medium,
        modifier = modifier
            .background(color.copy(alpha = 0.14f), RoundedCornerShape(50))
            .padding(horizontal = 10.dp, vertical = 4.dp),
    )
}

/** « Arrêter », a 36 dp outlined pill, shared by the activity line and the cards of Maggie › Travaux. */
@Composable
fun WorkStopButton(onClick: () -> Unit, tag: String, height: androidx.compose.ui.unit.Dp, modifier: Modifier = Modifier) {
    OutlinedButton(
        onClick = onClick,
        modifier = modifier.height(height).testTag(tag),
        shape = RoundedCornerShape(50),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline),
    ) {
        Text("Arrêter", fontSize = 13.sp)
    }
}

/**
 * The line of a work in progress in the thread (MAG-1094, `Chat-Travail-Tel`): what Maggie is doing,
 * then the title and the steps done. Touching the text opens Maggie › Travaux; « Arrêter » stops it.
 */
@Composable
fun WorkActivityLine(
    work: Work,
    onOpen: () -> Unit,
    onStop: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val accent = MaterialTheme.colorScheme.primary
    val subtitle = listOfNotNull(work.title.takeIf { it.isNotBlank() && it != work.activity }, work.stepsLine())
        .joinToString(" · ")
    Row(
        modifier = modifier
            .fillMaxWidth()
            .border(1.dp, accent.copy(alpha = 0.28f), RoundedCornerShape(16.dp))
            .padding(horizontal = 14.dp, vertical = 10.dp)
            .testTag(UiTags.WORK_LINE),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        PulsingDot(accent)
        Spacer(Modifier.width(10.dp))
        Column(
            modifier = Modifier.weight(1f).clickable(onClick = onOpen),
            verticalArrangement = Arrangement.spacedBy(2.dp),
        ) {
            Text(
                text = "${work.activity.trimEnd('.', '…', ' ')}…",
                style = MaterialTheme.typography.bodyMedium,
                fontWeight = FontWeight.Medium,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
            )
            if (subtitle.isNotBlank()) {
                Text(
                    text = subtitle,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
            }
        }
        Spacer(Modifier.width(10.dp))
        WorkStopButton(onClick = onStop, tag = UiTags.WORK_LINE_STOP, height = 36.dp)
    }
}

@Composable
private fun PulsingDot(color: Color) {
    val context = LocalContext.current
    // System animations off (accessibility, battery saver): the dot stays still.
    val animated = remember(context) {
        Settings.Global.getFloat(context.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f) > 0f
    }
    val alpha = if (animated) {
        val transition = rememberInfiniteTransition(label = "work-dot")
        val pulse by transition.animateFloat(
            initialValue = 1f,
            targetValue = 0.35f,
            animationSpec = infiniteRepeatable(tween(900), RepeatMode.Reverse),
            label = "work-dot-alpha",
        )
        pulse
    } else {
        1f
    }
    Spacer(Modifier.size(8.dp).alpha(alpha).background(color, CircleShape))
}
