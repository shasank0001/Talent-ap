"""Validated query plans and application-owned conversation state."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Constraint(StrictModel):
    field: str
    op: Literal["eq", "ne", "lt", "lte", "gt", "gte", "contains", "in", "not_in"] = "eq"
    value: str | float | bool | list[str]
    evidence: str = ""


class Mention(StrictModel):
    text: str = Field(default="", max_length=100)
    evidence: str = Field(default="", max_length=160)


class FieldRequest(StrictModel):
    field: str
    evidence: str = Field(default="", max_length=160)


class ParsedTarget(StrictModel):
    brand: Mention = Field(default_factory=Mention)
    product_line: Mention = Field(default_factory=Mention)
    constraints: list[Constraint] = Field(default_factory=list, max_length=12)


class Extraction(StrictModel):
    """Current-turn edits only. The model never rewrites the stored search plan."""

    operation: Literal["new_search", "refine_search", "resolve_variant"] = "new_search"
    route: Literal["product", "policy", "both"] = "product"
    intent: Literal[
        "lookup", "browse", "cheapest", "most_expensive", "highest_rated", "compare"
    ] = "lookup"
    sub_category: str = ""
    product_type: str = Field(default="", max_length=100)
    brand: Mention = Field(default_factory=Mention)
    product_line: Mention = Field(default_factory=Mention)
    constraints: list[Constraint] = Field(default_factory=list, max_length=12)
    remove_constraints: list[FieldRequest] = Field(default_factory=list, max_length=8)
    requested_fields: list[FieldRequest] = Field(default_factory=list, max_length=8)
    targets: list[ParsedTarget] = Field(default_factory=list, max_length=3)
    unsupported_product: bool = False
    not_sold_class: Literal[
        "none",
        "phones",
        "laptops",
        "televisions",
        "large_appliances",
        "groceries",
        "medicines",
        "jewellery",
        "vehicles",
        "other_not_sold",
    ] = "none"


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
    operation: Literal["new_search", "refine_search", "resolve_variant"] | None = None
    remove_constraints: list[str] = Field(default_factory=list)


class Adjustment(StrictModel):
    """A requirement the shopper added or dropped by tapping an option, applied exactly."""

    kind: Literal["refine", "relax"]
    field: str = Field(pattern=r"^[a-z_]{1,40}$")
    op: Literal["eq", "lt", "lte", "gte", "in"] = "eq"
    value: str | float | bool | None = None


class PolicySelection(StrictModel):
    unsupported: bool = False
    sections: list[str] = Field(default_factory=list)


class Conversation(StrictModel):
    plan: QueryPlan | None = None
    pending_ids: list[str] = Field(default_factory=list)
    # Index of the comparison target awaiting a variant choice, if any.
    pending_target: int | None = None
    history: list[str] = Field(default_factory=list)

    def update(self, delta: QueryPlan) -> QueryPlan:
        """Merge only explicit follow-ups; a new topic clears old constraints."""
        is_refinement = (
            delta.operation in {"refine_search", "resolve_variant"}
            if delta.operation
            else delta.follow_up
        )
        if not is_refinement or self.plan is None:
            self.plan = delta.model_copy(deep=True)
            self.pending_ids = []
            self.pending_target = None
            return self.plan
        prior = self.plan
        merged = prior.model_copy(deep=True)
        for name in ("product_type", "sub_category", "brand", "product_line"):
            if getattr(delta, name):
                setattr(merged, name, getattr(delta, name))
        # A new bound/colour/material replaces the previous constraint on that field.
        changed = {c.field for c in delta.constraints} | set(delta.remove_constraints)
        merged.constraints = [c for c in prior.constraints if c.field not in changed]
        merged.constraints.extend(delta.constraints)
        merged.route = delta.route
        merged.intent = delta.intent
        merged.follow_up = True
        merged.operation = delta.operation
        merged.remove_constraints = []
        if delta.requested_fields:
            merged.requested_fields = delta.requested_fields
        if delta.targets:
            merged.targets = delta.targets
        merged.unsupported_product = delta.unsupported_product
        self.plan = merged
        return merged
