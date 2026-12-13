"""ガードとは別経路で事後状態を調べる不変条件（R01 容量、R03 有効配置の一意性）。"""

from collections import Counter

from backend.domain.load import weekly_load
from backend.domain.snapshot import Snapshot
from backend.ontology.ir import Policies


def find_invariant_violations(policies: Policies, snapshot: Snapshot) -> tuple[str, ...]:
    return (*_overloads(policies, snapshot), *_double_assignments(snapshot))


def _overloads(policies: Policies, snapshot: Snapshot) -> list[str]:
    weeks = sorted({task.week for task in snapshot.tasks})
    counted = policies.capacity_counted_statuses
    return [
        f"R01 容量超過: {person.id} {week}"
        for person in snapshot.persons
        for week in weeks
        if weekly_load(snapshot, person.id, week, counted) > person.capacity_minutes_per_week
    ]


def _double_assignments(snapshot: Snapshot) -> list[str]:
    active = Counter(a.task_id for a in snapshot.assignments if a.is_active)
    return [f"R03 有効配置の重複: {task}" for task, count in sorted(active.items()) if count > 1]
