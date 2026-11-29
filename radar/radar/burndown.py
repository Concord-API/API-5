from datetime import date, timedelta

from radar.board import DONE, Metric
from radar.metrics import _local_day
from radar.sprints import Sprint

REMAINING = "Restante"
IDEAL = "Ideal"
NOT_PLANNED = "NOT_PLANNED"


def sprint_days(sprint: Sprint) -> list[tuple[str, date]]:
    days = []
    day = sprint.start
    while day <= sprint.end:
        if day.weekday() < 5:
            days.append((f"S{sprint.number}·{day:%d/%m}", day))
        day += timedelta(days=1)
    return days


def _done_on(task: dict, timezone: str) -> date | None:
    if task["status"] != DONE or not task["status_since"]:
        return None
    return _local_day(task["status_since"], timezone)


def burndown_metrics(snapshot: dict, sprints: list[Sprint], today: date, timezone: str) -> list[Metric]:
    metrics = []
    for sprint in sprints:
        tasks = [
            task for task in snapshot["tasks"]
            if task["sprint"] == sprint.number and task["state_reason"] != NOT_PLANNED
        ]
        done = {task["item_id"]: _done_on(task, timezone) for task in tasks}
        total = sum(task["hours"] for task in tasks)
        days = sprint_days(sprint)
        last = len(days) - 1
        for index, (label, day) in enumerate(days):
            if day > today:
                break
            remaining = sum(
                task["hours"] for task in tasks
                if done[task["item_id"]] is None or done[task["item_id"]] > day
            )
            ideal = round(total * (last - index) / last, 1) if last else 0
            metrics.append(Metric(None, REMAINING, remaining, dia=label))
            metrics.append(Metric(None, IDEAL, ideal, dia=label))
    return metrics
