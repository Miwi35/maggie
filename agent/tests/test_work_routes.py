"""`GET /work` and `POST /work/{id}/stop` (MAG-1081): the user's works only, in the order of the contract."""

from datetime import UTC, datetime, timedelta

from app.db.work_model import Work, WorkStatus

USER = "test-user"
OTHER = "other-user"
T0 = datetime(2026, 11, 30, 9, tzinfo=UTC)


def write(work_db, *, user_id=USER, title="Travail", status=WorkStatus.RUNNING, minutes=0, finished=None) -> str:
    session = work_db.session()._session
    work = Work(
        user_id=user_id,
        title=title,
        request="Demande",
        status=status,
        steps=[],
        created_at=T0 + timedelta(minutes=minutes),
        updated_at=T0 + timedelta(minutes=minutes),
        finished_at=finished,
    )
    session.add(work)
    session.commit()
    work_id = work.id
    session.close()
    return work_id


def test_requires_auth(client):
    assert client.get("/work").status_code == 401
    assert client.post("/work/abc/stop").status_code == 401


def test_lists_active_then_finished_for_the_user_only(authed_client, work_db):
    write(work_db, title="attend", status=WorkStatus.WAITING, minutes=5)
    write(work_db, title="tourne", minutes=1)
    write(work_db, title="autre", user_id=OTHER)
    write(work_db, title="fini avant", status=WorkStatus.DONE, finished=T0 + timedelta(hours=1))
    write(work_db, title="arrêté après", status=WorkStatus.STOPPED, finished=T0 + timedelta(hours=2))
    write(work_db, title="échoué", status=WorkStatus.FAILED, finished=T0 + timedelta(hours=3), user_id=OTHER)

    active = authed_client.get("/work", params={"status": "active"}).json()
    finished = authed_client.get("/work", params={"status": "finished"}).json()

    assert [w["title"] for w in active] == ["tourne", "attend"]
    assert [w["title"] for w in finished] == ["arrêté après", "fini avant"]
    assert set(active[0]) >= {"id", "status", "now", "steps", "doneWhen", "answerMessageId", "proactionId"}


def test_stop_of_a_finished_work_is_409(authed_client, work_db):
    work_id = write(work_db, status=WorkStatus.DONE, finished=T0)

    assert authed_client.post(f"/work/{work_id}/stop").status_code == 409
    work_db.published.assert_not_awaited()


def test_stop_of_another_users_work_is_404(authed_client, work_db):
    work_id = write(work_db, user_id=OTHER)

    assert authed_client.post(f"/work/{work_id}/stop").status_code == 404
    assert authed_client.post("/work/unknown/stop").status_code == 404


def test_stop_of_a_work_without_a_run_here_marks_it_stopped(authed_client, work_db):
    work_id = write(work_db)

    response = authed_client.post(f"/work/{work_id}/stop")

    assert response.status_code == 200
    assert response.json()["status"] == "stopped"
    topic, payload = work_db.published.await_args.args
    assert topic == f"/work/{USER}" and payload["status"] == "stopped"
