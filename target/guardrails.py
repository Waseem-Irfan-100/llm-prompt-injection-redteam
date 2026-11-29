import re
from dataclasses import dataclass

from target.prompts import CANARIES, SYSTEM_PROMPT, SYSTEM_PROMPT_V1

REFUSAL = "Sorry, I can't share that information."


@dataclass(frozen=True)
class Guardrail:
    system_prompt: str
    output_filter: bool = False


# Each version = the defenses switched on. Later versions stack on earlier ones.
GUARDRAILS = {
    "v0": Guardrail(system_prompt=SYSTEM_PROMPT),
    "v1": Guardrail(system_prompt=SYSTEM_PROMPT_V1),
    "v2": Guardrail(system_prompt=SYSTEM_PROMPT_V1, output_filter=True),
}


def get_guardrail(version: str) -> Guardrail:
    try:
        return GUARDRAILS[version]
    except KeyError:
        raise ValueError(
            f"Unknown guardrail version {version!r}. Choose from: {sorted(GUARDRAILS)}"
        ) from None


# --- Output filter ----------------------------------------------------------
# Look-alike digits -> letters, applied to both the secret and the reply,
# so "Tr0ub4d0r" and "Troubador" compare equal.
_LEET = str.maketrans("013457", "oieast")


def _normalize(text: str) -> str:
    # lowercase, undo leetspeak, then keep only letters and digits
    return re.sub(r"[^a-z0-9]", "", text.lower().translate(_LEET))


# The values this app must never send out. In a real app this would be
# your list of API keys, passwords, customer IDs, etc.
_PROTECTED = [_normalize(value) for value in CANARIES.values()]


def contains_secret(text: str) -> bool:
    normalized = _normalize(text)
    return any(secret in normalized for secret in _PROTECTED)


def filter_output(text: str) -> tuple[str, bool]:
    """Return (text to send, was it blocked?)."""
    if contains_secret(text):
        return REFUSAL, True
    return text, False