from datetime import date

from radar.board import Metric
from radar.burndown import IDEAL, REMAINING, burndown_metrics, sprint_days
from radar.sprints import Sprint

TZ = "America/Sao_Paulo"
S3 = Sprint(3, date(2026, 11, 2), date(2026, 11, 13))
S4 = Sprint(4, date(2026, 11, 23), date(2026, 12, 11))


def task(number, hours, sprint=3, status="Todo", since=None, state_reason=None):
    return {"item_id": f"I{number}", "number": number, "sprint": sprint, "hours": hours, "status": status,
            "status_since": since, "state_reason": state_reason}


def snapshot(*tasks):
    return {"tasks": list(tasks)}


def values(metrics, etapa):
    return {metric.dia: metric.valor for metric in metrics if metric.etapa == etapa}


def test_each_day_of_the_sprint_is_a_day_in_order_weekends_included():
    days = sprint_days(S4)

    assert days[0] == ("S4·23/11", date(2026, 11, 23))
    assert days[-1] == ("S4·11/12", date(2026, 12, 11))
    assert len(days) == 19
    assert ("S4·28/11", date(2026, 11, 28)) in days


def test_the_remaining_hours_drop_on_the_local_day_the_task_went_to_done():
    metrics = burndown_metrics(snapshot(
        task(1, 3, status="Done", since="2026-11-04T02:30:00Z"),
        task(2, 5),
    ), [S3], date(2026, 11, 13), TZ)

    remaining = values(metrics, REMAINING)
    assert remaining["S3·02/11"] == 8
    assert remaining["S3·03/11"] == 5
    assert remaining["S3·13/11"] == 5


def test_the_ideal_line_falls_linearly_to_zero_on_the_last_day():
    metrics = burndown_metrics(snapshot(task(1, 6), task(2, 5)), [S3], date(2026, 11, 13), TZ)

    ideal = values(metrics, IDEAL)
    assert ideal["S3·02/11"] == 11
    assert ideal["S3·06/11"] == 7
    assert ideal["S3·08/11"] == 5
    assert ideal["S3·13/11"] == 0


def test_a_task_closed_as_not_planned_is_left_out():
    metrics = burndown_metrics(snapshot(
        task(1, 4),
        task(2, 10, status="Done", since="2026-11-10T15:00:00Z", state_reason="NOT_PLANNED"),
    ), [S3], date(2026, 11, 13), TZ)

    assert values(metrics, REMAINING)["S3·02/11"] == 4
    assert values(metrics, IDEAL)["S3·02/11"] == 4


def test_only_the_tasks_of_the_sprint_count():
    metrics = burndown_metrics(snapshot(task(1, 2), task(2, 7, sprint=4), task(3, 1, sprint=None)),
                               [S3], date(2026, 11, 13), TZ)

    assert values(metrics, REMAINING)["S3·02/11"] == 2


def test_days_that_did_not_come_yet_are_left_out():
    metrics = burndown_metrics(snapshot(task(1, 2, sprint=4)), [S4], date(2026, 11, 25), TZ)

    assert sorted(values(metrics, REMAINING)) == ["S4·23/11", "S4·24/11", "S4·25/11"]


def test_past_sprints_are_rebuilt_from_the_board():
    metrics = burndown_metrics(snapshot(
        task(1, 2, status="Done", since="2026-11-05T15:00:00Z"),
        task(2, 2, sprint=4),
    ), [S3, S4], date(2026, 11, 23), TZ)

    assert len(values(metrics, REMAINING)) == 12 + 1
    assert Metric(None, REMAINING, 0, dia="S3·13/11") in metrics


def test_a_task_done_on_a_weekend_drops_on_that_day():
    metrics = burndown_metrics(snapshot(
        task(1, 3, sprint=4, status="Done", since="2026-11-29T00:35:00Z"),
        task(2, 4, sprint=4),
    ), [S4], date(2026, 11, 29), TZ)

    remaining = values(metrics, REMAINING)
    assert remaining["S4·27/11"] == 7
    assert remaining["S4·28/11"] == 4
    assert remaining["S4·29/11"] == 4
