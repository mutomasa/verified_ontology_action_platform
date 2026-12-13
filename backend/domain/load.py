"""週次稼働の集計。固定値を持たず、常に配置から計算する。"""

from collections.abc import Container

from backend.domain.snapshot import Snapshot


def weekly_load(
    snapshot: Snapshot, person_id: str, week: str, counted_statuses: Container[str]
) -> int:
    assigned = {
        a.task_id for a in snapshot.assignments
        if a.person_id == person_id and a.status in counted_statuses
    }
    return sum(t.workload_minutes for t in snapshot.tasks if t.id in assigned and t.week == week)
