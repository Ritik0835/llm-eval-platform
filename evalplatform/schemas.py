from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field, model_validator

Category = Literal[
    "answerable", "unanswerable", "multi-fact", "citation-required", "adversarial"
]
Difficulty = Literal["easy", "medium", "hard"]
Behavior = Literal["answer", "refuse"]


class RequiredFact(BaseModel):
    fact: str = Field(min_length=1)
    aliases: list[str] = Field(default_factory=list)


class Case(BaseModel):
    id: str = Field(min_length=1)
    category: Category
    question: str = Field(min_length=1)
    required_facts: list[RequiredFact] = Field(default_factory=list)
    forbidden_claims: list[str] = Field(default_factory=list)
    expected_behavior: Behavior
    gold_sections: list[str] = Field(default_factory=list)
    difficulty: Difficulty
    notes: str = Field(min_length=1)

    @model_validator(mode="after")
    def check_consistency(self):
        if self.category == "unanswerable" and self.expected_behavior != "refuse":
            raise ValueError("unanswerable cases must expect refuse")
        if self.category in ("answerable", "multi-fact", "citation-required"):
            if self.expected_behavior != "answer":
                raise ValueError(f"{self.category} cases must expect answer")
        if self.expected_behavior == "answer" and not self.required_facts:
            raise ValueError("answer cases need at least one required fact")
        return self


class TargetConfig(BaseModel):
    model: str
    chunk_size: int | None = None
    top_k: int | None = None
    prompt_version: str
    rerank: bool


class RunRecord(BaseModel):
    run_id: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    suite_version: str
    suite_hash: str
    target_config: TargetConfig
    case_id: str
    repeat_index: int = Field(ge=0)
    raw_output: str = ""
    error: str | None = None
    latency_ms: float | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    rule_scores: dict[str, bool] = Field(default_factory=dict)
    judge_scores: dict[str, str] = Field(default_factory=dict)
    judge_model: str | None = None
    rubric_version: str | None = None
    attempt: int = 1
    result: "TargetResult | None" = None


class CategoryResult(BaseModel):
    category: Category
    pass_rate: float = Field(ge=0, le=1)
    noise_band: float | None = None
    n_cases: int


class Report(BaseModel):
    run_id: str
    suite_version: str
    suite_hash: str
    categories: list[CategoryResult]
    regressions: list[str] = Field(default_factory=list)
    total_cost_tokens: int | None = None
    mean_latency_ms: float | None = None
    judge_agreement: float | None = None
    judge_kappa: float | None = None


class Citation(BaseModel):
    chunk_id: str
    source_path: str
    heading_path: str


class TargetResult(BaseModel):
    ok: bool
    http_status: int | None = None
    answer: str = ""
    refused: bool | None = None
    refusal_source: str | None = None
    citations: list[Citation] = Field(default_factory=list)
    citations_failed: bool | None = None
    top_score: float | None = None
    server_latency_ms: float | None = None
    client_latency_ms: float
    error: str | None = None
RunRecord.model_rebuild()
