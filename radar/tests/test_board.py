from datetime import date

from radar.board import (Board, Metric, days_in_status, known_days, known_options, known_weeks, plan_days, plan_metrics,
                         plan_times)


def task(item_id, status, since, state="OPEN", days=None):
    return {"item_id": item_id, "status": status, "status_since": since, "state": state, "days_in_status": days}


def test_counts_whole_days_since_the_last_status_change_in_the_local_day():
    assert days_in_status("2026-11-12T02:30:00Z", date(2026, 11, 16), "America/Sao_Paulo") == 5
    assert days_in_status("2026-11-16T11:00:00Z", date(2026, 11, 16), "America/Sao_Paulo") == 0


def test_fills_the_days_of_open_tasks_that_are_not_done():
    tasks = [
        task("A", "Todo", "2026-11-04T15:00:00Z"),
        task("B", "Review", "2026-11-14T15:00:00Z"),
        task("C", "Done", "2026-11-10T15:00:00Z", state="CLOSED"),
        task("D", None, None),
    ]

    assert plan_days(tasks, {}, date(2026, 11, 16), "America/Sao_Paulo") == {"A": 12, "B": 2}


def test_does_not_rewrite_a_value_that_did_not_change():
    tasks = [task("A", "Todo", "2026-11-04T15:00:00Z"), task("B", "Review", "2026-11-14T15:00:00Z")]

    assert plan_days(tasks, {"A": 12, "B": 1}, date(2026, 11, 16), "America/Sao_Paulo") == {"B": 2}


def test_clears_the_days_of_a_task_that_left_the_open_columns():
    tasks = [
        task("C", "Done", "2026-11-10T15:00:00Z", state="CLOSED"),
        task("D", None, None),
        task("E", "Done", "2026-11-10T15:00:00Z", state="CLOSED"),
    ]

    assert plan_days(tasks, {"C": 4, "D": 1}, date(2026, 11, 16), "America/Sao_Paulo") == {"C": None, "D": None}


def test_creates_only_the_metrics_that_are_not_on_the_board():
    existing = [{"item_id": "M1", "semana": "S3·1", "etapa": "Commits", "valor": 44}]
    metrics = [Metric("S3·1", "Commits", 44), Metric("S3·1", "Tasks criadas", 38)]

    creates, updates = plan_metrics(existing, metrics)

    assert creates == [Metric("S3·1", "Tasks criadas", 38)]
    assert updates == []


def test_updates_the_value_of_a_metric_that_is_already_on_the_board():
    existing = [{"item_id": "M1", "semana": "S3·2", "etapa": "Commits", "valor": 10}]

    creates, updates = plan_metrics(existing, [Metric("S3·2", "Commits", 12)])

    assert creates == []
    assert updates == [("M1", Metric("S3·2", "Commits", 12))]


def test_the_title_names_the_stage_and_the_week():
    assert Metric("Planning S3", "Commits", 50).title == "Commits · Planning S3"


def test_skips_the_metrics_whose_week_has_no_option_on_the_board():
    metrics = [Metric("S4·1", "Commits", 3), Metric("S5·1", "Commits", 2)]

    kept, skipped = known_weeks(metrics, {"S4·1": "o1"})

    assert kept == [Metric("S4·1", "Commits", 3)]
    assert skipped == ["S5·1"]


def test_writes_only_the_task_times_that_changed_and_clears_the_ones_that_went_away():
    times = {"A": {"Dias até o 1º commit": 4, "Dias esperando revisão": 3}, "B": {"Dias até o 1º commit": None}}
    current = {"A": {"Dias até o 1º commit": 4, "Dias esperando revisão": 2}, "B": {"Dias até o 1º commit": 7}}

    assert plan_times(times, current) == [("A", "Dias esperando revisão", 3), ("B", "Dias até o 1º commit", None)]


def test_writes_only_the_story_options_that_exist_on_the_board():
    writes = [("A", "US", "US-15"), ("B", "US", "US-46"), ("C", "US", None)]

    assert known_options(writes, {"US-15": "o1"}) == [("A", "US", "US-15"), ("C", "US", None)]


def test_the_metric_of_each_person_is_a_different_item():
    existing = [{"item_id": "M1", "semana": "S3", "etapa": "Commits por pessoa", "valor": 5, "pessoa": "ana"}]
    metrics = [Metric("S3", "Commits por pessoa", 6, "ana", "U1"), Metric("S3", "Commits por pessoa", 2, "bia", "U2")]

    creates, updates = plan_metrics(existing, metrics)

    assert creates == [Metric("S3", "Commits por pessoa", 2, "bia", "U2")]
    assert updates == [("M1", Metric("S3", "Commits por pessoa", 6, "ana", "U1"))]
    assert creates[0].title == "Commits por pessoa · S3 · bia"


def test_the_title_of_a_burndown_metric_names_the_day():
    assert Metric(None, "Restante", 12, dia="S4·23/11").title == "Restante · S4·23/11"


def test_the_metric_of_each_day_is_a_different_item():
    existing = [{"item_id": "M1", "semana": None, "dia": "S4·23/11", "etapa": "Restante", "valor": 73}]
    metrics = [Metric(None, "Restante", 73, dia="S4·23/11"), Metric(None, "Restante", 70, dia="S4·24/11")]

    creates, updates = plan_metrics(existing, metrics)

    assert creates == [Metric(None, "Restante", 70, dia="S4·24/11")]
    assert updates == []


def test_skips_the_burndown_metrics_whose_day_has_no_option_on_the_board():
    metrics = [Metric(None, "Ideal", 73, dia="S4·23/11"), Metric(None, "Ideal", 68, dia="S4·24/11")]

    kept, skipped = known_days(metrics, {"S4·23/11": "o1"})

    assert kept == [Metric(None, "Ideal", 73, dia="S4·23/11")]
    assert skipped == ["S4·24/11"]


class Recorder:
    def __init__(self):
        self.values = {}

    def graphql(self, query, **variables):
        if "addProjectV2DraftIssue" in query:
            return {"addProjectV2DraftIssue": {"projectItem": {"id": "NEW"}}}
        self.values[variables["field"]] = variables["value"]
        return {}


def fields(*names):
    return {name: {"id": name, "options": {option: f"{name}:{option}" for option in options}}
            for name, options in names}


def test_a_burndown_metric_is_written_with_its_day_and_no_week():
    client = Recorder()
    board = Board(client, "P", fields(("Radar", ["Métrica"]), ("Semana", ["S4"]), ("Dia", ["S4·23/11"]),
                                      ("Etapa", ["Restante"]), ("Valor", [])))

    board.create_metric(Metric(None, "Restante", 73, dia="S4·23/11"))

    assert client.values == {
        "Radar": {"singleSelectOptionId": "Radar:Métrica"},
        "Dia": {"singleSelectOptionId": "Dia:S4·23/11"},
        "Etapa": {"singleSelectOptionId": "Etapa:Restante"},
        "Valor": {"number": 73},
    }
