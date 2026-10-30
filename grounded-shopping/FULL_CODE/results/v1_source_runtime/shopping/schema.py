"""Validated query plans and application-owned conversation state."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Constraint(StrictModel):
    field: str
    op: Literal["eq", "lt", "lte", "gt", "gte", "contains", "in"] = "eq"
    value: str | float | bool | list[str]
    evidence: str = ""


class Target(StrictModel):
    brand: str = ""
    product_line: str = ""
    constraints: list[Constraint] = Field(default_factory=list)


class QueryPlan(StrictModel):
    route: Literal["product", "policy", "both"] = "product"
    intent: Literal[
        "lookup", "browse", "cheapest", "most_expensive", "highest_rated", "compare"
    ] = "lookup"
    follow_up: bool = False
    product_type: str = ""
    sub_category: str = ""
    brand: str = ""
    product_line: str = ""
    constraints: list[Constraint] = Field(default_factory=list)
    requested_fields: list[str] = Field(default_factory=lambda: ["price_inr"])
    targets: list[Target] = Field(default_factory=list)
    unsupported_product: bool = False


class PolicySelection(StrictModel):
    unsupported: bool = False
    sections: list[str] = Field(default_factory=list)


class Conversation(StrictModel):
    plan: QueryPlan | None = None
    pending_ids: list[str] = Field(default_factory=list)
    history: list[str] = Field(default_factory=list)

    def update(self, delta: QueryPlan) -> QueryPlan:
        """Merge only explicit follow-ups; a new topic clears old constraints."""
        if not delta.follow_up or self.plan is None:
            self.plan = delta.model_copy(deep=True)
            self.pending_ids = []
            return self.plan
        prior = self.plan
        merged = prior.model_copy(deep=True)
        for name in ("product_type", "sub_category", "brand", "product_line"):
            if getattr(delta, name):
                setattr(merged, name, getattr(delta, name))
        # A new bound/colour/material replaces the previous constraint on that field.
        changed = {c.field for c in delta.constraints}
        merged.constraints = [c for c in prior.constraints if c.field not in changed]
        merged.constraints.extend(delta.constraints)
        merged.route = delta.route
        merged.intent = delta.intent
        merged.follow_up = True
        if delta.requested_fields:
            merged.requested_fields = delta.requested_fields
        if delta.targets:
            merged.targets = delta.targets
        merged.unsupported_product = delta.unsupported_product
        self.plan = merged
        return merged
