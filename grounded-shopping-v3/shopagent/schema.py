"""Small tool contracts. The model interprets; tools preserve operators and evidence."""

from typing import Literal, Union

from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Understanding(Strict):
    english_request: str
    operation: Literal["new", "refine", "resolve"]
    goals: list[str] = Field(min_length=1, max_length=6)
    requirements: list[str] = Field(default_factory=list, max_length=15)
    categories: list[str] = Field(default_factory=list, max_length=3)
    task_types: list[Literal["browse", "lookup", "rank", "compare", "policy"]] = Field(
        default_factory=lambda: ["browse"], max_length=6
    )


class Filter(Strict):
    field: str
    op: Literal["eq", "ne", "lt", "lte", "gt", "gte", "in", "contains"]
    value: str | float | bool | list[str]
    evidence: str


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


class Review(Strict):
    complete: bool
    issues: list[str] = Field(default_factory=list, max_length=6)
