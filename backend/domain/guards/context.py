"""ガードの入力。"""

from dataclasses import dataclass

from backend.domain.entities import Person, ProcurementCase, Task
from backend.domain.snapshot import Snapshot
from backend.ontology.ir import Policies


class MissingFactError(LookupError):
    """判定に必要な事実が snapshot にない。呼び出し側は拒否する（fail closed）。"""


@dataclass(frozen=True)
class AssignmentContext:
    """「この人をこのタスクに配置する」という候補。"""

    snapshot: Snapshot
    policies: Policies
    task: Task
    person: Person

    @property
    def case(self) -> ProcurementCase:
        case = self.snapshot.find("cases", self.task.case_id)
        if case is None:
            raise MissingFactError(f"case {self.task.case_id}")
        return case
