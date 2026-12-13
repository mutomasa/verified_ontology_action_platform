"""snapshot の主キー重複・参照切れ・循環の検査。"""

from collections import Counter, defaultdict

from backend.domain.graph import find_cycle
from backend.domain.snapshot.models import KEYS, Snapshot, key_of

# (コレクション, 外部キー属性, 参照先コレクション)
REFERENCES = (
    ("skills", "parent_skill_id", "skills"),
    ("persons", "department_id", "departments"),
    ("person_skills", "person_id", "persons"),
    ("person_skills", "skill_id", "skills"),
    ("person_roles", "person_id", "persons"),
    ("person_roles", "role_id", "roles"),
    ("cases", "supplier_id", "suppliers"),
    ("cases", "requester_id", "persons"),
    ("tasks", "case_id", "cases"),
    ("tasks", "required_role", "roles"),
    ("requirements", "task_id", "tasks"),
    ("requirements", "skill_id", "skills"),
    ("dependencies", "task_id", "tasks"),
    ("dependencies", "predecessor_id", "tasks"),
    ("conflicts", "person_id", "persons"),
    ("conflicts", "supplier_id", "suppliers"),
    ("actors", "person_id", "persons"),
    ("assignments", "task_id", "tasks"),
    ("assignments", "person_id", "persons"),
    ("assignments", "created_by", "actors"),
    ("assignments", "approved_by", "actors"),
)


class SnapshotIntegrityError(ValueError):
    pass


def check_integrity(snapshot: Snapshot) -> None:
    problems = [*_duplicates(snapshot), *_dangling(snapshot), *_cycles(snapshot)]
    if problems:
        raise SnapshotIntegrityError("; ".join(problems))


def _duplicates(snapshot: Snapshot) -> list[str]:
    return [
        f"{name} の主キー重複: {key}"
        for name in KEYS
        for key, count in Counter(key_of(name, e) for e in getattr(snapshot, name)).items()
        if count > 1
    ]


def _dangling(snapshot: Snapshot) -> list[str]:
    problems = []
    for source, attribute, target in REFERENCES:
        known = {entity.id for entity in getattr(snapshot, target)}
        values = {getattr(entity, attribute) for entity in getattr(snapshot, source)} - {None}
        problems += [f"{source}.{attribute} の参照切れ: {v}" for v in sorted(values - known)]
    return problems


def _cycles(snapshot: Snapshot) -> list[str]:
    skills = {s.id: [s.parent_skill_id] for s in snapshot.skills if s.parent_skill_id}
    tasks: dict[str, list[str]] = defaultdict(list)
    for dependency in snapshot.dependencies:
        tasks[dependency.task_id].append(dependency.predecessor_id)
    found = (("スキル階層", find_cycle(skills)), ("工程依存", find_cycle(tasks)))
    return [f"{label}の循環: {' -> '.join(cycle)}" for label, cycle in found if cycle]
