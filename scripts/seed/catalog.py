"""seed の固定マスタ（plan.md §4.1, §5）。すべて架空。"""

from backend.domain.entities import (
    Actor, Department, Person, PersonRole, PersonSkill, Role, Skill,
)

WEEKS = tuple(f"2027-W{number:02d}" for number in range(1, 9))
PREVIOUS_WEEK = "2026-W53"
VALID_UNTIL = "2027-W52"

# 工程 → (必要スキル, 担当ロール)。並びが工程の順序。
STAGES = {
    "REQUIREMENTS": (("REQUIREMENT_ANALYSIS",), "BUYER"),
    "RFQ": (("SOURCING", "RFQ"), "BUYER"),
    "EVALUATION": (("QUOTE_EVALUATION",), "BUYER"),
    "NEGOTIATION": (("NEGOTIATION",), "BUYER"),
    "CONTRACT_REVIEW": (("CONTRACT_REVIEW",), "LEGAL"),
    "APPROVAL": (("APPROVAL",), "APPROVER"),
    "DELIVERY": (("DELIVERY_MANAGEMENT",), "BUYER"),
    "INSPECTION": (("INSPECTION",), "INSPECTOR"),
}
ROLE_IDS = ("BUYER", "LEGAL", "APPROVER", "INSPECTOR", "MANAGER")
BASE_SKILLS = tuple(skill for skills, _ in STAGES.values() for skill in skills)
SKILLS_BY_ROLE = {
    role: tuple(s for skills, r in STAGES.values() if r == role for s in skills)
    for role in ROLE_IDS
}
PARENT_SKILLS = {
    "GLOBAL_SOURCING": "SOURCING",
    "E_RFQ": "RFQ",
    "COST_ANALYSIS": "QUOTE_EVALUATION",
    "STRATEGIC_NEGOTIATION": "NEGOTIATION",
    "LEGAL_COMPLIANCE": "CONTRACT_REVIEW",
    "LOGISTICS": "DELIVERY_MANAGEMENT",
    "QUALITY_INSPECTION": "INSPECTION",
}

# 固定デモ用レコード: ID → (名前, ロール, スキル, active)。週上限は全員2400分。
# P001〜P004 は既存負荷となる REQUIREMENTS 工程を担当するため REQUIREMENT_ANALYSIS も持つ。
FIXED_PEOPLE = {
    "P001": ("Buyer-A", ("BUYER",), {"SOURCING": 4, "RFQ": 4, "REQUIREMENT_ANALYSIS": 3}, True),
    "P002": ("Buyer-B", ("BUYER",), {"SOURCING": 5, "RFQ": 5, "REQUIREMENT_ANALYSIS": 3}, True),
    "P003": ("Buyer-C", ("BUYER",), {"SOURCING": 2, "RFQ": 2, "REQUIREMENT_ANALYSIS": 3}, True),
    "P004": ("Buyer-D", ("BUYER",), {"SOURCING": 5, "RFQ": 5, "REQUIREMENT_ANALYSIS": 3}, True),
    "P005": ("Approver-A", ("APPROVER",), {"APPROVAL": 4}, True),
    "P006": ("DualRole-A", ("BUYER", "APPROVER"), {"SOURCING": 4, "RFQ": 4, "APPROVAL": 4}, True),
    "P007": ("Inactive-A", ("BUYER",), {"SOURCING": 5, "RFQ": 5}, False),
}


def departments() -> list[Department]:
    names = ("調達部", "法務部", "品質保証部", "事業部")
    return [Department(id=f"D{i:03d}", name=name) for i, name in enumerate(names, 1)]


def roles() -> list[Role]:
    return [Role(id=role, name=role.title()) for role in ROLE_IDS]


def skills() -> list[Skill]:
    return [
        Skill(id=skill, name=skill.replace("_", " ").title(),
              parent_skill_id=PARENT_SKILLS.get(skill))
        for skill in (*BASE_SKILLS, *PARENT_SKILLS)
    ]


def fixed_people() -> tuple[list[Person], list[PersonRole], list[PersonSkill]]:
    persons, person_roles, person_skills = [], [], []
    for person_id, (name, role_ids, levels, active) in FIXED_PEOPLE.items():
        persons.append(Person(id=person_id, name=name, department_id="D001", active=active,
                              capacity_minutes_per_week=2400))
        person_roles += [PersonRole(person_id=person_id, role_id=role) for role in role_ids]
        person_skills += [
            PersonSkill(person_id=person_id, skill_id=skill, level=level,
                        valid_until_week=VALID_UNTIL)
            for skill, level in levels.items()
        ]
    return persons, person_roles, person_skills


def actors() -> list[Actor]:
    return [
        Actor(id="A001", person_id="P026", role_ids=("MANAGER",)),
        Actor(id="A002", person_id="P027", role_ids=("MANAGER",)),
        Actor(id="A003", person_id="P005", role_ids=("APPROVER",)),
        Actor(id="A004", person_id="P001", role_ids=("BUYER",)),
    ]
