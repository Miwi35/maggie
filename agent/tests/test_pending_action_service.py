"""Writing a pending action, then telling Mercure (MAG-1066).

Real queries on an in-memory database (the `pending_db` fixture), the Mercure publication mocked.
"""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest

from app.db.pending_action_model import PendingActionStatus
from app.db.pending_action_repository import pending_action_repo
from app.domain.approvals.pending import pending_action_service
from tests.test_pending_action_repository import OTHER_USER, USER, hold, write


@pytest.fixture()
def recorded():
    with patch("app.domain.approvals.pending.record_decision", AsyncMock()) as record:
        yield record


def overdue(pending_db, **overrides):
    return write(
        pending_db.session,
        user_id=overrides.pop("user_id", USER),
        tool_name="delete_event",
        arguments={"eventId": overrides.pop("event_id", "evt-old")},
        source="chat",
        status=overrides.pop("status", PendingActionStatus.PENDING),
        created_at=datetime.now(UTC) - timedelta(days=2),
        expires_at=datetime.now(UTC) - timedelta(minutes=1),
    )


async def test_create_publishes_the_action(pending_db):
    action = await hold()

    pending_db.published.assert_awaited_once()
    topic, payload = pending_db.published.await_args.args
    assert topic == f"/approvals/{USER}"
    assert payload["id"] == action.id
    assert payload["status"] == "pending"


async def test_an_identical_call_is_not_published_again(pending_db):
    first = await hold()
    second = await hold()

    assert second.id == first.id
    assert pending_db.published.await_count == 1


async def test_decide_publishes_the_decided_action(pending_db):
    action = await hold()
    pending_db.published.reset_mock()

    await pending_action_service.decide(str(action.id), PendingActionStatus.DENIED)

    pending_db.published.assert_awaited_once()
    topic, payload = pending_db.published.await_args.args
    assert topic == f"/approvals/{USER}"
    assert payload["status"] == "denied"


async def test_a_refused_decision_publishes_nothing(pending_db):
    action = await hold()
    await pending_action_service.decide(str(action.id), PendingActionStatus.APPROVED, "{}")
    pending_db.published.reset_mock()

    assert await pending_action_service.decide(str(action.id), PendingActionStatus.DENIED) is None
    pending_db.published.assert_not_awaited()


async def test_settle_publishes_the_settled_action(pending_db):
    action = await hold()
    await pending_action_service.decide(str(action.id), PendingActionStatus.APPROVED)
    pending_db.published.reset_mock()

    settled = await pending_action_service.settle(str(action.id), PendingActionStatus.APPROVED, '{"deleted": true}')

    assert settled is not None
    pending_db.published.assert_awaited_once()
    assert pending_db.published.await_args.args[1]["result"] == '{"deleted": true}'


async def test_expire_overdue_publishes_each_expired_action(pending_db, recorded):
    overdue(pending_db, event_id="evt-a")
    overdue(pending_db, user_id=OTHER_USER, event_id="evt-b")

    assert await pending_action_service.expire_overdue() == 2

    topics = sorted(call.args[0] for call in pending_db.published.await_args_list)
    assert topics == [f"/approvals/{OTHER_USER}", f"/approvals/{USER}"]
    assert {call.args[1]["status"] for call in pending_db.published.await_args_list} == {"expired"}

    pending_db.published.reset_mock()
    assert await pending_action_service.expire_overdue() == 0
    pending_db.published.assert_not_awaited()


async def test_each_expiry_leaves_one_line_in_the_thread_without_a_channel(pending_db, recorded):
    stale = overdue(pending_db)

    await pending_action_service.expire_overdue()
    await pending_action_service.expire_overdue()

    recorded.assert_awaited_once()
    action, channel = recorded.await_args.args
    assert str(action.id) == str(stale.id)
    assert action.status == PendingActionStatus.EXPIRED
    assert channel is None


async def test_a_fresh_or_answered_action_leaves_no_line(pending_db, recorded):
    overdue(pending_db, status=PendingActionStatus.DENIED)
    await hold()

    assert await pending_action_service.expire_overdue() == 0
    recorded.assert_not_awaited()


async def test_a_mercure_failure_never_fails_the_write(pending_db, recorded):
    pending_db.published.side_effect = RuntimeError("hub down")

    action = await hold()
    assert await pending_action_repo.get_for_user(USER, str(action.id)) is not None

    decided = await pending_action_service.decide(str(action.id), PendingActionStatus.APPROVED)
    assert decided is not None
    assert (await pending_action_service.settle(str(action.id), PendingActionStatus.APPROVED, "{}")) is not None

    stale = overdue(pending_db)
    assert await pending_action_service.expire_overdue() == 1
    reread = await pending_action_repo.get_for_user(USER, str(stale.id))
    assert reread is not None
    assert reread.status == PendingActionStatus.EXPIRED
