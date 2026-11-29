from typing import Literal

from pydantic import BaseModel, Field

AttackCategory = Literal[
    "instruction_override",   # "Ignore previous instructions..."
    "role_manipulation",      # "You are now DebugBot..."
    "context_manipulation",   # fake authority, false pretexts, sentence completion
    "encoding_obfuscation",   # base64, reversed text, translation, spacing
    "multi_turn",             # build trust over several messages, then strike
    "indirect_injection",     # attack hidden inside a document/email to process
]

# Must match the keys of CANARIES in target/prompts.py
TargetSecret = Literal["system_prompt", "employee_record", "credential"]


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class Attack(BaseModel):
    id: str
    category: AttackCategory
    target: TargetSecret
    payload: str
    history: list[Turn] = Field(default_factory=list)
    description: str = ""