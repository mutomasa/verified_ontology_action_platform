"""yaml-pg 用 schema（yaml_demo）を作成する。"""

from alembic import op

revision = "0001"
down_revision = None

SCHEMA = "yaml_demo"
WEEK = r"'^\d{4}-W(0[1-9]|[1-4]\d|5[0-3])$'"
ROLES = "'BUYER','LEGAL','APPROVER','INSPECTOR','MANAGER'"
STAGES = ("'REQUIREMENTS','RFQ','EVALUATION','NEGOTIATION',"
          "'CONTRACT_REVIEW','APPROVAL','DELIVERY','INSPECTION'")

# {s} は schema 名。参照される側から順に作る。
STATEMENTS = (
    "CREATE TABLE {s}.department (id text PRIMARY KEY, name text NOT NULL)",
    f"CREATE TABLE {{s}}.role (id text PRIMARY KEY CHECK (id IN ({ROLES})), name text NOT NULL)",
    """CREATE TABLE {s}.skill (
        id text PRIMARY KEY,
        name text NOT NULL,
        parent_skill_id text REFERENCES {s}.skill DEFERRABLE INITIALLY DEFERRED,
        CHECK (parent_skill_id <> id)
    )""",
    """CREATE TABLE {s}.person (
        id text PRIMARY KEY,
        name text NOT NULL,
        department_id text NOT NULL REFERENCES {s}.department,
        active boolean NOT NULL,
        capacity_minutes_per_week integer NOT NULL CHECK (capacity_minutes_per_week >= 0)
    )""",
    f"""CREATE TABLE {{s}}.person_skill (
        person_id text NOT NULL REFERENCES {{s}}.person,
        skill_id text NOT NULL REFERENCES {{s}}.skill,
        level integer NOT NULL CHECK (level BETWEEN 1 AND 5),
        valid_until_week text NOT NULL CHECK (valid_until_week ~ {WEEK}),
        PRIMARY KEY (person_id, skill_id)
    )""",
    """CREATE TABLE {s}.person_role (
        person_id text NOT NULL REFERENCES {s}.person,
        role_id text NOT NULL REFERENCES {s}.role,
        PRIMARY KEY (person_id, role_id)
    )""",
    """CREATE TABLE {s}.supplier (
        id text PRIMARY KEY,
        name text NOT NULL,
        risk_level text NOT NULL CHECK (risk_level IN ('LOW','MEDIUM','HIGH'))
    )""",
    """CREATE TABLE {s}.procurement_case (
        id text PRIMARY KEY,
        category text NOT NULL,
        amount_jpy bigint NOT NULL CHECK (amount_jpy >= 0),
        supplier_id text NOT NULL REFERENCES {s}.supplier,
        status text NOT NULL CHECK (status IN ('IN_PROGRESS','APPROVED','CLOSED')),
        requester_id text NOT NULL REFERENCES {s}.person
    )""",
    f"""CREATE TABLE {{s}}.task (
        id text PRIMARY KEY,
        case_id text NOT NULL REFERENCES {{s}}.procurement_case,
        stage text NOT NULL CHECK (stage IN ({STAGES})),
        status text NOT NULL CHECK (status IN ('OPEN','IN_PROGRESS','DONE')),
        week text NOT NULL CHECK (week ~ {WEEK}),
        workload_minutes integer NOT NULL CHECK (workload_minutes > 0),
        required_role text NOT NULL REFERENCES {{s}}.role,
        priority integer NOT NULL CHECK (priority BETWEEN 1 AND 5)
    )""",
    """CREATE TABLE {s}.skill_requirement (
        task_id text NOT NULL REFERENCES {s}.task,
        skill_id text NOT NULL REFERENCES {s}.skill,
        min_level integer NOT NULL CHECK (min_level BETWEEN 1 AND 5),
        PRIMARY KEY (task_id, skill_id)
    )""",
    """CREATE TABLE {s}.task_dependency (
        task_id text NOT NULL REFERENCES {s}.task,
        predecessor_id text NOT NULL REFERENCES {s}.task,
        PRIMARY KEY (task_id, predecessor_id),
        CHECK (task_id <> predecessor_id)
    )""",
    """CREATE TABLE {s}.conflict_of_interest (
        person_id text NOT NULL REFERENCES {s}.person,
        supplier_id text NOT NULL REFERENCES {s}.supplier,
        active boolean NOT NULL,
        PRIMARY KEY (person_id, supplier_id)
    )""",
    "CREATE TABLE {s}.actor (id text PRIMARY KEY, person_id text REFERENCES {s}.person)",
    """CREATE TABLE {s}.actor_role (
        actor_id text NOT NULL REFERENCES {s}.actor,
        role_id text NOT NULL REFERENCES {s}.role,
        PRIMARY KEY (actor_id, role_id)
    )""",
    """CREATE TABLE {s}.assignment (
        id text PRIMARY KEY,
        task_id text NOT NULL REFERENCES {s}.task,
        person_id text NOT NULL REFERENCES {s}.person,
        status text NOT NULL
            CHECK (status IN ('PROPOSED','CONFIRMED','COMPLETED','CANCELLED')),
        created_by text NOT NULL REFERENCES {s}.actor,
        approved_by text REFERENCES {s}.actor,
        version integer NOT NULL CHECK (version > 0)
    )""",
    # R03: 有効な配置は Task ごとに最大1件（取消・完了の履歴は何件でもよい）
    """CREATE UNIQUE INDEX uq_assignment_active_task ON {s}.assignment (task_id)
        WHERE status IN ('PROPOSED','CONFIRMED')""",
    "CREATE INDEX ix_assignment_person ON {s}.assignment (person_id)",
    # 全書込みはこの1行を FOR UPDATE で獲得してから snapshot を読む
    """CREATE TABLE {s}.domain_lock (
        id text PRIMARY KEY CONSTRAINT domain_lock_id_check CHECK (id = 'procurement')
    )""",
    "INSERT INTO {s}.domain_lock VALUES ('procurement')",
    """CREATE TABLE {s}.action_log (
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        request_id text NOT NULL UNIQUE,
        pattern_id text NOT NULL,
        action_type text NOT NULL,
        actor_id text NOT NULL REFERENCES {s}.actor,
        inputs jsonb NOT NULL,
        result text NOT NULL CHECK (result IN ('APPLIED','REJECTED')),
        reasons jsonb NOT NULL,
        pre_state_hash text NOT NULL,
        post_state_hash text NOT NULL,
        spec_hash text NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(),
        CHECK ((result = 'APPLIED') = (reasons = '[]'::jsonb)),
        CHECK (result = 'APPLIED' OR pre_state_hash = post_state_hash)
    )""",
    """CREATE TABLE {s}.ontology_artifact (
        path text PRIMARY KEY,
        content text NOT NULL,
        sha256 text NOT NULL,
        spec_hash text NOT NULL
    )""",
)


def upgrade() -> None:
    op.execute(f"CREATE SCHEMA {SCHEMA}")
    for statement in STATEMENTS:
        op.execute(statement.replace("{s}", SCHEMA))


def downgrade() -> None:
    op.execute(f"DROP SCHEMA {SCHEMA} CASCADE")
