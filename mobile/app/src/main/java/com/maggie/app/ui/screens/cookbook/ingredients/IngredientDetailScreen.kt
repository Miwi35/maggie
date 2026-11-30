package com.maggie.app.ui.screens.cookbook.ingredients

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material.icons.filled.Remove
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.em
import androidx.compose.ui.unit.sp
import com.maggie.app.data.model.CookbookUnit
import com.maggie.app.data.model.ProductCategory
import com.maggie.app.data.model.frenchName
import com.maggie.app.ui.UiTags
import com.maggie.app.ui.screens.grocery.label
import com.maggie.app.ui.theme.MaggieTokens
import com.maggie.app.ui.theme.maggieSurface
import com.maggie.app.ui.uiTagRoot
import kotlin.math.roundToInt

private val Apricot = MaggieTokens.Module.cuisine.second
private val Orange = MaggieTokens.Signal.warning

/**
 * The ingredient sheet, drawn like the mock-up (MAG-1058): ‹ and « Cuisine › Ingrédients » over the name with ⋮, the name
 * field, category and default unit side by side, the nutrition values, then « Annuler » and « Enregistrer » at the foot.
 */
@Composable
fun IngredientDetailScreen(
    state: IngredientDetailUiState,
    onEdit: ((IngredientDraft) -> IngredientDraft) -> Unit,
    onSave: () -> Unit,
    onDelete: () -> Unit,
    onBack: () -> Unit,
) {
    val surface = maggieSurface()
    val draft = state.draft
    val creating = state.original == null
    val valuesState = state.original?.let(::ingredientValuesState)
    var confirmingDelete by remember { mutableStateOf(false) }

    Column(
        modifier = Modifier.fillMaxSize().background(surface.background).uiTagRoot().testTag(UiTags.INGREDIENT_SHEET),
    ) {
        Header(
            name = draft.name,
            creating = creating,
            onBack = onBack,
            onDelete = { confirmingDelete = true },
        )
        Column(
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth()
                .padding(horizontal = 16.dp)
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            state.error?.let {
                Text(
                    text = it,
                    color = MaterialTheme.colorScheme.error,
                    style = MaterialTheme.typography.bodyMedium,
                    modifier = Modifier.testTag(UiTags.INGREDIENT_SHEET_ERROR),
                )
            }

            Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text("Nom", fontSize = 12.sp, color = surface.textMuted)
                FieldBox(height = 52.dp) {
                    BasicTextField(
                        value = draft.name,
                        onValueChange = { v -> onEdit { it.copy(name = v) } },
                        singleLine = true,
                        textStyle = TextStyle(color = surface.text, fontSize = 16.sp),
                        cursorBrush = SolidColor(surface.text),
                        modifier = Modifier.fillMaxWidth().testTag(UiTags.INGREDIENT_SHEET_NAME),
                    )
                }
            }

            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                ChoiceTile(
                    label = "Catégorie",
                    value = draft.category.label(),
                    title = "Catégorie",
                    options = ProductCategory.entries.map { it to it.label() },
                    onSelect = { c -> onEdit { it.copy(category = c ?: it.category) } },
                    tag = UiTags.INGREDIENT_SHEET_CATEGORY,
                    modifier = Modifier.weight(1f),
                )
                ChoiceTile(
                    label = "Unité par défaut",
                    value = draft.defaultUnit?.frenchName ?: "Aucune",
                    title = "Unité par défaut",
                    options = CookbookUnit.entries.map { it to it.frenchName },
                    none = "Aucune",
                    onSelect = { u -> onEdit { it.copy(defaultUnit = u) } },
                    tag = UiTags.INGREDIENT_SHEET_UNIT,
                    modifier = Modifier.weight(1f),
                )
            }

            SectionLabel("Valeurs nutritionnelles")

            if (draft.defaultUnit == CookbookUnit.PIECE) {
                PieceWeightRow(
                    grams = draft.pieceWeightGrams,
                    onChange = { delta -> onEdit { it.copy(pieceWeightGrams = pieceStep(it.pieceWeightGrams, delta)) } },
                )
            }

            if (!draft.ciqualAlimCode.isNullOrBlank()) {
                InfoRow(key = "Source des valeurs", value = "Ciqual", tag = UiTags.INGREDIENT_SHEET_SOURCE)
            }

            if (valuesState == IngredientValuesState.NONE) {
                NoValuesCard()
            } else {
                Text("Pour 100 g", fontSize = 12.sp, color = surface.textMuted)
                ValuesGrid(draft = draft, onEdit = onEdit)
            }

            Spacer(Modifier.height(8.dp))
        }
        Footer(saving = state.saving, onCancel = onBack, onSave = onSave)
    }

    if (confirmingDelete) {
        AlertDialog(
            onDismissRequest = { confirmingDelete = false },
            modifier = Modifier.uiTagRoot(),
            title = { Text("Supprimer « ${state.original?.name.orEmpty()} » ?") },
            text = { Text("L'ingrédient disparaît du catalogue.") },
            confirmButton = {
                TextButton(
                    onClick = {
                        confirmingDelete = false
                        onDelete()
                    },
                    modifier = Modifier.testTag(UiTags.INGREDIENT_SHEET_DELETE_CONFIRM),
                ) { Text("Supprimer", color = MaterialTheme.colorScheme.error) }
            },
            dismissButton = { TextButton(onClick = { confirmingDelete = false }) { Text("Annuler") } },
        )
    }
}

@Composable
private fun Header(name: String, creating: Boolean, onBack: () -> Unit, onDelete: () -> Unit) {
    val surface = maggieSurface()
    var menuOpen by remember { mutableStateOf(false) }
    Row(
        modifier = Modifier.fillMaxWidth().statusBarsPadding().heightIn(min = 64.dp).padding(horizontal = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        IconButton(onClick = onBack, modifier = Modifier.size(48.dp)) {
            Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Retour aux ingrédients")
        }
        Column(modifier = Modifier.weight(1f)) {
            Text("Cuisine › Ingrédients", fontSize = 12.sp, color = surface.textMuted, maxLines = 1)
            Text(
                text = if (creating && name.isBlank()) "Nouvel ingrédient" else name,
                fontSize = 20.sp,
                fontWeight = FontWeight.Medium,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
        }
        if (!creating) {
            Box {
                IconButton(
                    onClick = { menuOpen = true },
                    modifier = Modifier.size(48.dp).testTag(UiTags.INGREDIENT_SHEET_MENU),
                ) {
                    Icon(Icons.Default.MoreVert, contentDescription = "Plus d'options")
                }
                DropdownMenu(expanded = menuOpen, onDismissRequest = { menuOpen = false }, modifier = Modifier.uiTagRoot()) {
                    DropdownMenuItem(
                        text = { Text("Supprimer", color = MaterialTheme.colorScheme.error) },
                        onClick = {
                            menuOpen = false
                            onDelete()
                        },
                        modifier = Modifier.testTag(UiTags.INGREDIENT_SHEET_DELETE),
                    )
                }
            }
        }
    }
}

@Composable
private fun Footer(saving: Boolean, onCancel: () -> Unit, onSave: () -> Unit) {
    val surface = maggieSurface()
    Row(
        modifier = Modifier.fillMaxWidth().navigationBarsPadding().padding(horizontal = 16.dp, vertical = 12.dp),
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Box(
            modifier = Modifier
                .weight(1f)
                .height(52.dp)
                .clip(RoundedCornerShape(14.dp))
                .border(BorderStroke(1.dp, surface.textMuted.copy(alpha = 0.5f)), RoundedCornerShape(14.dp))
                .clickable(enabled = !saving, role = Role.Button, onClick = onCancel)
                .testTag(UiTags.INGREDIENT_SHEET_CANCEL),
            contentAlignment = Alignment.Center,
        ) { Text("Annuler", fontSize = 15.sp, fontWeight = FontWeight.Medium) }
        Box(
            modifier = Modifier
                .weight(2f)
                .height(52.dp)
                .clip(RoundedCornerShape(14.dp))
                .background(Apricot.copy(alpha = if (saving) 0.5f else 1f))
                .clickable(enabled = !saving, role = Role.Button, onClick = onSave)
                .testTag(UiTags.INGREDIENT_SHEET_SAVE),
            contentAlignment = Alignment.Center,
        ) { Text("Enregistrer", fontSize = 15.sp, fontWeight = FontWeight.Medium, color = surface.background) }
    }
}

@Composable
private fun SectionLabel(text: String) {
    Text(
        text = text.uppercase(),
        fontSize = 12.sp,
        letterSpacing = 0.14.em,
        color = maggieSurface().textMuted,
        modifier = Modifier.padding(top = 6.dp),
    )
}

@Composable
private fun FieldBox(height: androidx.compose.ui.unit.Dp, modifier: Modifier = Modifier, content: @Composable () -> Unit) {
    Box(
        modifier = modifier
            .fillMaxWidth()
            .height(height)
            .background(maggieSurface().raised, RoundedCornerShape(14.dp))
            .padding(horizontal = 14.dp),
        contentAlignment = Alignment.CenterStart,
    ) { content() }
}

@Composable
private fun InfoRow(key: String, value: String, tag: String) {
    val surface = maggieSurface()
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .heightIn(min = 56.dp)
            .background(surface.raised, RoundedCornerShape(14.dp))
            .padding(horizontal = 14.dp, vertical = 6.dp)
            .testTag(tag),
        verticalArrangement = Arrangement.Center,
    ) {
        Text(key, fontSize = 12.sp, color = surface.textMuted)
        Text(value, fontSize = 15.sp)
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun <T> ChoiceTile(
    label: String,
    value: String,
    title: String,
    options: List<Pair<T, String>>,
    onSelect: (T?) -> Unit,
    tag: String,
    modifier: Modifier = Modifier,
    none: String? = null,
) {
    val surface = maggieSurface()
    var open by remember { mutableStateOf(false) }
    Column(
        modifier = modifier
            .heightIn(min = 56.dp)
            .background(surface.raised, RoundedCornerShape(14.dp))
            .clip(RoundedCornerShape(14.dp))
            .clickable(role = Role.Button) { open = true }
            .padding(horizontal = 14.dp, vertical = 6.dp)
            .testTag(tag),
        verticalArrangement = Arrangement.Center,
    ) {
        Text(label, fontSize = 12.sp, color = surface.textMuted)
        Text(value, fontSize = 15.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
    }
    if (open) {
        ModalBottomSheet(
            modifier = Modifier.uiTagRoot(),
            onDismissRequest = { open = false },
            sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        ) {
            Column(modifier = Modifier.padding(bottom = 24.dp).verticalScroll(rememberScrollState())) {
                Text(title, style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp))
                if (none != null) {
                    ChoiceLine(none) { onSelect(null); open = false }
                }
                options.forEach { (option, text) -> ChoiceLine(text) { onSelect(option); open = false } }
            }
        }
    }
}

@Composable
private fun ChoiceLine(text: String, onClick: () -> Unit) {
    Text(
        text = text,
        fontSize = 16.sp,
        modifier = Modifier.fillMaxWidth().clickable(role = Role.Button, onClick = onClick).padding(horizontal = 16.dp, vertical = 14.dp),
    )
}

@Composable
private fun PieceWeightRow(grams: Float?, onChange: (Int) -> Unit) {
    val surface = maggieSurface()
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .heightIn(min = 56.dp)
            .background(surface.raised, RoundedCornerShape(14.dp))
            .padding(start = 14.dp, end = 6.dp)
            .testTag(UiTags.INGREDIENT_SHEET_PIECE),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(modifier = Modifier.weight(1f)) {
            Text("Poids par pièce", fontSize = 12.sp, color = surface.textMuted)
            if (grams == null) {
                Text("Non renseigné", fontSize = 15.sp, color = surface.textMuted)
            } else {
                Text("1 pièce ≈ ${grams.roundToInt()} g", fontSize = 15.sp)
            }
        }
        StepButton(Icons.Default.Remove, "10 g de moins", UiTags.INGREDIENT_SHEET_PIECE_MINUS) { onChange(-1) }
        StepButton(Icons.Default.Add, "10 g de plus", UiTags.INGREDIENT_SHEET_PIECE_PLUS, Modifier.padding(start = 8.dp)) { onChange(1) }
    }
}

@Composable
private fun StepButton(
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    description: String,
    tag: String,
    modifier: Modifier = Modifier,
    onClick: () -> Unit,
) {
    Box(
        modifier = modifier
            .size(40.dp)
            .clip(CircleShape)
            .background(maggieSurface().track)
            .clickable(role = Role.Button, onClick = onClick)
            .testTag(tag)
            .semantics { contentDescription = description },
        contentAlignment = Alignment.Center,
    ) { Icon(icon, contentDescription = null) }
}

@Composable
private fun NoValuesCard() {
    val surface = maggieSurface()
    val shape = RoundedCornerShape(14.dp)
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .background(Orange.copy(alpha = 0.10f), shape)
            .border(BorderStroke(1.dp, Orange.copy(alpha = 0.40f)), shape)
            .padding(14.dp)
            .testTag(UiTags.INGREDIENT_SHEET_NO_VALUES),
        verticalArrangement = Arrangement.spacedBy(2.dp),
    ) {
        Text("Sans valeurs", fontSize = 15.sp, color = Orange)
        Text("Non compté dans les recettes", fontSize = 12.sp, color = surface.textMuted)
    }
}

@Composable
private fun ValuesGrid(draft: IngredientDraft, onEdit: ((IngredientDraft) -> IngredientDraft) -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            ValueCell("Énergie", "kcal", draft.kcal, UiTags.INGREDIENT_SHEET_KCAL, Modifier.weight(1f)) { v -> onEdit { it.copy(kcal = v) } }
            ValueCell("Protéines", "g", draft.protein, UiTags.INGREDIENT_SHEET_PROTEIN, Modifier.weight(1f)) { v -> onEdit { it.copy(protein = v) } }
            ValueCell("Glucides", "g", draft.carbs, UiTags.INGREDIENT_SHEET_CARBS, Modifier.weight(1f)) { v -> onEdit { it.copy(carbs = v) } }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            ValueCell("Lipides", "g", draft.fat, UiTags.INGREDIENT_SHEET_FAT, Modifier.weight(1f)) { v -> onEdit { it.copy(fat = v) } }
            Spacer(Modifier.weight(2f))
        }
    }
}

@Composable
private fun ValueCell(label: String, unit: String, value: String, tag: String, modifier: Modifier, onChange: (String) -> Unit) {
    val surface = maggieSurface()
    Column(
        modifier = modifier
            .heightIn(min = 72.dp)
            .background(surface.raised, RoundedCornerShape(14.dp))
            .padding(horizontal = 12.dp, vertical = 8.dp),
        verticalArrangement = Arrangement.Center,
    ) {
        Text("$label · $unit", fontSize = 12.sp, color = surface.textMuted, maxLines = 1)
        BasicTextField(
            value = value,
            onValueChange = onChange,
            singleLine = true,
            textStyle = TextStyle(
                color = surface.text,
                fontSize = 18.sp,
                fontWeight = FontWeight.Medium,
                fontFeatureSettings = "tnum",
            ),
            cursorBrush = SolidColor(surface.text),
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
            modifier = Modifier.fillMaxWidth().testTag(tag),
        )
    }
}
