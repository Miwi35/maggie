package com.maggie.app.data.api

import com.maggie.app.BuildConfig
import com.maggie.app.data.model.AcceptRecurringSuggestionsRequest
import com.maggie.app.data.model.AcceptRecurringSuggestionsResult
import com.maggie.app.data.model.AccountIncident
import com.maggie.app.data.model.ProviderStatus
import com.maggie.app.data.model.QuestionBlock
import com.maggie.app.data.model.AccountIncidents
import com.maggie.app.data.model.LinkCandidate
import com.maggie.app.data.model.LinkCandidates
import com.maggie.app.data.model.LinkPreview
import com.maggie.app.data.model.Agenda
import com.maggie.app.data.model.AgUiEvent
import com.maggie.app.data.model.ChatMessage
import com.maggie.app.data.model.SignedAudio
import com.maggie.app.data.model.SignedPhoto
import com.maggie.app.data.model.ChatReadRequest
import com.maggie.app.data.model.ChatUnread
import com.maggie.app.data.model.Contact
import com.maggie.app.data.model.ContactCounterparty
import com.maggie.app.data.model.ContactCounterpartyCreateRequest
import com.maggie.app.data.model.ContactCreateRequest
import com.maggie.app.data.model.CounterpartySuggestion
import com.maggie.app.data.model.Context
import com.maggie.app.data.model.ActivityStatus
import com.maggie.app.data.model.ActivityStatusRequest
import com.maggie.app.data.model.CookingTimer
import com.maggie.app.data.model.CookingTimerChangeRequest
import com.maggie.app.data.model.CookingTimerList
import com.maggie.app.data.model.CookingTimerStartRequest
import com.maggie.app.data.model.CiqualFood
import com.maggie.app.data.model.Errand
import com.maggie.app.data.model.Event
import com.maggie.app.data.model.EventReminders
import com.maggie.app.data.model.GoogleCalendar
import com.maggie.app.data.model.GroceryList
import com.maggie.app.data.model.GroceryRecipeNeed
import com.maggie.app.data.model.Ingredient
import com.maggie.app.data.model.Meal
import com.maggie.app.data.model.MyShare
import com.maggie.app.data.model.MyShareRequest
import com.maggie.app.data.model.PeerDebt
import com.maggie.app.data.model.PeerDebtList
import com.maggie.app.data.model.PeerDebtSummary
import com.maggie.app.data.model.TransactionDebt
import com.maggie.app.data.model.TransactionDebtRequest
import com.maggie.app.data.model.PeerAllocationRequest
import com.maggie.app.data.model.TransactionAllocation
import com.maggie.app.data.model.MealGroceryPreview
import com.maggie.app.data.model.MealSettings
import com.maggie.app.data.model.MealSettingsValues
import com.maggie.app.data.model.Notification
import com.maggie.app.data.model.PendingApproval
import com.maggie.app.data.model.Proaction
import com.maggie.app.data.model.Trip
import com.maggie.app.data.model.Weather
import com.maggie.app.data.model.Work
import com.maggie.app.data.model.Aisle
import com.maggie.app.data.model.AisleFilter
import com.maggie.app.data.model.Product
import com.maggie.app.data.model.ProductAisle
import com.maggie.app.data.model.ProductQuery
import com.maggie.app.data.model.ProductSort
import com.maggie.app.data.model.Qualification
import com.maggie.app.data.model.qualificationPatch
import com.maggie.app.data.model.Recipe
import com.maggie.app.data.model.Reward
import com.maggie.app.data.model.Routine
import com.maggie.app.data.model.RoutineDayView
import com.maggie.app.data.model.Stars
import com.maggie.app.data.model.ShortageAlertAnswer
import com.maggie.app.data.model.WorkoutMakeup
import com.maggie.app.data.model.TaskReminderAnswer
import com.maggie.app.data.model.Utensil
import com.maggie.app.data.model.Account
import com.maggie.app.data.model.AccountTimeline
import com.maggie.app.data.model.AcceptRuleSuggestionsRequest
import com.maggie.app.data.model.AcceptRuleSuggestionsResult
import com.maggie.app.data.model.ApplyRulesResult
import com.maggie.app.data.model.BankAuthorization
import com.maggie.app.data.model.BanksResponse
import com.maggie.app.data.model.StartBankConnectionRequest
import com.maggie.app.data.model.BankConnection
import com.maggie.app.data.model.BankConnectionsResponse
import com.maggie.app.data.model.BankSyncResult
import com.maggie.app.data.model.BudgetStatus
import com.maggie.app.data.model.EnvelopeAdjustments
import com.maggie.app.data.model.EnvelopeAdjustmentsRequest
import com.maggie.app.data.model.EnvelopeAdjustmentsResult
import com.maggie.app.data.model.CategorizationRule
import com.maggie.app.data.model.Season
import com.maggie.app.data.model.ONE_OFF_MODE
import com.maggie.app.data.model.targetsCategory
import com.maggie.app.data.model.RecurringAttachReport
import com.maggie.app.data.model.RulePreview
import com.maggie.app.data.model.RulePreviewRequest
import com.maggie.app.data.model.RecurringAttachRequest
import com.maggie.app.data.model.RecurringOperationPreview
import com.maggie.app.data.model.RecurringOperationPreviewRequest
import com.maggie.app.data.model.RecurringOperationRecord
import com.maggie.app.data.model.RecurringOperationsOverview
import com.maggie.app.data.model.RecurringSuggestion
import com.maggie.app.data.model.RecurringSuggestionsResponse
import com.maggie.app.data.model.recurringOperationIri
import com.maggie.app.data.model.RuleSuggestion
import com.maggie.app.data.model.SortRequest
import com.maggie.app.data.model.SortResult
import com.maggie.app.data.model.ToSortPile
import com.maggie.app.data.model.ControlRequest
import com.maggie.app.data.model.ControlResult
import com.maggie.app.data.model.ApplyPlanRequest
import com.maggie.app.data.model.PeriodBalance
import com.maggie.app.data.model.PeriodPlan
import com.maggie.app.data.model.PlanRefusedException
import com.maggie.app.data.model.ReviewProgress
import com.maggie.app.data.model.ReviewProgressUpdate
import com.maggie.app.data.model.ReviewQueue
import com.maggie.app.data.model.RuleSuggestionsResponse
import com.maggie.app.data.model.CushionStatus
import com.maggie.app.data.model.SalaryExpectedDayRequest
import com.maggie.app.data.model.SavingsAdvances
import com.maggie.app.data.model.TreasuryOutlook
import com.maggie.app.data.model.TreasurySettings
import com.maggie.app.data.model.TreasurySettingsResult
import com.maggie.app.data.model.DayPlan
import com.maggie.app.data.model.DayPlanUpdateRequest
import com.maggie.app.data.model.DayProposal
import com.maggie.app.data.model.DebtTimeline
import com.maggie.app.data.model.FinanceDashboard
import com.maggie.app.data.model.FinanceTimeline
import com.maggie.app.data.model.UpcomingProjection
import com.maggie.app.data.model.MonthBalance
import com.maggie.app.data.model.EarlyRepayment
import com.maggie.app.data.model.Loan
import com.maggie.app.data.model.LoanCurve
import com.maggie.app.data.model.LoanStep
import com.maggie.app.data.model.Period
import com.maggie.app.data.model.Placement
import com.maggie.app.data.model.PlacementSimulation
import com.maggie.app.data.model.Project
import com.maggie.app.data.model.ProjectPlanning
import com.maggie.app.data.model.ProjectPreview
import com.maggie.app.data.model.ProjectOptions
import com.maggie.app.data.model.ScenarioComparison
import com.maggie.app.data.model.ScenarioDetail
import com.maggie.app.data.model.ScenarioList
import com.maggie.app.data.model.ScenarioWriteResult
import com.maggie.app.data.model.Category
import com.maggie.app.data.model.Store
import com.maggie.app.data.model.Envelope
import com.maggie.app.data.model.RollOverResult
import com.maggie.app.data.model.Transaction
import com.maggie.app.data.model.TransferCandidates
import com.maggie.app.data.model.TransferInfo
import com.maggie.app.data.model.TransferLeg
import com.maggie.app.data.model.AdvanceSourceRequest
import com.maggie.app.data.model.TransferUpdateRequest
import com.maggie.app.data.model.TtsVoice
import com.maggie.app.data.model.RecurringFrequency
import com.maggie.app.data.model.RecurringGroceryItem
import com.maggie.app.data.model.PurchaseSuggestion
import com.maggie.app.data.model.Need
import com.maggie.app.data.model.RecipeNeedResponse
import com.maggie.app.data.model.apiValue
import com.maggie.app.data.model.SearchResponse
import com.maggie.app.data.model.Task
import com.maggie.app.data.model.TaskOrderPreviewItem
import com.maggie.app.data.model.TaskSettings
import com.maggie.app.data.model.TaskViewResponse
import com.maggie.app.data.model.User
import com.maggie.app.data.model.Workout
import com.maggie.app.data.model.BodyMeasurement
import com.maggie.app.data.model.DailyBalance
import com.maggie.app.data.model.DailyBalanceRange
import com.maggie.app.data.model.DailyEnergy
import com.maggie.app.data.model.FastingStatus
import com.maggie.app.data.model.FoodIntake
import com.maggie.app.data.model.HealthDay
import com.maggie.app.data.model.HealthDayRange
import com.maggie.app.data.model.HealthProfile
import com.maggie.app.data.model.UserPreference
import io.ktor.client.HttpClient
import io.ktor.client.call.body
import io.ktor.client.network.sockets.ConnectTimeoutException
import io.ktor.client.request.HttpRequestBuilder
import io.ktor.client.request.accept
import io.ktor.client.request.delete
import io.ktor.client.request.forms.formData
import io.ktor.client.request.forms.submitFormWithBinaryData
import io.ktor.client.request.get
import io.ktor.client.request.parameter
import io.ktor.client.request.patch
import io.ktor.client.request.post
import io.ktor.client.request.preparePost
import io.ktor.client.request.put
import io.ktor.client.request.setBody
import io.ktor.client.statement.HttpResponse
import io.ktor.client.statement.bodyAsChannel
import io.ktor.client.statement.bodyAsText
import io.ktor.http.isSuccess
import io.ktor.http.ContentType
import io.ktor.http.Headers
import io.ktor.http.HttpHeaders
import io.ktor.http.contentType
import io.ktor.utils.io.cancel
import io.ktor.utils.io.readAvailable
import io.ktor.utils.io.readRemaining
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.channelFlow
import kotlinx.coroutines.flow.firstOrNull
import kotlinx.coroutines.withTimeout
import kotlinx.io.readByteArray
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.intOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.buildJsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import java.io.File
import java.net.ConnectException
import java.net.UnknownHostException

/** A meal that goes with the recipe: its day (`yyyy-MM-dd`) and slot (`lunch`/`dinner`). */
@Serializable
data class PlannedMealRef(val date: String, val slot: String)

/** What deleting a recipe takes with it: the meals it is the only recipe of (MAG-289). */
@Serializable
data class RecipeDeletionImpact(val mealCount: Int = 0, val meals: List<PlannedMealRef> = emptyList())

@Serializable
data class ApiCollection<T>(val member: List<T> = emptyList(), val totalItems: Int? = null)

/**
 * A timed event sends [startAt]/[endAt], an all-day one [startDate]/[endDate]
 * (`YYYY-MM-DD`, the end exclusive as in Google) and no instant (MAG-382). Null fields are left
 * out of the body: the client's JSON does not encode defaults.
 */
@Serializable
data class EventCreateRequest(
    val summary: String,
    val startAt: String? = null,
    val endAt: String? = null,
    val startDate: String? = null,
    val endDate: String? = null,
    val allDay: Boolean = false,
    val description: String? = null,
    val location: String? = null,
    val timeZone: String = "Europe/Paris",
    val agenda: String? = null,
    val rrule: String? = null,
    val recurringEvent: String? = null,
    val originalStartAt: String? = null,
    val reminders: EventReminders? = null,
    val status: String = "confirmed",
)

@Serializable
data class TaskCreateRequest(
    val title: String,
    val description: String? = null,
    val priority: String = "medium",
    val criticality: String = "low",
    /** A day, `YYYY-MM-DD` (MAG-404). */
    val dueDate: String? = null,
    /** The parent's IRI, for a subtask: the API puts it last among its siblings. */
    val parent: String? = null,
    /** 1 to 1440 minutes (MAG-497). */
    val estimatedMinutes: Int? = null,
    /** The first concrete gesture (MAG-497). */
    val firstStep: String? = null,
    /** The day it is planned for, `YYYY-MM-DD`, and its moment (MAG-718); see [Task.scheduledMoment]. */
    val scheduledDate: String? = null,
    val scheduledMoment: String? = null,
    /** `HH:MM`, only with the moment `time`. */
    val scheduledTime: String? = null,
    /** Minutes before [scheduledTime]; left out (null) the API defaults a `time` to « À l'heure ». */
    val reminders: List<Int>? = null,
    /** Done with a timer, for [estimatedMinutes] (MAG-766). */
    val timed: Boolean = false,
    /** RFC 5545 rule without `RRULE:`, null for a task that does not repeat (MAG-870). */
    val rrule: String? = null,
)

@Serializable
data class AgendaCreateRequest(
    val name: String,
    val color: String? = null,
    val description: String? = null,
)

@Serializable
// The name and the colour are Google's to give: the API reads them from the
// calendar list entry, so sending them here would only disagree with it
// (MAG-148).
data class GoogleCalendarImportRequest(
    val googleCalendarId: String,
)

@Serializable
data class QuestionAnswerRequest(val choices: List<String>)

@Serializable
data class MessageContextResponse(val messages: List<ChatMessage> = emptyList())

@Serializable
data class AgentChatRequest(
    val message: String,
    val user_id: String = "default",
    /**
     * What the screen behind the assistant overlay was showing (MAG-30).
     *
     * Beside the message, not inside it: the agent stores and publishes `message`, and
     * that is what every client draws the user's bubble from — a block glued to the
     * question is a bubble full of the page it was about.
     */
    val screen_context: String? = null,
    /**
     * One per message composed (MAG-344): a request sent again after a connection error
     * carries the same key, so the agent that already received it answers once.
     */
    val idempotency_key: String? = null,
    /** The assist screenshot, for this turn only (MAG-214). Omitted when null: defaults are not encoded. */
    val image: ChatImage? = null,
    /** Up to five photos of the owner's, kept by the agent (MAG-1102). Omitted when null. */
    val images: List<ChatImage>? = null,
    /** The last message of the user, which this one corrects: the agent removes it and its answer (MAG-320). */
    val replaces: String? = null,
    /** The answer will be read aloud (voice overlay): Maggie writes for the ear (MAG-689). */
    val spoken: Boolean = false,
    /** The message of Maggie this one answers, dictated on its notification in the car (MAG-683). */
    val in_reply_to: ReplyTo? = null,
    /** The phone is projecting to Android Auto, or the answer was dictated from the car: Maggie answers short, for the ear (MAG-684). */
    val in_car: Boolean = false,
)

/** The message of Maggie an answer is for: Maggie reads it as she would the button of the notification, or as an instruction. */
@Serializable
data class ReplyTo(
    val id: String,
    val type: String? = null,
    val title: String? = null,
    val text: String? = null,
    val reminder_id: String? = null,
    val approval_id: String? = null,
    val shortage_id: String? = null,
    /** The keys of the reminder's buttons, as the server ordered them. */
    val buttons: List<String> = emptyList(),
)

/** An image as the agent takes it: standard base64, no `data:` prefix. */
@Serializable
data class ChatImage(
    val media_type: String,
    val data: String,
) {
    companion object {
        fun jpeg(bytes: ByteArray) = ChatImage("image/jpeg", java.util.Base64.getEncoder().encodeToString(bytes))
    }
}

@Serializable
data class InterruptChatRequest(
    val messageId: String? = null,
    val spokenText: String,
)

/** [rating] is `up` or `down` ([com.maggie.app.data.model.MessageFeedback]) (MAG-23). */
@Serializable
data class MessageFeedbackRequest(
    val rating: String,
    val comment: String? = null,
)

@Serializable
data class AgentChatResponse(
    val response: String,
    val messages: List<ChatMessage> = emptyList(),
)

@Serializable
data class TranscribeResponse(
    val raw: String = "",
    val clean: String = "",
)

/**
 * What `POST /agent/transcribe` may do to the transcript (MAG-222). [NONE] never
 * reaches the model; [AUTO] lets the fast model tidy a text that needs it, for a
 * dictation destined to be written as is.
 */
enum class TranscriptCleanup(val wire: String) {
    NONE("none"),
    AUTO("auto"),
}

@Serializable
data class TtsSynthesizeRequest(
    val text: String,
    val voice: String,
)

@Serializable
data class TtsVoiceResponse(
    val voice: String,
)

@Serializable
data class PersonalityResponse(
    val name: String = "",
)

/** `PUT /api/me/location` (MAG-650): `capturedAt` is ISO-8601 with its offset; `source` is `gps` (MAG-666: the API drops a `network` one). */
@Serializable
data class MyLocationRequest(
    val latitude: Double,
    val longitude: Double,
    val accuracy: Double,
    val capturedAt: String,
    val source: String,
)

/** `PUT /api/me/car` (MAG-650): `parkedAt` is ISO-8601 with its offset. */
@Serializable
data class MyCarRequest(
    val latitude: Double,
    val longitude: Double,
    val parkedAt: String,
)

@Serializable
data class FcmTokenRequest(
    val token: String,
    val deviceName: String? = null,
)

@Serializable
data class IngredientCreateRequest(
    val name: String,
    val category: String,
    val defaultUnit: String? = null,
    val ciqualAlimCode: String? = null,
    val kcalPer100g: Float? = null,
    val proteinPer100g: Float? = null,
    val carbsPer100g: Float? = null,
    val fatPer100g: Float? = null,
    val pieceWeightGrams: Float? = null,
)

/**
 * The day (`YYYY-MM-DD`) and the slot — a meal carries no time (MAG-251). No agenda:
 * the API files every meal in the user's « Repas » module agenda (MAG-324), and no
 * title: it names the meal after its recipes (MAG-378).
 */
@Serializable
data class MealCreateRequest(
    val date: String,
    val slot: String,
    val recipes: List<String> = emptyList(),
    // Absent: the meal follows the user's default (MAG-482).
    val guests: Int? = null,
)

/**
 * A merge-patch of a meal: only what is set is sent, the rest stays as it is. The sheet saves the
 * whole menu and the title the owner typed (MAG-378; a blank [customTitle] puts the title back to the
 * recipes' names); the week's « − / + » saves [guests] alone (MAG-628).
 */
@Serializable
data class MealUpdateRequest(
    val recipes: List<String>? = null,
    val customTitle: String? = null,
    val guests: Int? = null,
)

@Serializable
data class MealGroceryItemsRequest(val ingredients: List<MealGroceryItemChoice>)

@Serializable
data class MealGroceryItemChoice(val ingredientId: String)

@Serializable
data class RecurringGroceryItemCreateRequest(
    val product: String? = null,
    val customLabel: String? = null,
    val quantity: Float? = null,
    val unit: String? = null,
    val frequency: String,
)

@Serializable
data class ProductCreateRequest(
    val name: String,
    val category: String,
    val defaultUnit: String? = null,
    val preferredStore: String? = null,
    val fallbackStore: String? = null,
    val shelfLifeDays: Int? = null,
    val ciqualAlimCode: String? = null,
)

@Serializable
data class StoreCreateRequest(
    val name: String,
    val description: String? = null,
    val visitOrder: Int = 0,
)

@Serializable
data class AccountCreateRequest(
    val name: String,
    val type: String = "checking",
    val bank: String? = null,
    val currency: String = "EUR",
    val balanceCents: Int = 0,
    val isCushion: Boolean = false,
)

@Serializable
data class CategoryCreateRequest(
    val name: String,
    val obligation: String? = null,
    val passiveIncome: Boolean = false,
    val parent: String? = null,
    val color: String? = null,
    val icon: String? = null,
)

@Serializable
data class TransactionCreateRequest(
    val account: String,
    val amountCents: Int,
    val label: String,
    val category: String? = null,
    val currency: String = "EUR",
    val status: String = "spent",
    // yyyy-MM-dd; left out, the API books it today
    val bookedAt: String? = null,
    // Left out, the category's own flags apply (the API reads « none » as « nothing said »).
    val qualification: Qualification? = null,
)

@Serializable
data class EnvelopeCreateRequest(
    val category: String,
    val amountCents: Int,
    val year: Int,
    val mode: String = "monthly",
    val month: Int? = null,
    val currency: String = "EUR",
    val alertThresholdPercent: Int? = null,
    // Monthly only: the amounts of stretches of the year, amountCents being the rest (MAG-415).
    val seasonalAmounts: List<Season> = emptyList(),
)

/** A one-off envelope (Hellfest 2026): a name and an amount, no category and no period. */
@Serializable
data class OneOffEnvelopeCreateRequest(
    val name: String,
    val amountCents: Int,
    // No default: kotlinx leaves defaults out of the body, and the API's own default is « monthly ».
    val mode: String,
    val currency: String = "EUR",
)

/**
 * What the tablet's editor writes back to an envelope (MAG-419). A monthly envelope keeps its month
 * and its seasons; an annual one has neither (the API refuses seasons off a monthly envelope, 400);
 * a one-off one is its [name] and its amount. A null [alertThresholdPercent] puts the default back.
 */
data class EnvelopeUpdateRequest(
    val amountCents: Int,
    val mode: String,
    val month: Int? = null,
    val seasonalAmounts: List<Season> = emptyList(),
    val alertThresholdPercent: Int? = null,
    val name: String? = null,
) {
    /** The merge-patch body: nulls are spelled out, because absent would mean « unchanged ». */
    fun toJson(): JsonObject = buildJsonObject {
        put("amountCents", JsonPrimitive(amountCents))
        if (mode == ONE_OFF_MODE) {
            name?.let { put("name", JsonPrimitive(it)) }
            return@buildJsonObject
        }
        put("mode", JsonPrimitive(mode))
        put("month", month?.let(::JsonPrimitive) ?: JsonNull)
        put("alertThresholdPercent", alertThresholdPercent?.let(::JsonPrimitive) ?: JsonNull)
        put(
            "seasonalAmounts",
            buildJsonArray {
                seasonalAmounts.forEach { season ->
                    add(
                        buildJsonObject {
                            put("fromMonth", JsonPrimitive(season.fromMonth))
                            put("toMonth", JsonPrimitive(season.toMonth))
                            put("amountCents", JsonPrimitive(season.amountCents))
                        },
                    )
                }
            },
        )
    }
}

@Serializable
data class EnvelopeSplitChild(
    val envelopeId: String,
    val amountCents: Int,
)

@Serializable
data class EnvelopeSplitRequest(
    val children: List<EnvelopeSplitChild>,
)

@Serializable
data class RetrospectRequest(
    val retrospect: String,
)

@Serializable
data class LoanCreateRequest(
    val name: String,
    val principalRemainingCents: Int,
    val monthlyPaymentCents: Int,
    val annualRateBasisPoints: Int = 0,
    val lender: String? = null,
    val priority: Int = 0,
    val currency: String = "EUR",
)

/**
 * The conditions of a loan as the tablet's form writes them (MAG-523). The merge-patch spells out every
 * field, nulls included: a condition that no longer applies must be emptied, and absent would mean « unchanged ».
 */
data class LoanTermsRequest(
    val type: String,
    val annualRateBasisPoints: Int,
    val monthlyPaymentCents: Int,
    val durationMonths: Int?,
    val insuranceRateBasisPoints: Int?,
    val insuranceMonthlyCents: Int?,
    val feesCents: Int?,
    val referenceIndex: String?,
    val marginBasisPoints: Int?,
    val rateCapBasisPoints: Int?,
    val rateFloorBasisPoints: Int?,
    val steps: List<LoanStep>?,
    val deferralMonths: Int?,
    val earlyRepaymentAllowed: Boolean,
    val prepaymentPenaltyMode: String,
    val prepaymentPenaltyFixedCents: Int?,
    val minPartialRepaymentCents: Int?,
    val partialRepaymentEffect: String?,
    val noticeDays: Int?,
) {
    fun toJson(): JsonObject = buildJsonObject {
        fun number(key: String, value: Int?) = put(key, value?.let(::JsonPrimitive) ?: JsonNull)
        fun text(key: String, value: String?) = put(key, value?.let(::JsonPrimitive) ?: JsonNull)

        text("type", type)
        number("annualRateBasisPoints", annualRateBasisPoints)
        number("monthlyPaymentCents", monthlyPaymentCents)
        number("durationMonths", durationMonths)
        number("insuranceRateBasisPoints", insuranceRateBasisPoints)
        number("insuranceMonthlyCents", insuranceMonthlyCents)
        number("feesCents", feesCents)
        text("referenceIndex", referenceIndex)
        number("marginBasisPoints", marginBasisPoints)
        number("rateCapBasisPoints", rateCapBasisPoints)
        number("rateFloorBasisPoints", rateFloorBasisPoints)
        put(
            "steps",
            steps?.let { list ->
                buildJsonArray {
                    list.forEach { step ->
                        add(
                            buildJsonObject {
                                put("fromMonth", JsonPrimitive(step.fromMonth))
                                put("monthlyPaymentCents", JsonPrimitive(step.monthlyPaymentCents))
                            },
                        )
                    }
                }
            } ?: JsonNull,
        )
        number("deferralMonths", deferralMonths)
        put("earlyRepaymentAllowed", JsonPrimitive(earlyRepaymentAllowed))
        text("prepaymentPenaltyMode", prepaymentPenaltyMode)
        number("prepaymentPenaltyFixedCents", prepaymentPenaltyFixedCents)
        number("minPartialRepaymentCents", minPartialRepaymentCents)
        text("partialRepaymentEffect", partialRepaymentEffect)
        number("noticeDays", noticeDays)
    }
}

/**
 * A project as the form writes it, for `POST` and the merge-patch `PATCH` alike (MAG-519). No field
 * has a default, so every one is sent — a project moved back to « Sans date » must say
 * `targetOn: null`, which a default would leave out of the body.
 */
@Serializable
data class ProjectWriteRequest(
    val name: String,
    val amountCents: Int,
    val wellbeing: String,
    val dateMode: String,
    val targetOn: String?,
    /** IRIs: `/api/finance/projects/{id}`. */
    val dependsOn: List<String>,
    val note: String?,
)

/**
 * A training session as the form writes it, for `POST` and the merge-patch `PATCH` alike (MAG-705). No field has a
 * default, so every one is sent: a figure the user emptied says `null`, which a default would leave out of the body
 * and leave the old value in place. [distanceMeters] in whole metres, [startedAt] an ISO date-time with its offset.
 */
@Serializable
data class WorkoutWriteRequest(
    val type: String,
    val title: String,
    val startedAt: String,
    val durationMinutes: Int,
    val distanceMeters: Int?,
    val kcal: Int?,
    val avgHeartRate: Int?,
    val feeling: String?,
    val notes: String?,
)

/** One exercise of a strength session as `POST`/`PATCH /api/workouts` take it (MAG-781): no `name` nor `unit`, the catalogue gives them. */
@Serializable
data class WorkoutExerciseWrite(
    val exercise: String,
    val step: Int,
    val sets: Int,
    val target: Int,
    val targetMin: Int,
    val targetMax: Int,
    val restSeconds: Int,
    val loadKg: Double? = null,
    val tempo: Boolean = false,
    val targetRir: Int? = null,
    val cue: String? = null,
    val feeling: String? = null,
    val done: List<WorkoutSetWrite> = emptyList(),
)

/** A set done, one count in the exercise's unit. */
@Serializable
data class WorkoutSetWrite(val reps: Int? = null, val seconds: Int? = null, val meters: Int? = null, val loadKg: Double? = null)

/** `POST /api/workouts`: the strength session the Sport activity has just done (MAG-781). */
@Serializable
data class SportWorkoutCreate(
    val type: String,
    val title: String,
    val startedAt: String,
    val durationMinutes: Int,
    val source: String,
    val exercises: List<WorkoutExerciseWrite>,
    val variant: String? = null,
)

/** Merge-patch of the session done: how hard it was, and the exercises whole with their `feeling`. */
@Serializable
data class SportWorkoutFinish(val exercises: List<WorkoutExerciseWrite>, val difficulty: Int? = null)

/** `PATCH /api/workouts/{id}` with the Health Connect id of the record Maggie wrote for it (MAG-708). */
@Serializable
data class WorkoutExternalIdRequest(val externalId: String)

/**
 * The batch `POST /api/health/sync` takes (MAG-708), upserted by `externalId` (by `date` for [days]): replaying it is
 * harmless. The optional figures are null-defaulted so a missing one is left out of the body; `source` has no default
 * because the client's Json leaves defaults out.
 */
@Serializable
data class HealthSyncRequest(
    val workouts: List<SyncedWorkout>,
    val measurements: List<SyncedMeasurement>,
    val days: List<SyncedDay>,
)

/** A session read from Health Connect: [startedAt] ISO 8601 with its offset, [durationMinutes] 1..1440. */
@Serializable
data class SyncedWorkout(
    val externalId: String,
    val type: String,
    val title: String? = null,
    val startedAt: String,
    val durationMinutes: Int,
    val source: String,
)

/** A weighing or a body fat reading — each its own Health Connect record, so one of the two values only. */
@Serializable
data class SyncedMeasurement(
    val externalId: String,
    val measuredAt: String,
    val weightKg: Double? = null,
    val bodyFatPercent: Double? = null,
    val source: String,
)

/** One local day ([date] `2026-10-21`). */
@Serializable
data class SyncedDay(val date: String, val steps: Int, val activeKcal: Int)

/** What `POST /api/health/sync` did with each part of the batch. */
@Serializable
data class HealthSyncResponse(
    val workouts: HealthSyncCounts = HealthSyncCounts(),
    val measurements: HealthSyncCounts = HealthSyncCounts(),
    val days: HealthSyncCounts = HealthSyncCounts(),
)

@Serializable
data class HealthSyncCounts(val created: Int = 0, val updated: Int = 0, val unchanged: Int = 0)

/**
 * A weighing as `POST /api/body-measurements` takes it (MAG-706): at least one of the three values, [measuredAt] an
 * ISO date-time with its offset. No field has a default, so every one is sent.
 */
@Serializable
data class BodyMeasurementWriteRequest(
    val measuredAt: String,
    val weightKg: Double?,
    val bodyFatPercent: Double?,
    val waistCm: Double?,
)

/** « Écarter » (MAG-706): the merge-patch `PATCH` that sets aside a weighing, or takes it back with `false`. */
@Serializable
data class BodyMeasurementExcludeRequest(val excluded: Boolean)

/** « Mangé » (MAG-748): the planned meal alone; the API copies one serving of each recipe, once per meal. */
@Serializable
data class FoodIntakeMealRequest(val mealId: String)

/**
 * A food typed by hand (MAG-748): [eatenAt] an ISO date-time with its offset, [kcal] an integer. A macro left null is
 * not sent, and the API counts it 0.
 */
@Serializable
data class FoodIntakeWriteRequest(
    val eatenAt: String,
    val label: String,
    val kcal: Int,
    val proteinG: Double? = null,
    val carbsG: Double? = null,
    val fatG: Double? = null,
)

/**
 * An entry edited by hand (MAG-800), the merge-patch `PATCH /api/health/food-intakes/{id}`. No field has a default, so
 * every one is sent: [quantityGrams] null clears the quantity, a macro left out is 0 as in [FoodIntakeWriteRequest].
 */
@Serializable
data class FoodIntakeUpdateRequest(
    val eatenAt: String,
    val label: String,
    val quantityGrams: Double?,
    val kcal: Int,
    val proteinG: Double,
    val carbsG: Double,
    val fatG: Double,
)

/**
 * `POST /api/finance/projects/preview` (MAG-553): a project as at creation, but its dependencies are plain ids,
 * not IRIs. [scenarioId] null previews in the current scenario. Nothing is created.
 */
@Serializable
data class ProjectPreviewRequest(
    val name: String,
    val amountCents: Int,
    val wellbeing: String,
    val dateMode: String,
    val targetOn: String?,
    val dependsOn: List<String>,
    val note: String?,
    val scenarioId: String?,
)

/**
 * One source of `PUT /api/finance/projects/{id}/funding` (MAG-525). [account] is the account id of a
 * savings or capital source; [placement] the id of the simulated placement a capital source leaves (MAG-556,
 * optional, and the whole list replaces the current one: leaving it out unlinks the placement). [loan] holds the conditions of a loan source; absent, the API keeps the
 * conditions of the project's current loan.
 */
data class ProjectFundingSourceRequest(
    val kind: String,
    val amountCents: Int,
    val account: String? = null,
    val placement: String? = null,
    val loan: JsonObject? = null,
) {
    fun toJson(): JsonObject = buildJsonObject {
        put("kind", JsonPrimitive(kind))
        put("amountCents", JsonPrimitive(amountCents))
        account?.let { put("account", JsonPrimitive(it)) }
        placement?.let { put("placement", JsonPrimitive(it)) }
        loan?.let { put("loan", it) }
    }
}

/** The whole list of sources: it replaces the current one, `[]` removes them all. */
fun projectFundingBody(sources: List<ProjectFundingSourceRequest>): JsonObject = buildJsonObject {
    put("sources", buildJsonArray { sources.forEach { add(it.toJson()) } })
}

@Serializable
data class ProjectFundingResult(
    val success: Boolean = false,
    val project: Project? = null,
)

/**
 * What `GET /api/finance/projects/{id}/options` is priced with; a null parameter is left out and the
 * API takes the loan source's conditions (rate, duration, down payment) when the project has one.
 */
data class ProjectOptionsParams(
    val loanRateBasisPoints: Int? = null,
    val loanMonths: Int? = null,
    val downPaymentCents: Int? = null,
    val yieldBasisPoints: Int? = null,
)

/**
 * A placement as the form and the steppers write it, for `POST` and the merge-patch `PATCH` alike
 * (MAG-555): every field is sent, so a PATCH carries the whole placement as the screen shows it and
 * the last one to land is the placement on screen. Amounts in cents, [annualRate] in basis points.
 */
@Serializable
data class PlacementWriteRequest(
    val name: String,
    val initial: Int,
    val deposit: Int,
    val frequency: String,
    val annualRate: Int,
    val years: Int,
)

/**
 * The body of `POST /api/finance/scenarios` and `PATCH /api/finance/scenarios/{id}` (MAG-551): only the fields
 * the caller names are in it, so a rename sends `{name}` and leaves the rest as it was.
 */
class ScenarioWriteRequest private constructor(val body: JsonObject) {
    companion object {
        /** Only the name: a rename. */
        fun rename(name: String) = ScenarioWriteRequest(buildJsonObject { put("name", JsonPrimitive(name)) })

        /** Only the projects, in their order: how a new project joins a scenario. */
        fun projects(projectIds: List<String>) = ScenarioWriteRequest(
            buildJsonObject { put("projectIds", buildJsonArray { projectIds.forEach { add(JsonPrimitive(it)) } }) },
        )

        /** Everything the editor holds. [monthlySavingCents] null clears the saving. */
        fun of(
            name: String,
            projectIds: List<String>,
            repayments: List<ScenarioRepaymentRequest>,
            placementIds: List<String>,
            monthlySavingCents: Int?,
        ) = ScenarioWriteRequest(
            buildJsonObject {
                put("name", JsonPrimitive(name))
                put("projectIds", buildJsonArray { projectIds.forEach { add(JsonPrimitive(it)) } })
                put("repayments", buildJsonArray { repayments.forEach { add(it.toJson()) } })
                put("placementIds", buildJsonArray { placementIds.forEach { add(JsonPrimitive(it)) } })
                put("monthlySaving", monthlySavingCents?.let { JsonPrimitive(it) } ?: JsonNull)
            },
        )
    }
}

/** An early repayment of a scenario; a null [amountCents] repays the whole capital. */
data class ScenarioRepaymentRequest(
    val loanId: String,
    val month: String,
    val amountCents: Int?,
    val id: String? = null,
    /** `duration` or `payment` for a partial repayment; null follows the loan's offer. */
    val effect: String? = null,
) {
    fun toJson(): JsonObject = buildJsonObject {
        id?.let { put("id", JsonPrimitive(it)) }
        put("loanId", JsonPrimitive(loanId))
        put("month", JsonPrimitive(month))
        put("amountCents", amountCents?.let { JsonPrimitive(it) } ?: JsonNull)
        put("effect", effect?.let { JsonPrimitive(it) } ?: JsonNull)
    }
}

/** The name of the copy: `POST /api/finance/scenarios/{id}/duplicate` takes nothing else. */
@Serializable
data class ScenarioDuplicateRequest(val name: String)

/** Every project id, in the new order: the API refuses a partial list. */
@Serializable
data class ProjectReorderRequest(val ids: List<String>)

@Serializable
data class ProjectReorderResult(
    val success: Boolean = false,
    val projects: List<Project> = emptyList(),
)

@Serializable
data class CushionConfigRequest(
    val targetMonths: Int? = null,
    val monthlyNetIncomeCents: Int? = null,
    val rechargeCapCents: Int? = null,
    val rechargeTargetMonths: Int? = null,
    val criticalMonths: Int? = null,
    val cushionSharePercent: Int? = null,
)

@Serializable
data class TreasurySettingsRequest(
    val overdraftLimitCents: Int? = null,
    val salaryExpectedDay: Int? = null,
)

@Serializable
data class RollOverRequest(
    val fromYear: Int,
    val year: Int,
    val fromMonth: Int? = null,
    val month: Int? = null,
    val useActualSpending: Boolean = false,
)

@Serializable
data class CategorizationRuleCreateRequest(
    val labelPattern: String? = null,
    val category: String,
    // No default: it is always sent, with the category.
    val qualification: Qualification,
    val matchType: String = "contains",
    val direction: String = "any",
    val minAmountCents: Int? = null,
    val maxAmountCents: Int? = null,
    val priority: Int = 0,
    val isActive: Boolean = true,
    // Files the existing history under the rule too; written only when true.
    val applyToExisting: Boolean = false,
)

/**
 * A recurring operation as the form writes it. No defaults: the client does not encode them,
 * and a PATCH must be able to clear `endsOn` or `labelPattern` by sending null.
 */
@Serializable
data class RecurringOperationWriteRequest(
    val label: String,
    val counterpartyName: String?,
    val labelPattern: String?,
    val account: String,
    val category: String,
    val qualification: Qualification,
    val period: String,
    val dayRule: String,
    val anchorOn: String,
    val referenceAmountCents: Int,
    val referenceSource: String,
    val amountTolerancePercent: Int,
    val dateToleranceDays: Int,
    val endsOn: String?,
)

/** Attach a transaction to a due date of a series, or detach it with two nulls. */
@Serializable
data class TransactionRecurrenceRequest(
    val recurringOperation: String?,
    val recurringOccurrenceOn: String?,
)

@Serializable
data class AddGroceryItemRequest(
    val label: String,
    val quantity: Float? = null,
    val unit: String? = null,
    val storeId: String? = null,
    val storeName: String? = null,
    val category: String? = null,
    // A number of packagings instead of quantity + unit (MAG-573): the API takes one or the other.
    val packagings: Int? = null,
)

@Serializable
data class AddGroceryItemResponse(
    val success: Boolean,
    val itemCount: Int,
    // What the line holds and whether it covers the week's meals (MAG-573).
    val itemId: String? = null,
    val quantity: Float? = null,
    val unit: String? = null,
    val desiredQuantity: Double? = null,
    val desiredUnit: String? = null,
    val recipeNeed: Need? = null,
    val coversWeek: Boolean = true,
    val packagingsToCover: Int? = null,
)

@Serializable
data class EditGroceryItemRequest(
    val label: String? = null,
    val quantity: Float? = null,
    val unit: String? = null,
    val storeId: String? = null,
    val storeName: String? = null,
    val category: String? = null,
    val packagings: Int? = null,
)

@Serializable
data class ReorderGroceryItemsRequest(
    val items: List<ReorderEntry>,
)

@Serializable
data class ReorderEntry(
    val id: String,
    val position: Int,
)

@Serializable
data class EndErrandRequest(
    val storeId: String? = null,
    /** What was paid at the store's till, in cents (MAG-765); left out when not given. */
    val paidAmountCents: Int? = null,
)

@Serializable
data class EndErrandRemainingItem(
    val id: String,
    val label: String,
    val quantity: Float? = null,
    val unit: String? = null,
    val store: EndErrandRemainingStore? = null,
)

/** `store` is the store's IRI; `position` left out puts the aisle last. */
@Serializable
data class AisleCreateRequest(
    val store: String,
    val name: String,
)

@Serializable
data class ProductAislesRequest(
    val aisles: List<ProductAisle>,
)

@Serializable
data class EndErrandRemainingStore(
    val id: String,
    val name: String,
)

@Serializable
data class EndErrandRestockedProduct(
    val id: String,
    val name: String,
    val stockState: String? = null,
)

@Serializable
data class EndErrandResponse(
    val success: Boolean,
    val remainingItems: List<EndErrandRemainingItem> = emptyList(),
    val remainingCount: Int = 0,
    val restockedProducts: List<EndErrandRestockedProduct> = emptyList(),
)

/** The agent refused a decision: 404 (not yours), 409 (already decided) or 410 (expired) mean it can no longer be answered. */
class ApprovalDecisionException(val status: Int) : Exception("HTTP $status") {
    val isFinal: Boolean get() = status == 404 || status == 409 || status == 410
}

/**
 * The server turned a write down and said why (422 on a rule of the model, such as a fourth
 * category level): [message] is its own sentence, fit to show as it is.
 */
class ApiRefusalException(val status: Int, message: String) : Exception(message)

/** A timer change the API refused (400) or does not know (404); [timer] is how it stands, when the API says. */
class CookingTimerRefusedException(val status: Int, message: String, val timer: CookingTimer?) : Exception(message)

private val REFUSAL_JSON = Json { ignoreUnknownKeys = true; isLenient = true }

/** The `detail` (or `hydra:description`, `message`, `error`) of an error body, falling back to a generic sentence. */
internal fun refusalMessage(status: Int, body: String): String {
    val parsed = runCatching { REFUSAL_JSON.parseToJsonElement(body).jsonObject }.getOrNull()
    val text = listOf("detail", "hydra:description", "message", "error")
        .firstNotNullOfOrNull { key -> (parsed?.get(key) as? JsonPrimitive)?.contentOrNull?.takeIf { it.isNotBlank() } }
    return text ?: "Le serveur a refusé la modification (HTTP $status)."
}

private val MERGE_PATCH = ContentType("application", "merge-patch+json")

/** The API's cap for `/api/body-measurements` (MAG-706): a year of weighings, several a day, fits in one page. */
private const val BODY_MEASUREMENTS_PER_PAGE = 1000

class MaggieApiService(
    val client: HttpClient,
    /** Reads signed addresses (MAG-1103): carries no bearer, whatever host the address is on. */
    private val unauthenticatedClient: HttpClient = HttpClient(io.ktor.client.engine.okhttp.OkHttp),
) {
    private val baseUrl = BuildConfig.API_BASE_URL

    private companion object {
        // The next request waits for the interruption to be recorded: it must not wait forever.
        const val INTERRUPT_TIMEOUT_MS = 5_000L
    }

    /**
     * Asks for the whole collection in one response. API Platform serves 30 members a page and the
     * app reads no further, so a displayed list (the agenda, the tasks...) lost its 31st item
     * (MAG-430). Infinite-scroll screens do not call this.
     */
    private fun HttpRequestBuilder.withoutPagination() {
        url.parameters.append("pagination", "false")
    }

    /**
     * The events that overlap the period: [periodStart] and [periodEnd] are ISO-8601 instants with
     * their offset (`2026-10-01T00:00:00+02:00`). An event belongs to the period when it ends
     * after it starts and starts before it ends.
     */
    suspend fun getEvents(periodStart: String, periodEnd: String): List<Event> {
        return client.get("$baseUrl/api/events") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
            url.parameters.append("endAt[after]", periodStart)
            url.parameters.append("startAt[before]", periodEnd)
        }.body<ApiCollection<Event>>().member
    }

    /**
     * The events meeting the period with their recurring series already unfolded into occurrences (MAG-589): an
     * occurrence carries its own start and end and its series' id. Cancelled ones are left out; the order is not
     * promised.
     */
    suspend fun getExpandedEvents(periodStart: String, periodEnd: String): List<Event> {
        return client.get("$baseUrl/api/events") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
            url.parameters.append("expand", "true")
            url.parameters.append("endAt[after]", periodStart)
            url.parameters.append("startAt[before]", periodEnd)
        }.body<ApiCollection<Event>>().member
    }

    suspend fun getEvent(id: String): Event {
        return client.get("$baseUrl/api/events/$id") {
            accept(ContentType("application", "ld+json"))
        }.body()
    }

    suspend fun getRecurringEventsBefore(before: String): List<Event> {
        return client.get("$baseUrl/api/events") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
            url.parameters.append("exists[rrule]", "true")
            url.parameters.append("startAt[strictly_before]", before)
        }.body<ApiCollection<Event>>().member
    }

    suspend fun createEvent(request: EventCreateRequest): Event {
        return client.post("$baseUrl/api/events") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.body()
    }

    suspend fun updateEvent(id: String, data: JsonObject): Event {
        return client.patch("$baseUrl/api/events/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(data)
        }.body()
    }

    suspend fun deleteEvent(id: String) {
        client.delete("$baseUrl/api/events/$id")
    }

    suspend fun getTasks(): List<Task> {
        return client.get("$baseUrl/api/tasks") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
        }.body<ApiCollection<Task>>().member
    }

    suspend fun getTask(id: String): Task {
        return client.get("$baseUrl/api/tasks/$id") {
            accept(ContentType("application", "ld+json"))
        }.body()
    }

    suspend fun getUndoneTasks(dueDateBefore: String? = null): List<Task> {
        return client.get("$baseUrl/api/tasks") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
            url.parameters.append("exists[completedAt]", "false")
            dueDateBefore?.let { url.parameters.append("dueDate[before]", it) }
        }.body<ApiCollection<Task>>().member
    }

    /** A task's subtasks, in Google's order (MAG-404). */
    suspend fun getSubtasks(parentIri: String): List<Task> {
        return client.get("$baseUrl/api/tasks") {
            accept(ContentType("application", "ld+json"))
            url.parameters.append("parent", parentIri)
            url.parameters.append("order[position]", "asc")
        }.body<ApiCollection<Task>>().member
    }

    /** The tasks of « Aujourd'hui »: a read-only view, in the order to show (MAG-405). */
    suspend fun getTodayTasks(): List<Task> {
        return client.get("$baseUrl/api/tasks/view/today") {
            accept(ContentType("application", "ld+json"))
        }.orRefusal().body<ApiCollection<Task>>().member
    }

    /** The [limit] last tasks done from [after] (included) to [before] (excluded) (ISO-8601 with offset), the latest first; 404 when the module is absent. */
    suspend fun getTasksCompletedBetween(after: String, before: String, limit: Int): List<Task> {
        return client.get("$baseUrl/api/tasks") {
            accept(ContentType("application", "ld+json"))
            url.parameters.append("completedAt[after]", after)
            url.parameters.append("completedAt[strictly_before]", before)
            url.parameters.append("order[completedAt]", "desc")
            url.parameters.append("itemsPerPage", limit.toString())
        }.orRefusal().body<ApiCollection<Task>>().member
    }

    /** The open tasks due on [date] (`YYYY-MM-DD`), at most [limit], in no particular order; 404 when the module is absent. */
    suspend fun getOpenTasksDueOn(date: String, limit: Int): List<Task> {
        return client.get("$baseUrl/api/tasks") {
            accept(ContentType("application", "ld+json"))
            url.parameters.append("exists[completedAt]", "false")
            url.parameters.append("dueDate[after]", date)
            url.parameters.append("dueDate[before]", date)
            url.parameters.append("itemsPerPage", limit.toString())
        }.orRefusal().body<ApiCollection<Task>>().member
    }

    /** One read of a task view (MAG-408); only « done » is paged, from [page] 1. */
    suspend fun getTaskView(view: String, page: Int? = null): TaskViewResponse {
        return client.get("$baseUrl/api/tasks/view/$view") {
            accept(ContentType("application", "ld+json"))
            page?.let { url.parameters.append("page", it.toString()) }
        }.body()
    }

    // The day (MAG-497): plain JSON; a refused list (400: six slots, a task twice) carries its reason in `error`.
    suspend fun getDayPlan(date: String): DayPlan {
        return client.get("$baseUrl/api/day-plans/$date") {
            accept(ContentType.Application.Json)
        }.orRefusal().body()
    }

    /** The morning's five for [date] (MAG-498), read without writing anything. */
    suspend fun getDayProposal(date: String): DayProposal {
        return client.get("$baseUrl/api/day-plans/$date/proposal") {
            accept(ContentType.Application.Json)
        }.orRefusal().body()
    }

    /** Replaces the day's whole list of slots, in order; the answer is the day as [getDayPlan] reads it. */
    suspend fun updateDayPlan(date: String, request: DayPlanUpdateRequest): DayPlan {
        return client.put("$baseUrl/api/day-plans/$date") {
            contentType(ContentType.Application.Json)
            accept(ContentType.Application.Json)
            setBody(request)
        }.orRefusal().body()
    }

    /** The reward [subjectId] earned (MAG-508); `null` on 404, a tick that earned none. */
    suspend fun getReward(subjectType: String, subjectId: String): Reward? {
        val response = client.get("$baseUrl/api/rewards/$subjectType/$subjectId") {
            accept(ContentType.Application.Json)
        }
        if (response.status.value == 404) return null
        return response.orRefusal().body()
    }

    /** The constellation of [month] (`YYYY-MM`, MAG-509), the current month in the user's zone when `null`. */
    suspend fun getStars(month: String? = null): Stars {
        return client.get("$baseUrl/api/stars") {
            accept(ContentType.Application.Json)
            month?.let { parameter("month", it) }
        }.orRefusal().body()
    }

    /**
     * A button of a task reminder (MAG-510): `start`, `in10`, `tonight`, `done` or `tomorrow`.
     * A reminder answers once: a refusal (409 — answered already, tonight passed, tomorrow full;
     * 404 — gone) is an [ApiRefusalException] carrying the status.
     */
    suspend fun answerTaskReminder(reminderId: String, action: String): TaskReminderAnswer {
        return client.post("$baseUrl/api/task-reminders/$reminderId/action") {
            contentType(ContentType.Application.Json)
            accept(ContentType.Application.Json)
            setBody(buildJsonObject { put("action", action) })
        }.orRefusal().body()
    }

    /**
     * « Ajouter à la liste » (MAG-570): [action] `add` puts the missing product of a shortage alert on the
     * shopping list. A refusal (400 unknown action, 404 gone, 409 already resolved) is an [ApiRefusalException].
     */
    suspend fun answerShortageAlert(shortageId: String, action: String): ShortageAlertAnswer {
        return client.post("$baseUrl/api/shortage-alerts/$shortageId/action") {
            contentType(ContentType.Application.Json)
            accept(ContentType.Application.Json)
            setBody(buildJsonObject { put("action", action) })
        }.orRefusal().body()
    }

    /** The make-up Maggie proposed for a missed session (MAG-772). */
    suspend fun getWorkoutMakeup(id: String): WorkoutMakeup {
        return client.get("$baseUrl/api/workout-makeups/$id") {
            accept(ContentType.Application.Json)
        }.orRefusal().body()
    }

    /** Chooses [option] (`softer`, `shorter`, `tomorrow`) for a make-up; a refusal (409 already chosen or overtaken, 404 gone) is an [ApiRefusalException]. */
    suspend fun chooseWorkoutMakeup(id: String, option: String) {
        client.post("$baseUrl/api/workout-makeups/$id/choose") {
            contentType(ContentType.Application.Json)
            accept(ContentType.Application.Json)
            setBody(buildJsonObject { put("option", option) })
        }.orRefusal()
    }

    // Routines (MAG-511): plain JSON; a refusal (400) carries its reason in `error`.

    /** Every routine, active or not, by hour then title. */
    suspend fun getRoutines(): List<Routine> {
        return client.get("$baseUrl/api/routines") {
            accept(ContentType.Application.Json)
        }.orRefusal().body<ApiCollection<Routine>>().member
    }

    /** The routines due on [date] (`YYYY-MM-DD`), by moment, each with that day's tick (MAG-512). */
    suspend fun getRoutinesDay(date: String): RoutineDayView {
        return client.get("$baseUrl/api/routines/day/$date") {
            accept(ContentType.Application.Json)
        }.orRefusal().body()
    }

    /** A new routine: `title`, `anchor`, `anchorTime`, `recurrence`, `active`, `remind`. */
    suspend fun createRoutine(data: JsonObject): Routine {
        return client.post("$baseUrl/api/routines") {
            contentType(ContentType.Application.Json)
            accept(ContentType.Application.Json)
            setBody(data)
        }.orRefusal().body()
    }

    /** Only the fields present are changed. */
    suspend fun updateRoutine(id: String, data: JsonObject): Routine {
        return client.patch("$baseUrl/api/routines/$id") {
            contentType(ContentType.Application.Json)
            accept(ContentType.Application.Json)
            setBody(data)
        }.orRefusal().body()
    }

    /** The routine and its ticks. */
    suspend fun deleteRoutine(id: String) {
        client.delete("$baseUrl/api/routines/$id").orRefusal()
    }

    /** Ticks (PUT) or unticks (DELETE) [date], `YYYY-MM-DD`; both idempotent, both answer the routine. */
    suspend fun setRoutineCheck(id: String, date: String, checked: Boolean): Routine {
        val url = "$baseUrl/api/routines/$id/checks/$date"
        val response = if (checked) {
            client.put(url) { accept(ContentType.Application.Json) }
        } else {
            client.delete(url) { accept(ContentType.Application.Json) }
        }
        return response.orRefusal().body()
    }

    suspend fun createTask(request: TaskCreateRequest): Task {
        return client.post("$baseUrl/api/tasks") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.body()
    }

    suspend fun updateTask(id: String, data: JsonObject): Task {
        return client.patch("$baseUrl/api/tasks/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(data)
        }.body()
    }

    suspend fun deleteTask(id: String) {
        client.delete("$baseUrl/api/tasks/$id")
    }

    suspend fun getAgendas(): List<Agenda> {
        return client.get("$baseUrl/api/agendas") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
        }.body<ApiCollection<Agenda>>().member
    }

    /** The internal agendas the modules keep (Repas, Maggie, Santé, Finance, Tâches…): left out of [getAgendas]. */
    suspend fun getModuleAgendas(): List<Agenda> {
        return client.get("$baseUrl/api/agendas") {
            accept(ContentType("application", "ld+json"))
            parameter("exists[module]", "true")
            withoutPagination()
        }.body<ApiCollection<Agenda>>().member
    }

    suspend fun getAgenda(id: String): Agenda {
        return client.get("$baseUrl/api/agendas/$id") {
            accept(ContentType("application", "ld+json"))
        }.body()
    }

    suspend fun createAgenda(request: AgendaCreateRequest): Agenda {
        return client.post("$baseUrl/api/agendas") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.body()
    }

    suspend fun updateAgenda(id: String, data: JsonObject): Agenda {
        return client.patch("$baseUrl/api/agendas/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(data)
        }.body()
    }

    suspend fun deleteAgenda(id: String) {
        client.delete("$baseUrl/api/agendas/$id")
    }

    // Google Calendar
    suspend fun getGoogleCalendars(): List<GoogleCalendar> {
        return client.get("$baseUrl/api/calendar/google/calendars") {
            accept(ContentType.Application.Json)
        }.body()
    }

    suspend fun importGoogleCalendar(request: GoogleCalendarImportRequest): Agenda {
        return client.post("$baseUrl/api/calendar/google/import") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.body()
    }

    suspend fun exportToGoogleCalendar(agendaId: String) {
        client.post("$baseUrl/api/calendar/google/export") {
            contentType(ContentType.Application.Json)
            setBody(mapOf("agendaId" to agendaId))
        }
    }

    // User
    suspend fun getMe(): User {
        return client.get("$baseUrl/api/users/me") {
            accept(ContentType("application", "ld+json"))
        }.body()
    }

    suspend fun updateUser(id: String, data: JsonObject): User {
        return client.patch("$baseUrl/api/users/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(data)
        }.body()
    }

    // User Preferences
    suspend fun getUserPreferences(): UserPreference {
        return client.get("$baseUrl/api/user_preferences/me") {
            accept(ContentType("application", "ld+json"))
        }.body()
    }

    suspend fun updateUserPreferences(data: JsonObject): UserPreference {
        return client.patch("$baseUrl/api/user_preferences/me") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(data)
        }.body()
    }

    // Task settings (MAG-407): the order levels and the alert schedule. Plain JSON, not
    // API Platform; a refused write (400) carries its reason in `error`.
    suspend fun getTaskSettings(): TaskSettings {
        return client.get("$baseUrl/api/task-settings/me") {
            accept(ContentType.Application.Json)
        }.orRefusal().body()
    }

    /**
     * A partial write: only the keys of [changes] (e.g. `{"alertSchedule":{"high":{"overdueEveryDays":null}}}`)
     * change; the answer is the whole settings. A JSON object, so a `null` is sent, not dropped.
     */
    suspend fun updateTaskSettings(changes: JsonObject): TaskSettings {
        return client.put("$baseUrl/api/task-settings/me") {
            contentType(ContentType.Application.Json)
            accept(ContentType.Application.Json)
            setBody(changes)
        }.orRefusal().body()
    }

    /** Five real open tasks in the order the user's levels give them, for « Ce qui passe en premier ». */
    suspend fun getTaskOrderPreview(): List<TaskOrderPreviewItem> {
        return client.get("$baseUrl/api/task-settings/me/preview") {
            accept(ContentType.Application.Json)
        }.orRefusal().body<ApiCollection<TaskOrderPreviewItem>>().member
    }

    // Meal settings (MAG-483): the default number of guests. Plain JSON; a refused write (400) says why in `error`.
    suspend fun getMealSettings(): MealSettings {
        return client.get("$baseUrl/api/meal-settings/me") {
            accept(ContentType.Application.Json)
        }.orRefusal().body()
    }

    suspend fun updateMealSettings(values: MealSettingsValues): MealSettings {
        return client.put("$baseUrl/api/meal-settings/me") {
            contentType(ContentType.Application.Json)
            accept(ContentType.Application.Json)
            setBody(values)
        }.orRefusal().body()
    }

    // Chat — agent-owned endpoints
    suspend fun getMessages(userId: String = "default", afterDate: String? = null): List<ChatMessage> {
        return client.get("$baseUrl/agent/messages") {
            url.parameters.append("user_id", userId)
            afterDate?.let { url.parameters.append("after", it) }
        }.body()
    }

    /** The newest voice message of the morning digest, whatever its day; null when there is none (MAG-773). */
    suspend fun getLatestDigestVoice(): ChatMessage? {
        return client.get("$baseUrl/agent/messages") {
            url.parameters.append("screen", "digest")
            url.parameters.append("withAudio", "true")
            url.parameters.append("limit", "1")
        }.orRefusal().body<List<ChatMessage>>().firstOrNull()
    }

    /** The newest digest message (its block carries the text and the opening), whatever its day; null when there is none (MAG-808). */
    suspend fun getLatestDigest(): ChatMessage? {
        return client.get("$baseUrl/agent/messages") {
            url.parameters.append("screen", "digest")
            url.parameters.append("limit", "1")
        }.orRefusal().body<List<ChatMessage>>().firstOrNull()
    }

    /** The first opening of the digest screen (MAG-808): sets `openedAt` on the message's block once; a second call changes nothing. */
    suspend fun markDigestOpened(messageId: String) {
        client.post("$baseUrl/agent/messages/$messageId/digest/opened").orRefusal()
    }

    /**
     * The short signed URL of a voice message's audio (MAG-686): the call is authenticated, the URL
     * it returns is not and goes to the player as it is. 403 for another user's message, 404 without audio.
     */
    suspend fun getMessageAudio(messageId: String): SignedAudio {
        val signed: SignedAudio = client.get("$baseUrl/agent/messages/$messageId/audio").orRefusal().body()
        return if (signed.url.startsWith("/")) signed.copy(url = baseUrl + signed.url) else signed
    }

    /**
     * The bytes of a photo of a message (MAG-1103): the call that gives its signed address carries
     * the bearer, the read of the image does not — the storage refuses a request signed twice.
     */
    suspend fun getMessagePhoto(messageId: String, index: Int): ByteArray {
        val signed: SignedPhoto = client.get("$baseUrl/agent/messages/$messageId/photos/$index").orRefusal().body()
        val address = if (signed.url.startsWith("/")) baseUrl + signed.url else signed.url
        return unauthenticatedClient.get(address).orRefusal().body()
    }

    suspend fun sendChat(
        message: String,
        screenContext: String? = null,
        userId: String = "default",
        image: ChatImage? = null,
        spoken: Boolean = false,
        inReplyTo: ReplyTo? = null,
        inCar: Boolean = false,
        images: List<ChatImage>? = null,
    ): AgentChatResponse {
        return client.post("$baseUrl/agent/chat") {
            waitForAgentReply()
            contentType(ContentType.Application.Json)
            setBody(
                AgentChatRequest(
                    message = message,
                    user_id = userId,
                    screen_context = screenContext,
                    image = image,
                    images = images,
                    spoken = spoken,
                    in_reply_to = inReplyTo,
                    in_car = inCar,
                ),
            )
        }.body()
    }

    /** Tells the agent what of an answer was heard or shown before the user cut Maggie off (MAG-223). */
    suspend fun interruptChat(messageId: String?, spokenText: String): ChatMessage {
        return withTimeout(INTERRUPT_TIMEOUT_MS) {
            client.post("$baseUrl/agent/chat/interrupt") {
                contentType(ContentType.Application.Json)
                setBody(InterruptChatRequest(messageId = messageId, spokenText = spokenText))
            }.body()
        }
    }

    suspend fun getMessagesPaginated(
        userId: String = "default",
        beforeId: String? = null,
        limit: Int = 20,
    ): List<ChatMessage> {
        return client.get("$baseUrl/agent/messages") {
            url.parameters.append("user_id", userId)
            url.parameters.append("limit", limit.toString())
            beforeId?.let { url.parameters.append("before", it) }
        }.body()
    }

    suspend fun searchMessages(
        query: String,
        userId: String = "default",
        limit: Int = 20,
    ): List<ChatMessage> {
        return client.get("$baseUrl/agent/messages/search") {
            url.parameters.append("q", query)
            url.parameters.append("user_id", userId)
            url.parameters.append("limit", limit.toString())
        }.body()
    }

    suspend fun getMessageContext(
        messageId: String,
        userId: String = "default",
    ): MessageContextResponse {
        return client.get("$baseUrl/agent/messages/context") {
            url.parameters.append("around", messageId)
            url.parameters.append("user_id", userId)
        }.body()
    }

    // Contexts — agent endpoint
    suspend fun getContexts(includeClosed: Boolean = false): List<Context> {
        return client.get("$baseUrl/agent/contexts") {
            if (includeClosed) url.parameters.append("includeClosed", "true")
        }.body()
    }

    // The client does not `expectSuccess`: a 404 or a 401 must read as a failure, or a
    // deletion that did not happen would look done (MAG-342).
    suspend fun deleteContext(id: String) {
        val response = client.delete("$baseUrl/agent/contexts/$id")
        if (!response.status.isSuccess()) throw IllegalStateException("DELETE context $id: HTTP ${response.status.value}")
    }

    suspend fun deleteMessage(id: String) {
        val response = client.delete("$baseUrl/agent/messages/$id")
        if (!response.status.isSuccess()) throw IllegalStateException("DELETE message $id: HTTP ${response.status.value}")
    }

    /**
     * The owner's thumb on one of Maggie's answers (MAG-23). Rating again replaces it. The
     * answer the agent sends back is not read: the chat already shows what was chosen.
     */
    suspend fun rateMessage(id: String, rating: String, comment: String? = null) {
        val response = client.put("$baseUrl/agent/messages/$id/feedback") {
            contentType(ContentType.Application.Json)
            setBody(MessageFeedbackRequest(rating = rating, comment = comment))
        }
        if (!response.status.isSuccess()) throw IllegalStateException("PUT feedback $id: HTTP ${response.status.value}")
    }

    suspend fun clearMessageFeedback(id: String) {
        val response = client.delete("$baseUrl/agent/messages/$id/feedback")
        if (!response.status.isSuccess()) throw IllegalStateException("DELETE feedback $id: HTTP ${response.status.value}")
    }

    // Chat streaming — AG-UI SSE endpoint
    // [idempotencyKey] is one per message composed: a retry passes the key of the first send,
    // so the agent that already received it answers once (MAG-363).
    fun sendChatStream(
        message: String,
        screenContext: String? = null,
        idempotencyKey: String = java.util.UUID.randomUUID().toString(),
        image: ChatImage? = null,
        replaces: String? = null,
        spoken: Boolean = false,
        inCar: Boolean = false,
        images: List<ChatImage>? = null,
    ): Flow<AgUiEvent> = kotlinx.coroutines.flow.flow {
        try {
            val response = client.post("$baseUrl/agent/chat/stream") {
                waitForAgentStream()
                contentType(ContentType.Application.Json)
                setBody(
                    AgentChatRequest(
                        message = message,
                        screen_context = screenContext,
                        idempotency_key = idempotencyKey,
                        image = image,
                        images = images,
                        replaces = replaces,
                        spoken = spoken,
                        in_car = inCar,
                    ),
                )
            }
            val status = response.status.value
            if (status != 200) {
                emit(AgUiEvent.Error("HTTP $status"))
            } else {
                val channel = response.bodyAsChannel()
                AgUiStreamParser.parseStream(channel).collect { emit(it) }
            }
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            // The question never left the phone: the caller may send it again, nothing was stored.
            if (e is ConnectException || e is UnknownHostException || e is ConnectTimeoutException) throw e
            // Anything later may have reached the agent, which stores the question before it answers.
            emit(AgUiEvent.Error("${e::class.simpleName}: ${e.message ?: "Stream error"}"))
        }
    }

    /**
     * Sends a message while Maggie answers (MAG-1085) and reads the reply only up to its first
     * event after `RUN_STARTED`: a `joined_turn` says the message joined the turn being shown,
     * anything else that it opens a turn of its own, whose answer comes by the `chat` topic.
     * A network failure throws: the message may not have left.
     */
    suspend fun steerChat(message: String, idempotencyKey: String, inCar: Boolean = false): AgUiEvent.JoinedTurn? {
        val response = client.post("$baseUrl/agent/chat/stream") {
            waitForAgentStream()
            contentType(ContentType.Application.Json)
            setBody(AgentChatRequest(message = message, idempotency_key = idempotencyKey, in_car = inCar))
        }
        if (response.status.value != 200) throw IllegalStateException("POST chat/stream: HTTP ${response.status.value}")
        val channel = response.bodyAsChannel()
        try {
            return AgUiStreamParser.parseStream(channel)
                .firstOrNull { it !is AgUiEvent.RunStarted } as? AgUiEvent.JoinedTurn
        } finally {
            channel.cancel(null)
        }
    }

    /**
     * Whisper, with [cleanup] saying whether the model may tidy what it heard.
     *
     * Talking to Maggie asks for none: she reads through a hesitation herself, and the
     * cleanup was a second model call on every sentence (MAG-222). A dictation meant
     * to be written as is passes [TranscriptCleanup.AUTO].
     */
    suspend fun transcribe(audioFile: File, cleanup: TranscriptCleanup = TranscriptCleanup.NONE): String {
        val response = client.submitFormWithBinaryData(
            url = "$baseUrl/agent/transcribe",
            formData = formData {
                append("audio", audioFile.readBytes(), Headers.build {
                    append(HttpHeaders.ContentDisposition, "filename=\"${audioFile.name}\"")
                    append(HttpHeaders.ContentType, audioContentType(audioFile))
                })
                append("cleanup", cleanup.wire)
            },
        )
        if (!response.status.isSuccess()) {
            // FastAPI HTTPException payloads use {"detail": "..."} as JSON;
            // fall back to the raw body when the server returned plain text.
            val body = response.bodyAsText()
            val detail = Regex("\"detail\"\\s*:\\s*\"([^\"]+)\"").find(body)?.groupValues?.get(1)
            throw IllegalStateException(detail ?: body.ifBlank { "HTTP ${response.status.value}" })
        }
        val parsed: TranscribeResponse = response.body()
        return parsed.clean.ifBlank { parsed.raw }
    }

    // FCM Token
    // The client does not `expectSuccess`: a refused registration must still read as one,
    // or the device looks registered and no push ever reaches it.
    suspend fun registerFcmToken(token: String, deviceName: String? = null) {
        val response = client.post("$baseUrl/api/fcm_tokens") {
            contentType(ContentType.Application.Json)
            setBody(FcmTokenRequest(token = token, deviceName = deviceName))
        }
        if (!response.status.isSuccess()) throw IllegalStateException("HTTP ${response.status.value}")
    }

    // The token goes in the body, never in the path: a path lands in the access logs.
    suspend fun unregisterFcmToken(token: String) {
        val response = client.delete("$baseUrl/api/fcm_tokens") {
            contentType(ContentType.Application.Json)
            setBody(FcmTokenRequest(token = token))
        }
        if (!response.status.isSuccess()) throw IllegalStateException("HTTP ${response.status.value}")
    }

    // Where the owner is and where the car is parked (MAG-650): the last value only, no history.
    // A 4xx other than 408 / 429 is the API refusing this very report, which sending it again
    // will not change: it is told apart from a network or server failure, which is worth a retry.
    suspend fun putMyLocation(latitude: Double, longitude: Double, accuracy: Double, capturedAt: String, source: String) {
        val response = client.put("$baseUrl/api/me/location") {
            contentType(ContentType.Application.Json)
            setBody(MyLocationRequest(latitude, longitude, accuracy, capturedAt, source))
        }
        response.requireReported()
    }

    suspend fun putMyCar(latitude: Double, longitude: Double, parkedAt: String) {
        val response = client.put("$baseUrl/api/me/car") {
            contentType(ContentType.Application.Json)
            setBody(MyCarRequest(latitude, longitude, parkedAt))
        }
        response.requireReported()
    }

    private fun HttpResponse.requireReported() {
        if (status.isSuccess()) return
        val code = status.value
        if (code in 400..499 && code != 408 && code != 429) throw ApiRefusalException(code, "HTTP $code")
        throw IllegalStateException("HTTP $code")
    }

    // Recipes
    suspend fun getRecipes(): List<Recipe> {
        return client.get("$baseUrl/api/recipes") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
        }.body<ApiCollection<Recipe>>().member
    }

    suspend fun getRecipe(id: String): Recipe {
        return client.get("$baseUrl/api/recipes/$id") {
            accept(ContentType("application", "ld+json"))
        }.body()
    }

    /** The recipe with its quantities scaled by the API to [guests] people; nothing is stored (MAG-483). */
    suspend fun getScaledRecipe(id: String, guests: Int): Recipe {
        return client.get("$baseUrl/api/recipes/$id") {
            accept(ContentType("application", "ld+json"))
            url.parameters.append("guests", guests.toString())
        }.orRefusal().body()
    }

    // A 400 names the step or the field it refuses (MAG-490): the refusal carries that sentence.
    suspend fun createRecipe(data: JsonObject): Recipe {
        return client.post("$baseUrl/api/recipes") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(data)
        }.orRefusal().body()
    }

    suspend fun updateRecipe(id: String, data: JsonObject): Recipe {
        return client.patch("$baseUrl/api/recipes/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(data)
        }.orRefusal().body()
    }

    // Cooking timers (MAG-582): plain JSON, a change is an action.
    suspend fun getCookingTimers(): List<CookingTimer> {
        return client.get("$baseUrl/api/cooking/timers") {
            accept(ContentType.Application.Json)
            url.parameters.append("status", "running,paused,done")
        }.orRefusal().body<CookingTimerList>().member
    }

    suspend fun startCookingTimer(request: CookingTimerStartRequest): CookingTimer {
        return client.post("$baseUrl/api/cooking/timers") {
            contentType(ContentType.Application.Json)
            accept(ContentType.Application.Json)
            setBody(request)
        }.orRefusal().body()
    }

    /** A refusal (400) carries the timer as it stands: [CookingTimerRefusedException.timer]. */
    suspend fun changeCookingTimer(id: String, request: CookingTimerChangeRequest): CookingTimer {
        val response = client.patch("$baseUrl/api/cooking/timers/$id") {
            contentType(ContentType.Application.Json)
            accept(ContentType.Application.Json)
            setBody(request)
        }
        if (!response.status.isSuccess()) {
            val body = response.bodyAsText()
            val timer = runCatching {
                REFUSAL_JSON.parseToJsonElement(body).jsonObject["timer"]
                    ?.let { REFUSAL_JSON.decodeFromJsonElement(CookingTimer.serializer(), it) }
            }.getOrNull()
            throw CookingTimerRefusedException(response.status.value, refusalMessage(response.status.value, body), timer)
        }
        return response.body()
    }

    // Activity status (MAG-613): the activity in progress, addressed by its name.
    /** `null` on 404: nothing in progress. */
    suspend fun getActivityStatus(activity: String): ActivityStatus? {
        val response = client.get("$baseUrl/api/activity-status/$activity") {
            accept(ContentType.Application.Json)
        }
        if (response.status.value == 404) return null
        return response.orRefusal().body()
    }

    suspend fun putActivityStatus(activity: String, request: ActivityStatusRequest) {
        client.put("$baseUrl/api/activity-status/$activity") {
            contentType(ContentType.Application.Json)
            accept(ContentType.Application.Json)
            setBody(request)
        }.orRefusal()
    }

    suspend fun deleteActivityStatus(activity: String) {
        client.delete("$baseUrl/api/activity-status/$activity") {
            accept(ContentType.Application.Json)
        }.orRefusal()
    }

    /** The user's whole utensil catalogue, by name. */
    suspend fun getUtensils(): List<Utensil> {
        return client.get("$baseUrl/api/utensils") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
            url.parameters.append("order[name]", "asc")
        }.orRefusal().body<ApiCollection<Utensil>>().member
    }

    suspend fun getRecipeDeletionImpact(id: String): RecipeDeletionImpact {
        return client.get("$baseUrl/api/recipes/$id/deletion-impact") {
            accept(ContentType.Application.Json)
        }.body()
    }

    suspend fun deleteRecipe(id: String) {
        client.delete("$baseUrl/api/recipes/$id")
    }

    // Ingredients
    suspend fun getIngredients(): List<Ingredient> {
        return client.get("$baseUrl/api/ingredients") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
        }.body<ApiCollection<Ingredient>>().member
    }

    suspend fun createIngredient(request: IngredientCreateRequest): Ingredient {
        return client.post("$baseUrl/api/ingredients") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.body()
    }

    suspend fun getIngredient(id: String): Ingredient {
        return client.get("$baseUrl/api/ingredients/$id") {
            accept(ContentType("application", "ld+json"))
        }.orRefusal().body()
    }

    /** A merge-patch of just the [fields] that changed (MAG-1058); a refusal carries the API's message. */
    suspend fun updateIngredient(id: String, fields: JsonObject): Ingredient {
        return client.patch("$baseUrl/api/ingredients/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(fields)
        }.orRefusal().body()
    }

    suspend fun deleteIngredient(id: String) {
        client.delete("$baseUrl/api/ingredients/$id").orRefusal()
    }

    // Ciqual Foods
    suspend fun searchCiqualFoods(query: String): List<CiqualFood> {
        return client.get("$baseUrl/ciqual/foods") {
            url.parameters.append("q", query)
            url.parameters.append("limit", "20")
        }.body()
    }

    suspend fun getCiqualFood(alimCode: String): CiqualFood {
        return client.get("$baseUrl/ciqual/foods/$alimCode").orRefusal().body()
    }

    // Meals
    /** [fromDay] and [toDay] are days (`YYYY-MM-DD`), both ends included. */
    suspend fun getMeals(fromDay: String? = null, toDay: String? = null): List<Meal> {
        return client.get("$baseUrl/api/meals") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
            url.parameters.append("order[date]", "asc")
            fromDay?.let { url.parameters.append("date[after]", it) }
            toDay?.let { url.parameters.append("date[before]", it) }
        }.body<ApiCollection<Meal>>().member
    }

    suspend fun getMeal(id: String): Meal {
        return client.get("$baseUrl/api/meals/$id") {
            accept(ContentType("application", "ld+json"))
        }.orRefusal().body()
    }

    suspend fun createMeal(request: MealCreateRequest): Meal {
        return client.post("$baseUrl/api/meals") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.orRefusal().body()
    }

    suspend fun updateMeal(id: String, request: MealUpdateRequest): Meal {
        return client.patch("$baseUrl/api/meals/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.orRefusal().body()
    }

    suspend fun deleteMeal(id: String) {
        client.delete("$baseUrl/api/meals/$id").orRefusal()
    }

    suspend fun getMealGroceryPreview(mealId: String): MealGroceryPreview {
        return client.get("$baseUrl/api/meals/$mealId/grocery_preview") {
            accept(ContentType.Application.Json)
        }.body()
    }

    /** Puts the chosen ingredients of the meal on the list, in packagings; answers the preview as it now stands. */
    suspend fun addMealGroceryItems(mealId: String, request: MealGroceryItemsRequest): MealGroceryPreview {
        return client.post("$baseUrl/api/meals/$mealId/grocery_items") {
            contentType(ContentType.Application.Json)
            accept(ContentType.Application.Json)
            setBody(request)
        }.body()
    }

    // Grocery Lists
    suspend fun getGroceryLists(): List<GroceryList> {
        return client.get("$baseUrl/api/grocery_lists") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
        }.orRefusal().body<ApiCollection<GroceryList>>().member
    }

    suspend fun getGroceryList(id: String): GroceryList {
        return client.get("$baseUrl/api/grocery_lists/$id") {
            accept(ContentType("application", "ld+json"))
        }.orRefusal().body()
    }

    suspend fun patchGroceryItem(itemId: String, checked: Boolean) {
        val response = client.patch("$baseUrl/api/grocery_items/$itemId") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(buildJsonObject { put("checked", checked) })
        }
        // A refused tick must read as one: the Cuisine activity puts the box back (MAG-583).
        if (!response.status.isSuccess()) throw IllegalStateException("PATCH grocery item $itemId: HTTP ${response.status.value}")
    }

    suspend fun deleteGroceryItem(itemId: String) {
        client.delete("$baseUrl/api/grocery_items/$itemId")
    }

    /** « Manquant » in the Courses activity (MAG-764): the API moves the article to its product's fallback store. */
    suspend fun markGroceryItemMissing(itemId: String, missing: Boolean) {
        val url = "$baseUrl/api/grocery_items/$itemId/missing"
        val response = if (missing) client.post(url) else client.delete(url)
        if (!response.status.isSuccess()) throw IllegalStateException("Missing grocery item $itemId: HTTP ${response.status.value}")
    }

    // Past errands (MAG-488)
    /**
     * One page of the past errands, the most recent first (the API's default order). Paged and
     * not read whole: the history only grows, and the screen asks for the next page on demand.
     */
    suspend fun getErrands(page: Int = 1): ApiCollection<Errand> {
        return client.get("$baseUrl/api/errands") {
            accept(ContentType("application", "ld+json"))
            url.parameters.append("page", page.toString())
        }.body()
    }

    suspend fun getErrand(id: String): Errand {
        return client.get("$baseUrl/api/errands/$id") {
            accept(ContentType("application", "ld+json"))
        }.body()
    }

    // Recurring Grocery Items
    suspend fun getRecurringGroceryItems(): List<RecurringGroceryItem> {
        return client.get("$baseUrl/api/recurring_grocery_items") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
        }.body<ApiCollection<RecurringGroceryItem>>().member
    }

    suspend fun createRecurringGroceryItem(request: RecurringGroceryItemCreateRequest): RecurringGroceryItem {
        return client.post("$baseUrl/api/recurring_grocery_items") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.body()
    }

    suspend fun updateRecurringGroceryItemFrequency(id: String, frequency: RecurringFrequency): RecurringGroceryItem {
        return client.patch("$baseUrl/api/recurring_grocery_items/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(buildJsonObject { put("frequency", frequency.apiValue()) })
        }.body()
    }

    suspend fun deleteRecurringGroceryItem(id: String) {
        client.delete("$baseUrl/api/recurring_grocery_items/$id")
    }

    // Products
    /** The store, aisle and order are the API's own filters (MAG-604): the list is never cut on the phone. */
    suspend fun getProducts(query: ProductQuery = ProductQuery()): List<Product> {
        return client.get("$baseUrl/api/products") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
            query.storeId?.let { store ->
                url.parameters.append("store", "/api/stores/$store")
                when (val aisle = query.aisle) {
                    AisleFilter.All -> Unit
                    AisleFilter.None -> url.parameters.append("aisle", "none")
                    is AisleFilter.One -> url.parameters.append("aisle", "/api/aisles/${aisle.id}")
                }
            }
            val sort = if (query.storeId == null && query.sort == ProductSort.AISLE) ProductSort.NAME else query.sort
            // Literal names: QueryParameterContractTest reads them from this source.
            when (sort) {
                ProductSort.NAME -> url.parameters.append("order[name]", "asc")
                ProductSort.AISLE -> url.parameters.append("order[aisle]", "asc")
                ProductSort.STOCK -> url.parameters.append("order[stockState]", "asc")
            }
        }.body<ApiCollection<Product>>().member
    }

    suspend fun createProduct(request: ProductCreateRequest): Product {
        return client.post("$baseUrl/api/products") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.body()
    }

    /** The months a product is in season (MAG-494); an empty list is no season. */
    suspend fun updateProductSeasonMonths(id: String, months: List<Int>): Product {
        return client.patch("$baseUrl/api/products/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(buildJsonObject { put("seasonMonths", buildJsonArray { months.forEach { add(JsonPrimitive(it)) } }) })
        }.body()
    }

    /** A merge-patch of just the [fields] that changed (MAG-605); a refusal carries the API's message. */
    suspend fun updateProduct(id: String, fields: JsonObject): Product {
        return client.patch("$baseUrl/api/products/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(fields)
        }.orRefusal().body()
    }

    suspend fun deleteProduct(id: String) {
        client.delete("$baseUrl/api/products/$id")
    }

    suspend fun getProduct(id: String): Product {
        return client.get("$baseUrl/api/products/$id") {
            accept(ContentType("application", "ld+json"))
        }.orRefusal().body()
    }

    /** Replaces the product's whole aisle list: a store left out has no aisle any more (MAG-493). */
    suspend fun updateProductAisles(id: String, aisles: List<ProductAisle>): Product {
        return client.patch("$baseUrl/api/products/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(ProductAislesRequest(aisles))
        }.orRefusal().body()
    }

    // Stores
    suspend fun getStores(): List<Store> {
        return client.get("$baseUrl/api/stores") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
        }.body<ApiCollection<Store>>().member
    }

    suspend fun createStore(request: StoreCreateRequest): Store {
        return client.post("$baseUrl/api/stores") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.body()
    }

    suspend fun deleteStore(id: String) {
        client.delete("$baseUrl/api/stores/$id")
    }

    suspend fun updateStore(id: String, name: String): Store {
        return client.patch("$baseUrl/api/stores/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(buildJsonObject { put("name", name) })
        }.orRefusal().body()
    }

    // Aisles of a store, in the order of the way through it (MAG-493). Not paginated.
    suspend fun getAisles(storeId: String): List<Aisle> {
        return client.get("$baseUrl/api/aisles") {
            accept(ContentType("application", "ld+json"))
            url.parameters.append("store", "/api/stores/$storeId")
        }.orRefusal().body<ApiCollection<Aisle>>().member
    }

    suspend fun createAisle(request: AisleCreateRequest): Aisle {
        return client.post("$baseUrl/api/aisles") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.orRefusal().body()
    }

    /** `{name}` renames it; `{position: n}` moves it to place n (1 = first), the others renumbered around it. */
    suspend fun updateAisle(id: String, data: JsonObject): Aisle {
        return client.patch("$baseUrl/api/aisles/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(data)
        }.orRefusal().body()
    }

    suspend fun deleteAisle(id: String) {
        client.delete("$baseUrl/api/aisles/$id").orRefusal()
    }

    // Finance — Accounts
    suspend fun getAccounts(): List<Account> {
        return client.get("$baseUrl/api/accounts") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
        }.body<ApiCollection<Account>>().member
    }

    suspend fun createAccount(request: AccountCreateRequest): Account {
        return client.post("$baseUrl/api/accounts") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.body()
    }

    suspend fun deleteAccount(id: String) {
        client.delete("$baseUrl/api/accounts/$id")
    }

    suspend fun updateAccountName(id: String, name: String): Account {
        return client.patch("$baseUrl/api/accounts/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(buildJsonObject { put("name", name) })
        }.orRefusal().body()
    }

    /** « Corriger le solde » of a hand-kept account: a merge-patch of the one field. */
    suspend fun updateAccountBalance(id: String, balanceCents: Int): Account {
        return client.patch("$baseUrl/api/accounts/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(buildJsonObject { put("balanceCents", balanceCents) })
        }.orRefusal().body()
    }

    /** One month of the account, day by day; [month] is `YYYY-MM`, the current month when null. */
    suspend fun getAccountTimeline(accountId: String, month: String? = null): AccountTimeline {
        return client.get("$baseUrl/api/finance/accounts/$accountId/timeline") {
            accept(ContentType.Application.Json)
            month?.let { url.parameters.append("month", it) }
        }.orRefusal().body()
    }

    // Finance — Categories
    suspend fun getCategories(): List<Category> {
        return client.get("$baseUrl/api/categories") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
        }.body<ApiCollection<Category>>().member
    }

    // The client does not `expectSuccess`: a 422 body would fail to decode as a Category
    // and the reason it carries would be lost.
    private suspend fun HttpResponse.orRefusal(): HttpResponse {
        if (!status.isSuccess()) throw ApiRefusalException(status.value, refusalMessage(status.value, bodyAsText()))
        return this
    }

    suspend fun createCategory(request: CategoryCreateRequest): Category {
        return client.post("$baseUrl/api/categories") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.orRefusal().body()
    }

    suspend fun updateCategory(id: String, data: JsonObject): Category {
        return client.patch("$baseUrl/api/categories/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(data)
        }.orRefusal().body()
    }

    suspend fun deleteCategory(id: String) {
        client.delete("$baseUrl/api/categories/$id")
    }

    // One row asked for: the page is not wanted, only the collection's total.
    suspend fun countTransactionsOfCategory(categoryId: String): Int {
        val page = client.get("$baseUrl/api/transactions") {
            accept(ContentType("application", "ld+json"))
            url.parameters.append("category", "/api/categories/$categoryId")
            url.parameters.append("itemsPerPage", "1")
        }.body<ApiCollection<Transaction>>()
        return page.totalItems ?: page.member.size
    }

    /** How many transactions [parameter] (`qualifiedBySeries` or `qualifiedByRule`) points at [iri]. */
    suspend fun countTransactionsQualifiedBy(parameter: String, iri: String): Int {
        val page = client.get("$baseUrl/api/transactions") {
            accept(ContentType("application", "ld+json"))
            url.parameters.append(parameter, iri)
            url.parameters.append("itemsPerPage", "1")
        }.body<ApiCollection<Transaction>>()
        return page.totalItems ?: page.member.size
    }

    // Finance — Transactions
    /**
     * One page (30 lines, API Platform's default) of the account's lines, newest first. The list
     * is infinite-scrolled, so it is never read whole: the screen asks for the next [page] on demand.
     */
    suspend fun getTransactions(accountId: String? = null, page: Int = 1): ApiCollection<Transaction> {
        return client.get("$baseUrl/api/transactions") {
            accept(ContentType("application", "ld+json"))
            url.parameters.append("order[bookedAt]", "desc")
            url.parameters.append("page", page.toString())
            // "account", not "accountId": API Platform names a relation
            // filter after the property, and takes the IRI the provider hands
            // out. "accountId" was declared nowhere, so it was dropped and
            // every account showed the full transaction list.
            accountId?.let { url.parameters.append("account", "/api/accounts/$it") }
        }.body()
    }

    /** One page (100 lines at most) of a category's own lines, newest first: sub-categories are not included. */
    suspend fun getTransactionsOfCategoryPage(categoryId: String, page: Int): List<Transaction> {
        return client.get("$baseUrl/api/transactions") {
            accept(ContentType("application", "ld+json"))
            url.parameters.append("category", "/api/categories/$categoryId")
            url.parameters.append("order[bookedAt]", "desc")
            url.parameters.append("itemsPerPage", "100")
            url.parameters.append("page", page.toString())
        }.body<ApiCollection<Transaction>>().member
    }

    /**
     * Every line a series recognised, newest first. The API caps a page at 100, so the pages are
     * read until the collection's total is reached: a long series shows all of its lines (MAG-438).
     */
    suspend fun getTransactionsOfRecurringOperation(seriesId: String): List<Transaction> {
        val lines = mutableListOf<Transaction>()
        var page = 1
        while (true) {
            val collection = client.get("$baseUrl/api/transactions") {
                accept(ContentType("application", "ld+json"))
                url.parameters.append("recurringOperation", "/api/recurring_operations/$seriesId")
                url.parameters.append("order[bookedAt]", "desc")
                url.parameters.append("itemsPerPage", "100")
                url.parameters.append("page", page.toString())
            }.body<ApiCollection<Transaction>>()
            lines += collection.member
            if (collection.member.isEmpty() || lines.size >= (collection.totalItems ?: lines.size)) return lines
            page++
        }
    }

    /**
     * The account's rejected payments, one line each; the transaction list leaves them out (MAG-375).
     * The pile, or with [settled] those the owner already settled (MAG-424).
     */
    suspend fun getAccountIncidents(accountId: String, settled: Boolean = false): List<AccountIncident> {
        return client.get("$baseUrl/api/accounts/$accountId/incidents") {
            if (settled) url.parameters.append("settled", "true")
        }.orRefusal().body<AccountIncidents>().incidents
    }

    /** The bank's accounts a hand-typed account can be linked to (MAG-823). */
    suspend fun getLinkCandidates(accountId: String): List<LinkCandidate> {
        return client.get("$baseUrl/api/accounts/$accountId/link-candidates").orRefusal().body<LinkCandidates>().candidates
    }

    /** Without [confirm] the preview of the fold, nothing written; with it the link itself (MAG-823). */
    suspend fun linkAccount(accountId: String, bankAccountId: String, confirm: Boolean): LinkPreview {
        return client.post("$baseUrl/api/accounts/$accountId/link") {
            contentType(ContentType.Application.Json)
            setBody(buildJsonObject {
                put("bankAccountId", bankAccountId)
                put("confirm", confirm)
            })
        }.orRefusal().body()
    }

    /** « Régularisé »: either leg of the rejection names it, the API settles both (MAG-424). */
    suspend fun settleRejection(transactionId: String) {
        client.post("$baseUrl/api/finance/transactions/$transactionId/rejection-settlement").orRefusal()
    }

    /** « Annuler »: the rejection goes back to the pile. */
    suspend fun unsettleRejection(transactionId: String) {
        client.delete("$baseUrl/api/finance/transactions/$transactionId/rejection-settlement").orRefusal()
    }

    suspend fun createTransaction(request: TransactionCreateRequest): Transaction {
        return client.post("$baseUrl/api/transactions") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.orRefusal().body()
    }

    suspend fun deleteTransaction(id: String) {
        client.delete("$baseUrl/api/transactions/$id")
    }

    suspend fun getTransactionTransfer(id: String): TransferInfo {
        return client.get("$baseUrl/api/finance/transactions/$id/transfer").body()
    }

    suspend fun getTransferCandidates(id: String): List<TransferLeg> {
        return client.get("$baseUrl/api/finance/transactions/$id/transfer-candidates")
            .body<TransferCandidates>().candidates
    }

    /** Marks (counterpartId optional) or releases a line; the API answers with the new state. */
    suspend fun setTransactionTransfer(id: String, request: TransferUpdateRequest): TransferInfo {
        return client.put("$baseUrl/api/finance/transactions/$id/transfer") {
            contentType(ContentType.Application.Json)
            setBody(request)
        }.body()
    }

    /**
     * Names (or with a null [AdvanceSourceRequest.accountId] takes away) the savings account a
     * single-legged advance or repayment comes from (MAG-806); a 400 carries the API's reason.
     */
    suspend fun setAdvanceSource(id: String, request: AdvanceSourceRequest): TransferInfo {
        return client.put("$baseUrl/api/finance/transactions/$id/advance-source") {
            contentType(ContentType.Application.Json)
            setBody(request)
        }.orRefusal().body()
    }

    // Finance — The « À qualifier » pile
    suspend fun getTransactionsToSort(limit: Int? = null, oldestFirst: Boolean = false): ToSortPile {
        return client.get("$baseUrl/api/finance/transactions/to-sort") {
            limit?.let { url.parameters.append("limit", it.toString()) }
            if (oldestFirst) url.parameters.append("order", "oldest")
        }.body()
    }

    // Finance — « Reconnues à contrôler » (MAG-460), now checked from the Revue's fiche (MAG-539)
    /** Checks the lines; a [ControlRequest.satisfaction] of `keep` also judges their unrated spends « À conserver ». */
    suspend fun controlRecognised(request: ControlRequest): ControlResult {
        return client.post("$baseUrl/api/finance/review/controls") {
            contentType(ContentType.Application.Json)
            setBody(request)
        }.orRefusal().body()
    }

    // Finance — Activité Comptes · la revue (MAG-456)
    /** The lines of [month] (`YYYY-MM`) the review walks: those to qualify, then those an operation recognised. */
    suspend fun getReviewQueue(month: String): ReviewQueue {
        return client.get("$baseUrl/api/finance/review/queue") {
            url.parameters.append("month", month)
        }.orRefusal().body()
    }

    /**
     * The Revue's list (MAG-539): the lines of a [period] (`month`, `since_review`, `all`), the lines to qualify and the
     * recognised ones together. [month] is `YYYY-MM`, read only by `month`; [state] narrows the items, never the counts.
     */
    suspend fun getReviewList(period: String, month: String, state: String, limit: Int): ReviewQueue {
        return client.get("$baseUrl/api/finance/review/queue") {
            url.parameters.append("period", period)
            url.parameters.append("month", month)
            url.parameters.append("state", state)
            url.parameters.append("limit", limit.toString())
        }.orRefusal().body()
    }

    /** Where the review of [month] stands: its step and the lines already left. Nothing is stored by the read. */
    suspend fun getReviewProgress(month: String): ReviewProgress {
        return client.get("$baseUrl/api/finance/review/progress") {
            url.parameters.append("month", month)
        }.orRefusal().body()
    }

    /** Moves the step and adds lines to those already handled; the API answers with the whole progress. */
    suspend fun putReviewProgress(update: ReviewProgressUpdate): ReviewProgress {
        return client.put("$baseUrl/api/finance/review/progress") {
            contentType(ContentType.Application.Json)
            setBody(update)
        }.orRefusal().body()
    }

    // Finance — the review that closes a quarter, a semester or a year (MAG-462)
    /** The bilan of the period the review of [month] (`YYYY-MM`) closes; a 400 when that month closes none. */
    suspend fun getPeriodBalance(month: String): PeriodBalance {
        return client.get("$baseUrl/api/finance/review/period-balance") {
            url.parameters.append("month", month)
        }.orRefusal().body()
    }

    /** The planning session of [period] (`2027-Q2`, `2027-S1`, `2027`): what the period behind cost, what is proposed. */
    suspend fun getPeriodPlan(period: String): PeriodPlan {
        return client.get("$baseUrl/api/finance/annual-plan") {
            url.parameters.append("period", period)
        }.orRefusal().body()
    }

    /** Writes the plan in one gesture; a refused plan (400) wrote nothing and names the line to blame. */
    suspend fun applyPeriodPlan(request: ApplyPlanRequest) {
        val response = client.post("$baseUrl/api/finance/annual-plan") {
            contentType(ContentType.Application.Json)
            setBody(request)
        }
        if (response.status.isSuccess()) return
        val body = response.bodyAsText()
        val index = runCatching { (REFUSAL_JSON.parseToJsonElement(body).jsonObject["index"] as? JsonPrimitive)?.intOrNull }.getOrNull()
        throw PlanRefusedException(refusalMessage(response.status.value, body), index)
    }

    suspend fun sortTransaction(id: String, request: SortRequest): SortResult {
        return client.post("$baseUrl/api/finance/transactions/$id/sort") {
            contentType(ContentType.Application.Json)
            setBody(request)
        }.body()
    }

    // Finance — Contacts and the labels they appear under (MAG-450)
    suspend fun getContacts(): List<Contact> {
        return client.get("$baseUrl/api/contacts") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
        }.orRefusal().body<ApiCollection<Contact>>().member
    }

    suspend fun createContact(request: ContactCreateRequest): Contact {
        return client.post("$baseUrl/api/contacts") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.orRefusal().body()
    }

    /** [notes] null erases them: the merge-patch spells the null out, absent would mean « unchanged ». */
    suspend fun updateContact(id: String, name: String, notes: String?): Contact {
        return client.patch("$baseUrl/api/contacts/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(
                buildJsonObject {
                    put("name", JsonPrimitive(name))
                    put("notes", notes?.let(::JsonPrimitive) ?: JsonNull)
                },
            )
        }.orRefusal().body()
    }

    /** The contact's lines stay, detached; its labels go with it. */
    suspend fun deleteContact(id: String) {
        client.delete("$baseUrl/api/contacts/$id").orRefusal()
    }

    suspend fun getContactCounterparties(contactId: String): List<ContactCounterparty> {
        return client.get("$baseUrl/api/contact_counterparties") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
            url.parameters.append("contact", contactId)
        }.orRefusal().body<ApiCollection<ContactCounterparty>>().member
    }

    /** A 400 says the label already belongs to someone else, by name: [ApiRefusalException] carries the sentence. */
    suspend fun createContactCounterparty(request: ContactCounterpartyCreateRequest): ContactCounterparty {
        return client.post("$baseUrl/api/contact_counterparties") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.orRefusal().body()
    }

    /** Detaches the lines the label had attached. */
    suspend fun deleteContactCounterparty(id: String) {
        client.delete("$baseUrl/api/contact_counterparties/$id").orRefusal()
    }

    suspend fun getCounterpartySuggestions(contactId: String): List<CounterpartySuggestion> {
        return client.get("$baseUrl/api/finance/contacts/$contactId/counterparty-suggestions").orRefusal().body()
    }

    // Finance — My part of a shared spend and the créances it makes (MAG-451)
    suspend fun getMyShare(transactionId: String): MyShare {
        return client.get("$baseUrl/api/finance/transactions/$transactionId/my-share").orRefusal().body()
    }

    /** A 400 carries the server's sentence (shares that do not add up, a part too large…) in [ApiRefusalException]. */
    suspend fun setMyShare(transactionId: String, request: MyShareRequest): MyShare {
        return client.put("$baseUrl/api/finance/transactions/$transactionId/my-share") {
            contentType(ContentType.Application.Json)
            setBody(request)
        }.orRefusal().body()
    }

    /** The whole spend is the owner's again; refused (400) once someone gave something back. */
    suspend fun removeMyShare(transactionId: String): MyShare {
        return client.delete("$baseUrl/api/finance/transactions/$transactionId/my-share").orRefusal().body()
    }

    // Finance — A received transfer declared « À rembourser » (MAG-452)
    suspend fun getTransactionDebt(transactionId: String): TransactionDebt {
        return client.get("$baseUrl/api/finance/transactions/$transactionId/debt").orRefusal().body()
    }

    /** 201 or 200, the same body; a 400 carries the server's sentence in [ApiRefusalException]. */
    suspend fun recordTransactionDebt(transactionId: String, request: TransactionDebtRequest): TransactionDebt {
        return client.post("$baseUrl/api/finance/transactions/$transactionId/debt") {
            contentType(ContentType.Application.Json)
            setBody(request)
        }.orRefusal().body()
    }

    /** The transfer is a recette again; refused (400) once something was given back. */
    suspend fun removeTransactionDebt(transactionId: String): TransactionDebt {
        return client.delete("$baseUrl/api/finance/transactions/$transactionId/debt").orRefusal().body()
    }

    // Finance — What a transfer to or from someone close is, and the shares it covers (MAG-453)
    suspend fun getTransactionAllocation(transactionId: String): TransactionAllocation {
        return client.get("$baseUrl/api/finance/transactions/$transactionId/allocation").orRefusal().body()
    }

    /** A 400 carries the server's sentence (too much on a share, wrong kind…) in [ApiRefusalException]. */
    suspend fun setTransactionAllocation(transactionId: String, request: PeerAllocationRequest): TransactionAllocation {
        return client.put("$baseUrl/api/finance/transactions/$transactionId/allocation") {
            contentType(ContentType.Application.Json)
            setBody(request)
        }.orRefusal().body()
    }

    /** Back to unanswered: the shares covered are freed, the dette or créance made goes. */
    suspend fun removeTransactionAllocation(transactionId: String): TransactionAllocation {
        return client.delete("$baseUrl/api/finance/transactions/$transactionId/allocation").orRefusal().body()
    }

    /** The créances and dettes with their history, filtered by the server (MAG-455); a null filter is no filter. */
    suspend fun getPeerDebtsOverview(status: String? = null, direction: String? = null, contact: String? = null): PeerDebtList {
        return client.get("$baseUrl/api/finance/peer-debts") {
            status?.let { parameter("status", it) }
            direction?.let { parameter("direction", it) }
            contact?.let { parameter("contact", it) }
        }.orRefusal().body()
    }

    suspend fun getPeerDebtSummary(): PeerDebtSummary {
        return client.get("$baseUrl/api/finance/peer-debts/summary").orRefusal().body()
    }

    // Finance — Envelopes (budgets)
    suspend fun getEnvelopes(): List<Envelope> {
        return client.get("$baseUrl/api/envelopes") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
        }.body<ApiCollection<Envelope>>().member
    }

    suspend fun getEnvelope(id: String): Envelope {
        return client.get("$baseUrl/api/envelopes/$id") {
            accept(ContentType("application", "ld+json"))
        }.orRefusal().body()
    }

    suspend fun createEnvelope(request: EnvelopeCreateRequest): Envelope {
        return client.post("$baseUrl/api/envelopes") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.orRefusal().body()
    }

    suspend fun createOneOffEnvelope(request: OneOffEnvelopeCreateRequest): Envelope {
        return client.post("$baseUrl/api/envelopes") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.orRefusal().body()
    }

    /** Writes the envelope's amount, mode, month, seasons and threshold in one go (the tablet's editor). */
    suspend fun updateEnvelope(id: String, request: EnvelopeUpdateRequest): Envelope {
        return client.patch("$baseUrl/api/envelopes/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(request.toJson())
        }.orRefusal().body()
    }

    /** Sets the envelope's alert threshold; null puts it back to the default. */
    suspend fun updateEnvelopeAlertThreshold(id: String, percent: Int?): Envelope {
        return client.patch("$baseUrl/api/envelopes/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(buildJsonObject { put("alertThresholdPercent", percent?.let(::JsonPrimitive) ?: JsonNull) })
        }.orRefusal().body()
    }

    suspend fun deleteEnvelope(id: String) {
        client.delete("$baseUrl/api/envelopes/$id").orRefusal()
    }

    /** Shares a mother's amount between her daughters in one go; a 400 means nothing was changed. */
    suspend fun splitEnvelope(id: String, request: EnvelopeSplitRequest) {
        client.put("$baseUrl/api/finance/envelopes/$id/split") {
            contentType(ContentType.Application.Json)
            setBody(request)
        }.orRefusal()
    }

    suspend fun getBudgetStatus(year: Int, month: Int): BudgetStatus {
        return client.get("$baseUrl/api/finance/budget-status") {
            url.parameters.append("year", year.toString())
            url.parameters.append("month", month.toString())
        }.body()
    }

    suspend fun rollOverEnvelopes(request: RollOverRequest): RollOverResult {
        return client.post("$baseUrl/api/finance/rollover-envelopes") {
            contentType(ContentType.Application.Json)
            setBody(request)
        }.body()
    }

    /** The monthly envelopes of [month] (YYYY-MM) against their actuals, and the amounts proposed for the next one (MAG-461). */
    suspend fun getEnvelopeAdjustments(month: String): EnvelopeAdjustments {
        return client.get("$baseUrl/api/finance/envelope-adjustments") {
            url.parameters.append("month", month)
        }.orRefusal().body()
    }

    /** Sets the amounts of the month after [EnvelopeAdjustmentsRequest.month]; a 400 means nothing was written. */
    suspend fun applyEnvelopeAdjustments(request: EnvelopeAdjustmentsRequest): EnvelopeAdjustmentsResult {
        return client.post("$baseUrl/api/finance/envelope-adjustments") {
            contentType(ContentType.Application.Json)
            setBody(request)
        }.orRefusal().body()
    }

    // Finance — Loans
    suspend fun getLoans(): List<Loan> {
        return client.get("$baseUrl/api/loans") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
        }.body<ApiCollection<Loan>>().member
    }

    suspend fun createLoan(request: LoanCreateRequest): Loan {
        return client.post("$baseUrl/api/loans") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.body()
    }

    suspend fun deleteLoan(id: String) {
        client.delete("$baseUrl/api/loans/$id")
    }

    suspend fun getDebtTimeline(months: Int): DebtTimeline {
        return client.get("$baseUrl/api/finance/debt-timeline") {
            url.parameters.append("months", months.toString())
        }.body()
    }

    suspend fun getLoan(id: String): Loan {
        return client.get("$baseUrl/api/loans/$id") {
            accept(ContentType("application", "ld+json"))
        }.orRefusal().body()
    }

    /** Sets the conditions of a loan; a 400 means nothing was written and says why. */
    suspend fun updateLoan(id: String, terms: LoanTermsRequest): Loan {
        return client.patch("$baseUrl/api/loans/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(terms.toJson())
        }.orRefusal().body()
    }

    suspend fun getLoanCurve(id: String): LoanCurve {
        return client.get("$baseUrl/api/finance/loans/$id/schedule").orRefusal().body()
    }

    /** What repaying [amountCents] early costs; the whole capital when it is null. A 400 carries the reason. */
    suspend fun getEarlyRepayment(id: String, amountCents: Int?): EarlyRepayment {
        return client.get("$baseUrl/api/finance/loans/$id/early-repayment") {
            amountCents?.let { url.parameters.append("amountCents", it.toString()) }
        }.orRefusal().body()
    }

    // Finance — Projects (MAG-519), in the owner's priority order
    suspend fun getProjects(): List<Project> {
        return client.get("$baseUrl/api/finance/projects") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
        }.orRefusal().body<ApiCollection<Project>>().member
    }

    suspend fun createProject(request: ProjectWriteRequest): Project {
        return client.post("$baseUrl/api/finance/projects") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.orRefusal().body()
    }

    /** What adding the project would change, in the current scenario or in `scenarioId`; a 400 or 404 carries the reason. */
    suspend fun previewProject(request: ProjectPreviewRequest): ProjectPreview {
        return client.post("$baseUrl/api/finance/projects/preview") {
            contentType(ContentType.Application.Json)
            accept(ContentType.Application.Json)
            setBody(request)
        }.orRefusal().body()
    }

    suspend fun updateProject(id: String, request: ProjectWriteRequest): Project {
        return client.patch("$baseUrl/api/finance/projects/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.orRefusal().body()
    }

    suspend fun deleteProject(id: String) {
        client.delete("$baseUrl/api/finance/projects/$id").orRefusal()
    }

    /** The whole list in its new order; the answer is the list as stored, positions renumbered. */
    suspend fun reorderProjects(ids: List<String>): ProjectReorderResult {
        return client.post("$baseUrl/api/finance/projects/reorder") {
            contentType(ContentType.Application.Json)
            accept(ContentType.Application.Json)
            setBody(ProjectReorderRequest(ids))
        }.orRefusal().body()
    }

    /** The projects over the next 36 months (MAG-526), computed on every read. */
    suspend fun getProjectPlanning(): ProjectPlanning {
        return client.get("$baseUrl/api/finance/project-planning") {
            accept(ContentType.Application.Json)
        }.orRefusal().body()
    }

    /**
     * The 20-year frise (MAG-554). [compare] is a scenario id (`auto-rapid`, `auto-balanced`, `auto-quality`
     * or a stored one); 400 (the current scenario itself) and 404 (unknown) are an [ApiRefusalException].
     */
    suspend fun getFinanceTimeline(compare: String? = null): FinanceTimeline {
        return client.get("$baseUrl/api/finance/timeline") {
            accept(ContentType.Application.Json)
            compare?.let { url.parameters.append("compare", it) }
        }.orRefusal().body()
    }

    /** The whole list of sources; a refusal is an [ApiRefusalException] carrying the API's sentence (400). */
    suspend fun setProjectFunding(id: String, sources: List<ProjectFundingSourceRequest>): ProjectFundingResult {
        return client.put("$baseUrl/api/finance/projects/$id/funding") {
            contentType(ContentType.Application.Json)
            accept(ContentType.Application.Json)
            setBody(projectFundingBody(sources))
        }.orRefusal().body()
    }

    suspend fun getProjectOptions(id: String, params: ProjectOptionsParams): ProjectOptions {
        return client.get("$baseUrl/api/finance/projects/$id/options") {
            accept(ContentType.Application.Json)
            params.loanRateBasisPoints?.let { url.parameters.append("loanRateBasisPoints", it.toString()) }
            params.loanMonths?.let { url.parameters.append("loanMonths", it.toString()) }
            params.downPaymentCents?.let { url.parameters.append("downPaymentCents", it.toString()) }
            params.yieldBasisPoints?.let { url.parameters.append("yieldBasisPoints", it.toString()) }
        }.orRefusal().body()
    }

    // Finance — Scenarios of the projects (MAG-551). A refusal is an ApiRefusalException with the API's `error`.
    suspend fun getScenarios(): ScenarioList {
        return client.get("$baseUrl/api/finance/scenarios") {
            accept(ContentType.Application.Json)
        }.orRefusal().body()
    }

    /** The detail of one scenario: the figures of each of its repayments. */
    suspend fun getScenarioDetail(id: String): ScenarioDetail {
        return client.get("$baseUrl/api/finance/scenarios/$id") {
            accept(ContentType.Application.Json)
        }.orRefusal().body()
    }

    /** 2 to 6 ids, the first being the reference; the answer carries each scenario's detail and the gaps of N. */
    suspend fun getScenarioComparison(ids: List<String>): ScenarioComparison {
        return client.get("$baseUrl/api/finance/scenario-comparison") {
            accept(ContentType.Application.Json)
            url.parameters.append("ids", ids.joinToString(","))
        }.orRefusal().body()
    }

    suspend fun createScenario(request: ScenarioWriteRequest): ScenarioWriteResult {
        return client.post("$baseUrl/api/finance/scenarios") {
            contentType(ContentType.Application.Json)
            accept(ContentType.Application.Json)
            setBody(request.body)
        }.orRefusal().body()
    }

    suspend fun updateScenario(id: String, request: ScenarioWriteRequest): ScenarioWriteResult {
        return client.patch("$baseUrl/api/finance/scenarios/$id") {
            contentType(ContentType.Application.Json)
            accept(ContentType.Application.Json)
            setBody(request.body)
        }.orRefusal().body()
    }

    suspend fun duplicateScenario(id: String, name: String): ScenarioWriteResult {
        return client.post("$baseUrl/api/finance/scenarios/$id/duplicate") {
            contentType(ContentType.Application.Json)
            accept(ContentType.Application.Json)
            setBody(ScenarioDuplicateRequest(name))
        }.orRefusal().body()
    }

    suspend fun makeScenarioCurrent(id: String): ScenarioWriteResult {
        return client.post("$baseUrl/api/finance/scenarios/$id/make-current") {
            accept(ContentType.Application.Json)
        }.orRefusal().body()
    }

    suspend fun deleteScenario(id: String) {
        client.delete("$baseUrl/api/finance/scenarios/$id").orRefusal()
    }

    /** No scenario is current any more. */
    suspend fun clearCurrentScenario() {
        client.delete("$baseUrl/api/finance/current-scenario").orRefusal()
    }

    // Santé — séances d'entraînement (MAG-705), newest first
    suspend fun getWorkouts(): List<Workout> {
        return client.get("$baseUrl/api/workouts") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
        }.orRefusal().body<ApiCollection<Workout>>().member
    }

    /** The sessions announced (`source=planned`) that start from [after] (included) to [before] (excluded), earliest first; ISO date-times with their offset. */
    suspend fun getPlannedWorkouts(after: String, before: String): List<Workout> {
        return client.get("$baseUrl/api/workouts") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
            url.parameters.append("source", "planned")
            url.parameters.append("startedAt[after]", after)
            url.parameters.append("startedAt[before]", before)
        }.orRefusal().body<ApiCollection<Workout>>().member.sortedBy { it.startedAt }
    }

    /** The sessions of every source that start from [after] (included) to [before] (excluded), earliest first; ISO date-times with their offset. */
    suspend fun getWorkoutsBetween(after: String, before: String): List<Workout> {
        return client.get("$baseUrl/api/workouts") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
            url.parameters.append("startedAt[after]", after)
            url.parameters.append("startedAt[before]", before)
        }.orRefusal().body<ApiCollection<Workout>>().member.sortedBy { it.startedAt }
    }

    /** The session filed in the agenda as [eventId] (MAG-779), `null` when the event is not a session's. */
    suspend fun getWorkoutOfEvent(eventId: String): Workout? {
        return client.get("$baseUrl/api/workouts") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
            url.parameters.append("event", eventId)
        }.orRefusal().body<ApiCollection<Workout>>().member.firstOrNull()
    }

    /** One session, `null` on 404 (MAG-779). */
    suspend fun getWorkout(id: String): Workout? {
        val response = client.get("$baseUrl/api/workouts/$id") {
            accept(ContentType.Application.Json)
        }
        if (response.status.value == 404) return null
        return response.orRefusal().body()
    }

    /** The sessions that hold the catalogue exercise [slug], newest first (MAG-779). */
    suspend fun getWorkoutsWithExercise(slug: String): List<Workout> {
        return client.get("$baseUrl/api/workouts") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
            url.parameters.append("exercise", slug)
            url.parameters.append("order[startedAt]", "desc")
        }.orRefusal().body<ApiCollection<Workout>>().member
    }

    suspend fun createWorkout(request: WorkoutWriteRequest): Workout {
        return client.post("$baseUrl/api/workouts") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.orRefusal().body()
    }

    suspend fun updateWorkout(id: String, request: WorkoutWriteRequest): Workout {
        return client.patch("$baseUrl/api/workouts/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.orRefusal().body()
    }

    suspend fun createSportWorkout(request: SportWorkoutCreate): Workout {
        return client.post("$baseUrl/api/workouts") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.orRefusal().body()
    }

    suspend fun finishSportWorkout(id: String, request: SportWorkoutFinish): Workout {
        return client.patch("$baseUrl/api/workouts/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.orRefusal().body()
    }

    suspend fun deleteWorkout(id: String) {
        client.delete("$baseUrl/api/workouts/$id").orRefusal()
    }

    /** Only the externalId changes: the merge-patch leaves every other field as it is. */
    suspend fun setWorkoutExternalId(id: String, externalId: String): Workout {
        return client.patch("$baseUrl/api/workouts/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(WorkoutExternalIdRequest(externalId))
        }.orRefusal().body()
    }

    // Santé — Health Connect (MAG-708): one batch of séances, pesées and days; a 400 refuses the whole batch
    suspend fun syncHealth(request: HealthSyncRequest): HealthSyncResponse {
        return client.post("$baseUrl/api/health/sync") {
            contentType(ContentType.Application.Json)
            accept(ContentType.Application.Json)
            setBody(request)
        }.orRefusal().body()
    }

    // Santé — mesures corporelles (MAG-706): the weighings since [after] (ISO date-time with its offset), newest first
    suspend fun getBodyMeasurements(after: String): List<BodyMeasurement> {
        return client.get("$baseUrl/api/body-measurements") {
            accept(ContentType("application", "ld+json"))
            url.parameters.append("measuredAt[after]", after)
            url.parameters.append("itemsPerPage", BODY_MEASUREMENTS_PER_PAGE.toString())
        }.orRefusal().body<ApiCollection<BodyMeasurement>>().member
    }

    suspend fun createBodyMeasurement(request: BodyMeasurementWriteRequest): BodyMeasurement {
        return client.post("$baseUrl/api/body-measurements") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.orRefusal().body()
    }

    suspend fun deleteBodyMeasurement(id: String) {
        client.delete("$baseUrl/api/body-measurements/$id").orRefusal()
    }

    suspend fun setBodyMeasurementExcluded(id: String, excluded: Boolean): BodyMeasurement {
        return client.patch("$baseUrl/api/body-measurements/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(BodyMeasurementExcludeRequest(excluded))
        }.orRefusal().body()
    }

    // Santé — dépense consolidée (MAG-746): plain JSON list, one row per local day from [from] to [to] (YYYY-MM-DD, 400 days at most)
    suspend fun getDailyEnergy(from: String, to: String): List<DailyEnergy> {
        return client.get("$baseUrl/api/health/daily-energy") {
            accept(ContentType.Application.Json)
            url.parameters.append("from", from)
            url.parameters.append("to", to)
        }.orRefusal().body()
    }

    // Santé — bilan du jour (MAG-748): plain JSON, the day's eaten, planned and spent kcal with its planned meals
    suspend fun getDailyBalance(date: String): DailyBalance {
        return client.get("$baseUrl/api/health/daily-balance") {
            accept(ContentType.Application.Json)
            url.parameters.append("date", date)
        }.orRefusal().body()
    }

    /** One row per day from [from] to [to] (YYYY-MM-DD, 31 days at most), without the planned meals. */
    suspend fun getDailyBalances(from: String, to: String): List<DailyBalance> {
        return client.get("$baseUrl/api/health/daily-balance") {
            accept(ContentType.Application.Json)
            url.parameters.append("from", from)
            url.parameters.append("to", to)
        }.orRefusal().body<DailyBalanceRange>().days
    }

    // Santé — journal alimentaire (MAG-748): the intakes of the days from [from] to [to] (YYYY-MM-DD), by eatenAt
    suspend fun getFoodIntakes(from: String, to: String): List<FoodIntake> {
        return client.get("$baseUrl/api/health/food-intakes") {
            accept(ContentType("application", "ld+json"))
            url.parameters.append("date[after]", from)
            url.parameters.append("date[before]", to)
            withoutPagination()
        }.orRefusal().body<ApiCollection<FoodIntake>>().member
    }

    /** « Mangé »: a second one for the same meal is a 400 whose `detail` says so. */
    suspend fun eatPlannedMeal(mealId: String): FoodIntake {
        return client.post("$baseUrl/api/health/food-intakes") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(FoodIntakeMealRequest(mealId))
        }.orRefusal().body()
    }

    suspend fun createFoodIntake(request: FoodIntakeWriteRequest): FoodIntake {
        return client.post("$baseUrl/api/health/food-intakes") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.orRefusal().body()
    }

    suspend fun updateFoodIntake(id: String, request: FoodIntakeUpdateRequest): FoodIntake {
        return client.patch("$baseUrl/api/health/food-intakes/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.orRefusal().body()
    }

    suspend fun deleteFoodIntake(id: String) {
        client.delete("$baseUrl/api/health/food-intakes/$id").orRefusal()
    }

    // Santé — journal (MAG-750): plain JSON, only the days the journal holds from [from] to [to] (YYYY-MM-DD, 400 days at most)
    suspend fun getHealthDays(from: String, to: String): List<HealthDay> {
        return client.get("$baseUrl/api/health/days") {
            accept(ContentType.Application.Json)
            url.parameters.append("from", from)
            url.parameters.append("to", to)
        }.orRefusal().body<HealthDayRange>().days
    }

    // Santé — jeûne intermittent (MAG-770): plain JSON, the protocol, the day's window and where the fast stands
    suspend fun getFasting(date: String): FastingStatus {
        return client.get("$baseUrl/api/health/fasting") {
            accept(ContentType.Application.Json)
            url.parameters.append("date", date)
        }.orRefusal().body()
    }

    /** A day the journal does not hold answers with its date and everything else null. */
    suspend fun getHealthDay(date: String): HealthDay {
        return client.get("$baseUrl/api/health/days/$date") {
            accept(ContentType.Application.Json)
        }.orRefusal().body()
    }

    /** Only the keys of [changes] are written — `mood`, `fatigue`, `note`, a JSON null empties one; a value off 1–10 is a 400 with its `error`. */
    suspend fun updateHealthDay(date: String, changes: JsonObject): HealthDay {
        return client.patch("$baseUrl/api/health/days/$date") {
            contentType(ContentType.Application.Json)
            accept(ContentType.Application.Json)
            setBody(changes)
        }.orRefusal().body()
    }

    // Santé — profil (MAG-707): plain JSON, with its defaults before it is ever written; a refused value (400) says why in `error`
    suspend fun getHealthProfile(): HealthProfile {
        return client.get("$baseUrl/api/health/profile") {
            accept(ContentType.Application.Json)
        }.orRefusal().body()
    }

    /** Only the keys of [changes] are written (a `weightKg` records a weighing); the answer is the whole profile. */
    suspend fun updateHealthProfile(changes: JsonObject): HealthProfile {
        return client.patch("$baseUrl/api/health/profile") {
            contentType(ContentType.Application.Json)
            accept(ContentType.Application.Json)
            setBody(changes)
        }.orRefusal().body()
    }

    // Finance — Placements (MAG-555), simulated: sorted by name
    suspend fun getPlacements(): List<Placement> {
        return client.get("$baseUrl/api/finance/placements") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
        }.orRefusal().body<ApiCollection<Placement>>().member
    }

    suspend fun createPlacement(request: PlacementWriteRequest): Placement {
        return client.post("$baseUrl/api/finance/placements") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.orRefusal().body()
    }

    suspend fun updatePlacement(id: String, request: PlacementWriteRequest): Placement {
        return client.patch("$baseUrl/api/finance/placements/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.orRefusal().body()
    }

    suspend fun deletePlacement(id: String) {
        client.delete("$baseUrl/api/finance/placements/$id").orRefusal()
    }

    /**
     * The capital month by month, for the chart; the figures are the placement's own. With the
     * withdrawals of the projects of [scenarioId] (MAG-556), else of the current scenario.
     */
    suspend fun getPlacementSimulation(id: String, scenarioId: String? = null): PlacementSimulation {
        return client.get("$baseUrl/api/finance/placements/$id/simulation") {
            accept(ContentType.Application.Json)
            scenarioId?.let { url.parameters.append("scenarioId", it) }
        }.orRefusal().body()
    }

    // Finance — Dashboard
    suspend fun getFinanceDashboard(year: Int, month: Int): FinanceDashboard {
        return client.get("$baseUrl/api/finance/dashboard") {
            url.parameters.append("year", year.toString())
            url.parameters.append("month", month.toString())
        }.body()
    }

    // Finance — Upcoming (the week and the month after)
    suspend fun getUpcomingProjection(): UpcomingProjection {
        return client.get("$baseUrl/api/finance/upcoming").body()
    }

    // Finance — Month balance
    suspend fun getMonthBalance(month: String): MonthBalance {
        return client.get("$baseUrl/api/finance/month-balance") {
            url.parameters.append("month", month)
        }.body()
    }

    /**
     * Qualifies the transaction by hand: its category ([categoryIri], null takes it away) and its
     * qualification, always together — the API refuses a half qualification.
     */
    suspend fun updateTransactionQualification(id: String, categoryIri: String?, qualification: Qualification): Transaction {
        return client.patch("$baseUrl/api/transactions/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(qualificationPatch(categoryIri, qualification))
        }.orRefusal().body()
    }

    /** One transaction, with the qualification a rule or a series set on it. */
    suspend fun getTransaction(id: String): Transaction {
        return client.get("$baseUrl/api/transactions/$id") {
            accept(ContentType("application", "ld+json"))
        }.orRefusal().body()
    }

    /** Attributes the spend to the one-off envelope [envelopeIri], or takes the attribution back with null. */
    suspend fun updateTransactionOneOffEnvelope(id: String, envelopeIri: String?): Transaction {
        return client.patch("$baseUrl/api/transactions/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(buildJsonObject { put("oneOffEnvelope", envelopeIri?.let(::JsonPrimitive) ?: JsonNull) })
        }.orRefusal().body()
    }

    /** Writes the transaction's note; null (or blank) erases it. */
    suspend fun updateTransactionNote(id: String, note: String?): Transaction {
        return client.patch("$baseUrl/api/transactions/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(buildJsonObject { put("note", note?.let(::JsonPrimitive) ?: JsonNull) })
        }.orRefusal().body()
    }

    suspend fun rateTransaction(id: String, verdict: String) {
        client.patch("$baseUrl/api/transactions/$id") {
            contentType(ContentType("application", "merge-patch+json"))
            setBody(RetrospectRequest(retrospect = verdict))
        }.orRefusal()
    }

    // Finance — Categorization rules
    suspend fun getCategorizationRules(): List<CategorizationRule> {
        return client.get("$baseUrl/api/categorization_rules") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
        }.body<ApiCollection<CategorizationRule>>().member
    }

    /**
     * How many rules file under any of [categoryIds], or `null` when the first page does
     * not hold them all — a wrong number in a deletion's warning is worse than none.
     */
    suspend fun countCategorizationRulesOf(categoryIds: Set<String>): Int? {
        val page = client.get("$baseUrl/api/categorization_rules") {
            accept(ContentType("application", "ld+json"))
        }.body<ApiCollection<CategorizationRule>>()
        if ((page.totalItems ?: page.member.size) > page.member.size) return null
        return page.member.count { rule -> categoryIds.any(rule::targetsCategory) }
    }

    suspend fun createCategorizationRule(request: CategorizationRuleCreateRequest): CategorizationRule {
        return client.post("$baseUrl/api/categorization_rules") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.body()
    }

    /** What a rule still being written would catch; nothing is stored. */
    suspend fun previewCategorizationRule(request: RulePreviewRequest): RulePreview {
        return client.post("$baseUrl/api/finance/categorization-rules/preview") {
            contentType(ContentType.Application.Json)
            setBody(request)
        }.orRefusal().body()
    }

    suspend fun deleteCategorizationRule(id: String) {
        client.delete("$baseUrl/api/categorization_rules/$id")
    }

    suspend fun applyCategorizationRules(): ApplyRulesResult {
        return client.post("$baseUrl/api/finance/apply-categorization-rules").body()
    }

    // Finance — Rules the statement implies
    suspend fun getCategorizationRuleSuggestions(): List<RuleSuggestion> {
        return client.get("$baseUrl/api/finance/categorization-rules/suggestions")
            .body<RuleSuggestionsResponse>().suggestions
    }

    suspend fun acceptCategorizationRuleSuggestions(
        request: AcceptRuleSuggestionsRequest,
    ): AcceptRuleSuggestionsResult {
        return client.post("$baseUrl/api/finance/categorization-rules/suggestions") {
            contentType(ContentType.Application.Json)
            setBody(request)
        }.body()
    }

    // Finance — Recurring operations
    suspend fun getRecurringOperationsOverview(): RecurringOperationsOverview {
        return client.get("$baseUrl/api/finance/recurring-operations/overview").body()
    }

    suspend fun getRecurringOperationSuggestions(): List<RecurringSuggestion> {
        return client.get("$baseUrl/api/finance/recurring-operations/suggestions")
            .body<RecurringSuggestionsResponse>().suggestions
    }

    suspend fun acceptRecurringOperationSuggestions(
        suggestions: List<RecurringSuggestion>,
    ): AcceptRecurringSuggestionsResult {
        return client.post("$baseUrl/api/finance/recurring-operations/suggestions/accept") {
            contentType(ContentType.Application.Json)
            setBody(AcceptRecurringSuggestionsRequest(suggestions))
        }.body()
    }

    /** The catch-up over the history; with `dryRun` it only says what it would attach. */
    suspend fun attachRecurringOperations(dryRun: Boolean): RecurringAttachReport {
        return client.post("$baseUrl/api/finance/recurring-operations/attach") {
            contentType(ContentType.Application.Json)
            setBody(RecurringAttachRequest(dryRun = dryRun))
        }.body()
    }

    /** What a series still being written would recognise; nothing is stored. */
    suspend fun previewRecurringOperation(request: RecurringOperationPreviewRequest): RecurringOperationPreview {
        return client.post("$baseUrl/api/finance/recurring-operations/preview") {
            contentType(ContentType.Application.Json)
            setBody(request)
        }.orRefusal().body()
    }

    suspend fun getRecurringOperationRecords(): List<RecurringOperationRecord> {
        return client.get("$baseUrl/api/recurring_operations") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
        }.body<ApiCollection<RecurringOperationRecord>>().member
    }

    suspend fun createRecurringOperation(request: RecurringOperationWriteRequest): RecurringOperationRecord {
        return client.post("$baseUrl/api/recurring_operations") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.body()
    }

    suspend fun updateRecurringOperation(id: String, request: RecurringOperationWriteRequest): RecurringOperationRecord {
        return client.patch("$baseUrl/api/recurring_operations/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(request)
        }.body()
    }

    suspend fun deleteRecurringOperation(id: String) {
        client.delete("$baseUrl/api/recurring_operations/$id")
    }

    suspend fun setTransactionRecurrence(transactionId: String, seriesId: String?, occurrenceOn: String?) {
        client.patch("$baseUrl/api/transactions/$transactionId") {
            contentType(MERGE_PATCH)
            setBody(
                TransactionRecurrenceRequest(
                    recurringOperation = seriesId?.let(::recurringOperationIri),
                    recurringOccurrenceOn = occurrenceOn,
                ),
            )
        }
    }

    // Finance — Bank connections
    suspend fun getBankConnections(): List<BankConnection> {
        return client.get("$baseUrl/api/finance/bank-connections")
            .body<BankConnectionsResponse>().connections
    }

    /**
     * Pulls what the banks have. Triggered by hand rather than on a timer:
     * every fetch spends part of the bank's daily allowance.
     */
    suspend fun syncBankConnections(): BankSyncResult {
        return client.post("$baseUrl/api/finance/bank-connections/sync").body()
    }

    /** Hands back the URL to send the user to, at their bank. */
    suspend fun reconnectBankConnection(id: String): BankAuthorization {
        return client.post("$baseUrl/api/finance/bank-connections/$id/reconnect").body()
    }

    /** The banks the provider offers in a country. */
    suspend fun getBanks(country: String): BanksResponse {
        return client.get("$baseUrl/api/finance/banks") {
            parameter("country", country)
        }.orRefusal().body()
    }

    /** A first journey with a bank: hands back the URL to send the user to. */
    suspend fun startBankConnection(bankName: String, country: String): BankAuthorization {
        return client.post("$baseUrl/api/finance/bank-connections/start") {
            contentType(ContentType.Application.Json)
            setBody(StartBankConnectionRequest(bankName = bankName, country = country))
        }.orRefusal().body()
    }

    /** Unhooks the link: its accounts and their transactions are kept, the sync stops. */
    suspend fun forgetBankConnection(id: String) {
        client.delete("$baseUrl/api/finance/bank-connections/$id").orRefusal()
    }

    // Finance — Safety cushion
    suspend fun getCushionStatus(): CushionStatus {
        return client.get("$baseUrl/api/finance/cushion-status").body()
    }

    suspend fun configureCushion(request: CushionConfigRequest): CushionStatus {
        return client.patch("$baseUrl/api/finance/cushion-config") {
            contentType(ContentType.Application.Json)
            setBody(request)
        }.body()
    }

    // Finance — Treasury over a horizon in months (1 to 12), the end of next month when null
    suspend fun getTreasuryOutlook(months: Int? = null): TreasuryOutlook {
        return client.get("$baseUrl/api/finance/treasury-outlook") {
            if (months != null) url.parameters.append("months", months.toString())
        }.orRefusal().body()
    }

    suspend fun updateTreasurySettings(request: TreasurySettingsRequest): TreasurySettings {
        return client.patch("$baseUrl/api/finance/treasury-settings") {
            contentType(ContentType.Application.Json)
            setBody(request)
        }.orRefusal().body()
    }

    // Finance — Savings advances
    suspend fun getSavingsAdvances(): SavingsAdvances {
        return client.get("$baseUrl/api/finance/savings-advances").orRefusal().body()
    }

    suspend fun setSalaryExpectedDay(day: Int?): TreasurySettingsResult {
        return client.patch("$baseUrl/api/finance/treasury-settings") {
            contentType(ContentType.Application.Json)
            setBody(SalaryExpectedDayRequest(day))
        }.orRefusal().body()
    }

    // Grocery Add Item
    suspend fun addGroceryItem(request: AddGroceryItemRequest): AddGroceryItemResponse {
        // A 400 (« packagings » on a product without packaging, a quantity of zero…) is a refusal, not a response.
        return client.post("$baseUrl/api/grocery/add-item") {
            contentType(ContentType.Application.Json)
            setBody(request)
        }.orRefusal().body()
    }

    /** What the meals planned over the next seven days need of a product, read before it is added (MAG-573). */
    suspend fun getRecipeNeed(productId: String): RecipeNeedResponse {
        return client.get("$baseUrl/api/grocery/recipe-need/$productId") {
            accept(ContentType.Application.Json)
        }.orRefusal().body()
    }

    /**
     * What the meals from [from] to [to] (`YYYY-MM-DD`, both included) need of the products the owner is low on or out
     * of, one entry per meal and product, by date then lunch before dinner (MAG-590); 404 when the module is absent.
     */
    suspend fun getGroceryRecipeNeeds(from: String, to: String, missing: Boolean = true): List<GroceryRecipeNeed> {
        return client.get("$baseUrl/api/grocery/recipe-needs") {
            accept(ContentType.Application.Json)
            withoutPagination()
            url.parameters.append("from", from)
            url.parameters.append("to", to)
            url.parameters.append("missing", missing.toString())
        }.orRefusal().body<ApiCollection<GroceryRecipeNeed>>().member
    }

    /** The products due again by their purchase rhythm (MAG-495): a plain JSON array. */
    suspend fun getGrocerySuggestions(): List<PurchaseSuggestion> {
        return client.get("$baseUrl/api/grocery-suggestions") {
            accept(ContentType.Application.Json)
        }.orRefusal().body()
    }

    /**
     * « Pas besoin »: the product leaves the suggestions until its next due date.
     * The client does not `expectSuccess`, so a refusal is checked here or it would look done.
     */
    suspend fun snoozeGrocerySuggestion(productId: String) {
        client.post("$baseUrl/api/grocery-suggestions/$productId/snooze") {
            accept(ContentType.Application.Json)
        }.orRefusal()
    }

    // Grocery Reorder Items
    suspend fun reorderGroceryItems(request: ReorderGroceryItemsRequest) {
        client.patch("$baseUrl/api/grocery/reorder") {
            contentType(ContentType.Application.Json)
            setBody(request)
        }
    }

    suspend fun editGroceryItem(itemId: String, request: EditGroceryItemRequest) {
        client.patch("$baseUrl/api/grocery/edit-item/$itemId") {
            contentType(ContentType.Application.Json)
            setBody(request)
        }.orRefusal()
    }

    suspend fun endErrand(request: EndErrandRequest): EndErrandResponse {
        return client.post("$baseUrl/api/grocery/end-errand") {
            contentType(ContentType.Application.Json)
            setBody(request)
        }.body()
    }

    // Notifications
    suspend fun getNotifications(unreadOnly: Boolean = false): List<Notification> {
        return client.get("$baseUrl/api/notifications") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
            if (unreadOnly) {
                url.parameters.append("exists[readAt]", "false")
            }
        }.body<ApiCollection<Notification>>().member
    }

    suspend fun markNotificationRead(id: String): Notification {
        return client.patch("$baseUrl/api/notifications/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(buildJsonObject {
                put("readAt", java.time.Instant.now().toString())
            })
        }.body()
    }

    suspend fun deleteNotification(id: String) {
        client.delete("$baseUrl/api/notifications/$id")
    }

    // Search
    suspend fun search(query: String, page: Int = 1, limit: Int = 10, types: String? = null): SearchResponse {
        return client.get("$baseUrl/api/search") {
            accept(ContentType.Application.Json)
            url.parameters.append("q", query)
            url.parameters.append("page", page.toString())
            url.parameters.append("limit", limit.toString())
            types?.let { url.parameters.append("types", it) }
        }.body()
    }

    // Proactions — Maggie's runs, events of her own agenda (MAG-328)
    /** [from] and [to] are ISO-8601 instants with their offset, both ends included. */
    suspend fun getProactions(from: String? = null, to: String? = null): List<Proaction> {
        return client.get("$baseUrl/api/proactions") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
            url.parameters.append("order[startAt]", "asc")
            from?.let { url.parameters.append("startAt[after]", it) }
            to?.let { url.parameters.append("startAt[before]", it) }
        }.body<ApiCollection<Proaction>>().member
    }

    /** The series that started before [before] (an ISO-8601 instant): their passes may fall in a range they did not start in. */
    suspend fun getProactionSeries(before: String): List<Proaction> {
        return client.get("$baseUrl/api/proactions") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
            url.parameters.append("order[startAt]", "asc")
            url.parameters.append("exists[rrule]", "true")
            url.parameters.append("startAt[strictly_before]", before)
        }.body<ApiCollection<Proaction>>().member
    }

    // Periods (MAG-809, MAG-815): the custody, the holidays — a series is one row, `expand` unfolds it over a range.
    suspend fun getPeriods(): List<Period> {
        return client.get("$baseUrl/api/periods") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
        }.orRefusal().body<ApiCollection<Period>>().member
    }

    /** The periods meeting the range, series unfolded into occurrences; [from] and [to] are ISO-8601 instants. */
    suspend fun getPeriodsExpanded(from: String, to: String): List<Period> {
        return client.get("$baseUrl/api/periods") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
            url.parameters.append("expand", "true")
            url.parameters.append("endAt[after]", from)
            url.parameters.append("startAt[before]", to)
        }.orRefusal().body<ApiCollection<Period>>().member
    }

    suspend fun createPeriod(data: JsonObject): Period {
        return client.post("$baseUrl/api/periods") {
            contentType(ContentType.Application.Json)
            accept(ContentType("application", "ld+json"))
            setBody(data)
        }.orRefusal().body()
    }

    suspend fun updatePeriod(id: String, data: JsonObject): Period {
        return client.patch("$baseUrl/api/periods/$id") {
            contentType(MERGE_PATCH)
            accept(ContentType("application", "ld+json"))
            setBody(data)
        }.orRefusal().body()
    }

    suspend fun deletePeriod(id: String) {
        client.delete("$baseUrl/api/periods/$id").orRefusal()
    }

    // Trips — the way Maggie chose to an event (MAG-654); [date] is `YYYY-MM-DD`, read in Paris
    suspend fun getTrips(date: String): List<Trip> {
        return client.get("$baseUrl/api/trips") {
            accept(ContentType("application", "ld+json"))
            withoutPagination()
            url.parameters.append("date", date)
        }.body<ApiCollection<Trip>>().member
    }

    /** The weather of [date] (`YYYY-MM-DD`) in the user's city (MAG-710); 404 without a city. */
    suspend fun getWeather(date: String): Weather {
        return client.get("$baseUrl/api/weather") {
            accept(ContentType.Application.Json)
            url.parameters.append("date", date)
        }.orRefusal().body()
    }

    // Whether the model's provider answers — agent endpoint (MAG-727).
    suspend fun getProviderStatus(): ProviderStatus {
        return client.get("$baseUrl/agent/provider-status").orRefusal().body()
    }

    // Chat read state — agent endpoints (MAG-687). The server keeps the watermark, monotone.
    suspend fun getChatUnread(): ChatUnread {
        return client.get("$baseUrl/agent/chat/unread").orRefusal().body()
    }

    suspend fun markChatRead(messageId: String): ChatUnread {
        return client.put("$baseUrl/agent/chat/read") {
            contentType(ContentType.Application.Json)
            accept(ContentType.Application.Json)
            setBody(ChatReadRequest(messageId))
        }.orRefusal().body()
    }

    // Works — Maggie's background runs (MAG-1081); [status] is `active` or `finished`.
    suspend fun getWorks(status: String): List<Work> {
        return client.get("$baseUrl/agent/work") {
            accept(ContentType.Application.Json)
            url.parameters.append("status", status)
        }.orRefusal().body()
    }

    /** Stops a work; `null` when it was already over (409): there is nothing left to stop. */
    suspend fun stopWork(id: String): Work? {
        val response = client.post("$baseUrl/agent/work/$id/stop") {
            accept(ContentType.Application.Json)
        }
        if (response.status.value == 409) return null
        return response.orRefusal().body()
    }

    // Approvals — agent endpoints
    suspend fun getPendingApprovals(): List<PendingApproval> {
        return client.get("$baseUrl/agent/approvals") {
            url.parameters.append("status", "pending")
        }.body()
    }

    /** The answers given since [since] (an ISO instant), most recent first (MAG-712). */
    suspend fun getDecidedApprovals(since: String): List<PendingApproval> {
        return client.get("$baseUrl/agent/approvals") {
            url.parameters.append("status", "decided")
            url.parameters.append("since", since)
        }.body()
    }

    // `channel` (chat, notification or voice) is where the answer was given: it is written in the line the thread keeps (MAG-336).
    suspend fun approve(id: String, channel: String = "chat"): PendingApproval = decideApproval(id, "approve", channel)

    suspend fun deny(id: String, channel: String = "chat"): PendingApproval = decideApproval(id, "deny", channel)

    // The client does not `expectSuccess`: without this check a 409 body ({"detail": …})
    // would fail to decode and read as a network error, hiding that the answer is final.
    private suspend fun decideApproval(id: String, verb: String, channel: String): PendingApproval {
        val response = client.post("$baseUrl/agent/approvals/$id/$verb") {
            url.parameters.append("channel", channel)
        }
        if (!response.status.isSuccess()) throw ApprovalDecisionException(response.status.value)
        return response.body()
    }

    /**
     * Answers a question block of the chat (MAG-717): 200 gives the block with `answered` set, 400 an option
     * it does not offer, 409 a question already answered ([ApiRefusalException]).
     */
    suspend fun answerQuestion(id: String, choices: List<String>, channel: String = "chat"): QuestionBlock {
        return client.post("$baseUrl/agent/questions/$id/answer") {
            url.parameters.append("channel", channel)
            contentType(ContentType.Application.Json)
            setBody(QuestionAnswerRequest(choices))
        }.orRefusal().body()
    }

    // TTS — agent endpoint
    suspend fun getTtsVoices(): List<TtsVoice> {
        return client.get("$baseUrl/agent/tts/voices").body()
    }

    suspend fun getTtsVoice(): String {
        val response: TtsVoiceResponse = client.get("$baseUrl/agent/tts/voice").body()
        return response.voice
    }

    /** The name the user gave Maggie (personality `name`); blank when unset. */
    suspend fun getAgentName(): String {
        val response: PersonalityResponse = client.get("$baseUrl/agent/personality").body()
        return response.name
    }

    suspend fun setTtsVoice(voice: String) {
        client.put("$baseUrl/agent/tts/voice") {
            contentType(ContentType.Application.Json)
            setBody(buildJsonObject { put("voice", voice) })
        }
    }

    suspend fun synthesizeSpeech(text: String, voice: String): ByteArray {
        val response = client.post("$baseUrl/agent/tts/synthesize") {
            contentType(ContentType.Application.Json)
            setBody(TtsSynthesizeRequest(text = text, voice = voice))
        }
        return response.bodyAsChannel().readRemaining().readByteArray()
    }

    /** The synthesis as it arrives, chunk by chunk; a refused one raises its `detail`. */
    fun streamSpeech(text: String, voice: String): Flow<ByteArray> = channelFlow {
        client.preparePost("$baseUrl/agent/tts/synthesize") {
            contentType(ContentType.Application.Json)
            setBody(TtsSynthesizeRequest(text = text, voice = voice))
        }.execute { response ->
            if (!response.status.isSuccess()) {
                val body = response.bodyAsText()
                val detail = Regex("\"detail\"\\s*:\\s*\"([^\"]+)\"").find(body)?.groupValues?.get(1)
                throw IllegalStateException(detail ?: body.ifBlank { "HTTP ${response.status.value}" })
            }
            val channel = response.bodyAsChannel()
            val buffer = ByteArray(8 * 1024)
            while (true) {
                val read = channel.readAvailable(buffer)
                if (read < 0) break
                if (read > 0) send(buffer.copyOf(read))
            }
        }
    }

    /**
     * The type Whisper is told the clip is, read off the name rather than hardcoded:
     * the microphone now writes WAV, since raw PCM is the only thing the phone's own
     * engine can be fed (MAG-222), and a stale `audio/mp4` would mislabel it.
     */
    internal fun audioContentType(audioFile: File): String = when (audioFile.extension.lowercase()) {
        "wav" -> "audio/wav"
        "webm" -> "audio/webm"
        else -> "audio/mp4"
    }
}
