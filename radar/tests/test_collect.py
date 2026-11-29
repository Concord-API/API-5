from datetime import date

from radar.collect import build_snapshot
from radar.sprints import Sprint

SPRINTS = [Sprint(3, date(2026, 11, 2), date(2026, 11, 22))]


def issue_item(item_id, number, title, status=None, status_since=None, closed_at=None, assignees=(), sprint=None,
               comments=(), hours=None, state_reason=None):
    return {
        "id": item_id,
        "type": "ISSUE",
        "content": {
            "number": number,
            "title": title,
            "state": "CLOSED" if closed_at else "OPEN",
            "createdAt": "2026-11-03T13:00:00Z",
            "closedAt": closed_at,
            "stateReason": state_reason,
            "assignees": {"nodes": [{"login": login} for login in assignees]},
            "comments": {"nodes": [{"author": {"login": login}, "createdAt": at} for login, at in comments]},
            "issueFieldValues": {"nodes": [{"name": "Alta", "field": {"name": "Prioridade"}}]
                                 + ([{"name": sprint, "field": {"name": "Sprint"}}] if sprint else [])
                                 + ([{"value": hours, "field": {"name": "Horas"}}] if hours is not None else [])},
        },
        "status": {"name": status, "updatedAt": status_since} if status else None,
        "radar": None,
        "semana": None,
        "etapa": None,
        "valor": None,
        "dias": None,
    }


def metric_item(item_id, semana, etapa, valor, dia=None):
    return {
        "id": item_id,
        "type": "DRAFT_ISSUE",
        "content": {"title": f"{etapa} · {semana}", "assignees": {"nodes": []}},
        "status": None,
        "radar": {"name": "Métrica"},
        "semana": {"name": semana} if semana else None,
        "dia": {"name": dia} if dia else None,
        "etapa": {"name": etapa},
        "valor": {"number": valor},
        "dias": None,
    }


def commit(oid, authored, parents=1, login=None):
    author = {"user": {"login": login, "id": f"U_{login}"}} if login else {"user": None}
    return {"commit": {"oid": oid, "authoredDate": authored, "parents": {"totalCount": parents}, "author": author}}


def pull(number, branch, base, commits, reviews=(), merged_at=None):
    return {
        "number": number,
        "headRefName": branch,
        "baseRefName": base,
        "createdAt": "2026-11-06T10:00:00Z",
        "mergedAt": merged_at,
        "reviews": {"nodes": [{"submittedAt": at} for at in reviews]},
        "commits": {"nodes": commits},
    }


def snapshot(items=(), pulls=None):
    return build_snapshot(date(2026, 11, 16), SPRINTS, list(items), pulls or {})


def test_keeps_only_the_tasks_of_the_board():
    result = snapshot([
        issue_item("I1", 401, "27.3 Add the CSV export endpoint", "Todo", "2026-11-04T12:00:00Z", assignees=["ana"],
                   sprint="Sprint 3", hours=3),
        issue_item("I2", 327, "US-27 — As a user, I want to export to CSV"),
        issue_item("I3", 245, "DevOps"),
        issue_item("I4", 382, "DVP-70 Add the Radar workflow", "Done", "2026-11-15T12:00:00Z", closed_at="2026-11-15T12:00:00Z"),
    ])

    assert [task["task"] for task in result["tasks"]] == ["27.3", "DVP-70"]
    first = result["tasks"][0]
    assert first == {
        "item_id": "I1",
        "number": 401,
        "task": "27.3",
        "story": "US-27",
        "title": "27.3 Add the CSV export endpoint",
        "state": "OPEN",
        "created_at": "2026-11-03T13:00:00Z",
        "closed_at": None,
        "status": "Todo",
        "status_since": "2026-11-04T12:00:00Z",
        "assignees": ["ana"],
        "sprint": 3,
        "hours": 3,
        "state_reason": None,
        "days_in_status": None,
    }
    assert result["tasks"][1]["sprint"] is None
    assert result["tasks"][1]["hours"] == 0


def test_keeps_the_metric_items_apart_from_the_tasks():
    result = snapshot([metric_item("M1", "S3·1", "Commits", 44)])

    assert result["tasks"] == []
    assert result["metrics"] == [
        {"item_id": "M1", "semana": "S3·1", "dia": None, "etapa": "Commits", "valor": 44, "pessoa": None}]


def test_links_each_pull_request_to_its_task_with_first_commit_and_first_review():
    result = snapshot(pulls={"API5-Backend": [
        pull(51, "27.3-Add-the-CSV-export-endpoint", "us27",
             [commit("b", "2026-11-06T09:00:00Z"), commit("a", "2026-11-05T09:00:00Z")],
             reviews=["2026-11-08T10:00:00Z", "2026-11-07T10:00:00Z"],
             merged_at="2026-11-09T10:00:00Z"),
    ]})

    assert result["pulls"] == [{
        "repo": "API5-Backend",
        "number": 51,
        "branch": "27.3-Add-the-CSV-export-endpoint",
        "base": "us27",
        "task": "27.3",
        "created_at": "2026-11-06T10:00:00Z",
        "merged_at": "2026-11-09T10:00:00Z",
        "first_commit_at": "2026-11-05T09:00:00Z",
        "first_review_at": "2026-11-07T10:00:00Z",
    }]


def test_counts_each_commit_once_without_merge_commits():
    result = snapshot(pulls={"API5-Frontend": [
        pull(10, "27.4-Add-the-export-button", "us27",
             [commit("a", "2026-11-05T09:00:00Z", login="ana"), commit("m", "2026-11-05T10:00:00Z", parents=2)]),
        pull(11, "us27", "main",
             [commit("a", "2026-11-05T09:00:00Z"), commit("c", "2026-11-06T09:00:00Z")]),
    ]})

    assert result["commits"] == [
        {"repo": "API5-Frontend", "sha": "a", "date": "2026-11-05T09:00:00Z", "task": "27.4",
         "author": "ana", "author_id": "U_ana"},
        {"repo": "API5-Frontend", "sha": "c", "date": "2026-11-06T09:00:00Z", "task": None,
         "author": None, "author_id": None},
    ]


def test_records_the_day_and_the_sprint_windows():
    result = snapshot()

    assert result["date"] == "2026-11-16"
    assert result["sprints"] == [{"number": 3, "start": "2026-11-02", "end": "2026-11-22"}]


def test_keeps_the_person_of_a_metric_item():
    item = metric_item("M2", "S3", "Commits por pessoa", 12)
    item["content"]["assignees"]["nodes"] = [{"login": "ana"}]

    assert snapshot([item])["metrics"][0]["pessoa"] == "ana"


def test_keeps_the_stories_with_their_sprint():
    result = snapshot([
        issue_item("I2", 327, "US-27 — As a user, I want to export to CSV", sprint="Sprint 4"),
        issue_item("I1", 401, "27.3 Add the CSV export endpoint", sprint="Sprint 4"),
    ])

    assert result["stories"] == [{"number": 327, "story": "US-27", "sprint": 4, "state": "OPEN"}]


def test_the_comments_on_a_task_and_the_last_move_of_its_card_are_work_of_its_people():
    result = snapshot([
        issue_item("I1", 401, "27.3 Add the CSV export endpoint", "In Progress", "2026-11-12T12:00:00Z",
                   assignees=["ana", "bia"], comments=[("caio", "2026-11-13T12:00:00Z")]),
        issue_item("I2", 327, "US-27 — As a user, I want to export to CSV", comments=[("vini", "2026-11-14T12:00:00Z")]),
    ])

    assert result["activity"] == [
        {"date": "2026-11-12T12:00:00Z", "author": "ana"},
        {"date": "2026-11-12T12:00:00Z", "author": "bia"},
        {"date": "2026-11-13T12:00:00Z", "author": "caio"},
    ]


def test_keeps_the_day_of_a_burndown_metric_item():
    result = snapshot([metric_item("M3", None, "Restante", 12, dia="S3·02/11")])

    assert result["metrics"] == [
        {"item_id": "M3", "semana": None, "dia": "S3·02/11", "etapa": "Restante", "valor": 12, "pessoa": None}]


def test_keeps_why_a_task_was_closed():
    result = snapshot([
        issue_item("I1", 401, "27.3 Add the CSV export endpoint", "Done", "2026-11-15T12:00:00Z",
                   closed_at="2026-11-15T12:00:00Z", state_reason="NOT_PLANNED", hours=2),
    ])

    assert result["tasks"][0]["state_reason"] == "NOT_PLANNED"
    assert result["tasks"][0]["hours"] == 2
