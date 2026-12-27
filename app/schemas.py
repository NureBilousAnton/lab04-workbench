from typing import Literal

from pydantic import BaseModel, Field

Severity = Literal["critical", "major", "minor"]


class Finding(BaseModel):
    line: int = Field(description="Number of the line with the problem, as shown in the listing")
    code: str = Field(description="The code of that line, copied exactly, without the number")
    severity: Severity = Field(
        description="critical: vulnerability, crash or data loss; major: wrong behaviour; "
        "minor: style and readability"
    )
    problem: str = Field(description="What is wrong and what it leads to, 1-2 sentences")
    suggestion: str = Field(description="How to fix it, 1 sentence")
    rule: str = Field(
        description="Source of the project rule the line breaks, exactly as in the source "
        "attribute without brackets, e.g. Note#Heading. Empty if no given rule is broken"
    )


class Review(BaseModel):
    findings: list[Finding] = Field(description="At most 5 findings, empty if there are none")


class LeadReport(BaseModel):
    kept: list[str] = Field(description="Ids of the findings to publish, most important first")
    verdict: Literal["APPROVE", "REQUEST_CHANGES"]
    summary: str = Field(description="2-3 sentences for the author of the code")


class Critique(BaseModel):
    decision: Literal["ACCEPT", "REVISE"]
    comments: list[str] = Field(description="At most 3 specific changes of the report")
