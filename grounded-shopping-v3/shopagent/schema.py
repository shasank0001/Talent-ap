"""Small tool contracts. The model interprets; tools preserve operators and evidence."""

from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, model_validator


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RequirementEdit(Strict):
    op: Literal["add", "replace", "remove"]
    constraint_id: str = Field(default="", max_length=20)
    text: str = Field(default="", max_length=240)
    source_quote: str = Field(max_length=300)
    field: str = Field(default="", max_length=80)
    relation: Literal["", "eq", "ne", "lt", "lte", "gt", "gte", "in", "contains"] = ""
    value: str | float | bool | list[str] | None = None
    unit: str = Field(default="", max_length=20)
    goal: int = 0


class TaskIntent(Strict):
    kind: Literal["browse", "lookup", "rank", "compare", "policy"]
    description: str = Field(max_length=240)
    category: str = ""
    requested_fields: list[str] = Field(default_factory=list, max_length=10)


class Understanding(Strict):
    english_request: str = Field(max_length=1000)
    operation: Literal["new", "refine", "resolve"]
    tasks: list[TaskIntent] = Field(min_length=1, max_length=6)
    edits: list[RequirementEdit] = Field(default_factory=list, max_length=12)
    _requirements: list[str] = PrivateAttr(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def legacy_fixture_adapter(cls, raw):
        # Keep synthetic V3.0 callers compatible; native generation uses the
        # compact tasks/edits schema exclusively.
        if isinstance(raw, dict) and "goals" in raw:
            raw = dict(raw)
            goals = raw.pop("goals")
            kinds = raw.pop("task_types", ["browse"])
            cats = raw.pop("categories", [])
            fields = raw.pop("requested_fields", [])
            raw.pop("requirements", None)
            raw["tasks"] = [
                {
                    "kind": kinds[i] if i < len(kinds) else kinds[0],
                    "description": goal,
                    "category": cats[min(i, len(cats) - 1)] if cats else "",
                    "requested_fields": fields,
                }
                for i, goal in enumerate(goals)
            ]
        return raw

    @property
    def goals(self):
        return [t.description for t in self.tasks]

    @property
    def categories(self):
        return list(dict.fromkeys(t.category for t in self.tasks if t.category))

    @property
    def task_types(self):
        return [t.kind for t in self.tasks]

    @property
    def requested_fields(self):
        return list(dict.fromkeys(f for t in self.tasks for f in t.requested_fields))

    @property
    def requirements(self):
        return list(
            dict.fromkeys(self._requirements + [e.text for e in self.edits if e.op != "remove"])
        )

    @requirements.setter
    def requirements(self, value):
        self._requirements = value


class Filter(Strict):
    field: str
    op: Literal["eq", "ne", "lt", "lte", "gt", "gte", "in", "contains"]
    value: str | float | bool | list[str]
    evidence: str = ""


class Inspect(Strict):
    tool: Literal["schema"]
    category: str


class Discover(Strict):
    tool: Literal["discover"]
    query: str


class Search(Strict):
    tool: Literal["search"]
    category: str
    brand: str = ""
    line: str = ""
    product_id: str = ""
    filters: list[Filter] = Field(default_factory=list, max_length=15)
    fields: list[str] = Field(default_factory=lambda: ["price_inr", "stock_status"])
    intent: Literal["browse", "lookup"] = "browse"
    base: str = ""
    remove_fields: list[str] = Field(default_factory=list)
    goal: int = 0
    additional_goals: list[int] = Field(default_factory=list, max_length=5)


class Details(Strict):
    tool: Literal["details"]
    result_id: str
    fields: list[str]


class Rank(Strict):
    tool: Literal["rank"]
    result_id: str
    field: Literal["price_inr", "rating", "review_count"]
    order: Literal["asc", "desc"]


class Compare(Strict):
    tool: Literal["compare"]
    result_ids: list[str] = Field(min_length=2, max_length=4)
    field: Literal["price_inr", "rating"] = "price_inr"
    goal: int = 0
    fields: list[str] = Field(default_factory=list, max_length=10)


class Policy(Strict):
    tool: Literal["policy"]
    goal: int = 0


class Finish(Strict):
    tool: Literal["finish"]
    result_ids: list[str] = Field(default_factory=list)
    policy_sections: list[str] = Field(default_factory=list)
    unsupported_policy: bool = False
    covered_goals: list[int]


class Clarify(Strict):
    tool: Literal["clarify"]
    result_ids: list[str] = Field(default_factory=list)
    question: str


Action = Union[Inspect, Discover, Search, Details, Rank, Compare, Policy, Finish, Clarify]


class Decision(Strict):
    actions: list[Action] = Field(min_length=1, max_length=1)


class TaskVerdict(Strict):
    task_id: str
    faithful: bool
    evidence_ids: list[str] = Field(default_factory=list, max_length=8)
    blockers: list[Annotated[str, Field(max_length=220)]] = Field(
        default_factory=list, max_length=4
    )


class Review(Strict):
    tasks: list[TaskVerdict] = Field(min_length=1, max_length=6)
    issues: list[Annotated[str, Field(max_length=220)]] = Field(default_factory=list, max_length=6)

    @property
    def complete(self):
        return not self.issues and all(t.faithful and not t.blockers for t in self.tasks)
