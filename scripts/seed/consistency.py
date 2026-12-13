"""seed データとオントロジー定義の突合。"""

from backend.domain.snapshot import Snapshot
from backend.ontology.ir import Policies


def check_skill_hierarchy(snapshot: Snapshot, policies: Policies) -> None:
    """Skill.parentSkillId と、オントロジーのスキル階層が一致しなければ拒否する。"""
    parents = {s.id: s.parent_skill_id for s in snapshot.skills if s.parent_skill_id}
    actual = {skill: tuple(sorted(_ancestors(skill, parents))) for skill in parents}
    expected = policies.skill_hierarchy
    differing = sorted(s for s in actual.keys() | expected.keys()
                       if actual.get(s) != expected.get(s))
    if differing:
        raise ValueError(f"スキル階層がオントロジーと一致しない: {', '.join(differing)}")


def _ancestors(skill: str, parents: dict[str, str]) -> list[str]:
    found: list[str] = []
    while (skill := parents.get(skill)) and skill not in found:
        found.append(skill)
    return found
