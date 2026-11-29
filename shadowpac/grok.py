"""Grok Build 1.0.92 candidate adapter, synthetic fixtures only.

The response envelope is ShadowPAC's proposed normalized fixture contract,
NOT a verified Grok wire format. No live Grok invocation exists here.
"""
from dataclasses import dataclass, field
import json

from .aegis import _canonical_payload_bytes
from .cli_transport import CliInvocation, FixtureCliTransport
from .providers import ProviderMetadata, ProviderResponse, ProviderUsage


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key.")
        result[key] = value
    return result


def _invalid_constant(value):
    raise ValueError("Invalid JSON constant.")


def _decode(data):
    return json.loads(data.decode("utf-8"), object_pairs_hook=_unique_pairs,
                      parse_constant=_invalid_constant)


@dataclass(frozen=True)
class GrokFixtureAdapter:
    transport: FixtureCliTransport
    metadata: ProviderMetadata = field(default_factory=lambda: ProviderMetadata("grok"), init=False)

    def __post_init__(self):
        if type(self.transport) is not FixtureCliTransport or self.transport.provider_id != "grok":
            raise ValueError("Grok fixture transport required.")

    def plan(self, payload: bytes) -> CliInvocation:
        # No caller-selected executable, switches, paths, or shell interpolation.
        # The relative prompt-file name is an inert placeholder; no file is created.
        try:
            if type(payload) is not bytes:
                raise ValueError
            decoded = _decode(payload)
            if (type(decoded) is not dict or not decoded
                    or any(type(value) is not str for value in decoded.values())
                    or _canonical_payload_bytes(decoded) != payload):
                raise ValueError
        except (ValueError, UnicodeError, RecursionError):
            raise ValueError("Invalid canonical disclosure payload.") from None
        return CliInvocation("grok", "grok", (
            "--prompt-file", "approved-payload.json", "--output-format", "json",
            "--max-turns", "1", "--no-memory", "--no-subagents", "--no-plan",
            "--disable-web-search",
        ), payload)

    def advise(self, payload: bytes) -> ProviderResponse:
        raw = self.transport.run(self.plan(payload))
        try:
            result = _decode(raw)
            # Strict fixture envelope: no authority, cost or execution metadata.
            if type(result) is not dict or set(result) != {"text", "usage"}:
                raise ValueError
            usage = result["usage"]
            if type(usage) is not dict or set(usage) != {"input_tokens", "output_tokens"}:
                raise ValueError
            return ProviderResponse("grok", result["text"], ProviderUsage(
                usage["input_tokens"], usage["output_tokens"]))
        except (ValueError, TypeError, UnicodeError, RecursionError):
            raise ValueError("Invalid synthetic Grok response.") from None
