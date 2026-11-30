"""Grok Build 1.0.92 candidate adapter, synthetic fixtures only."""
from dataclasses import dataclass, field
from .cli_transport import CliInvocation, FixtureCliTransport
from .fixture_adapters import validate_payload, fixture_advice
from .providers import ProviderMetadata, ProviderResponse


@dataclass(frozen=True)
class GrokFixtureAdapter:
    transport: FixtureCliTransport
    metadata: ProviderMetadata = field(default_factory=lambda: ProviderMetadata("grok"), init=False)

    def __post_init__(self):
        if type(self.transport) is not FixtureCliTransport or self.transport.provider_id != "grok":
            raise ValueError("Grok fixture transport required.")

    def plan(self, payload: bytes) -> CliInvocation:
        validate_payload(payload)
        # Inert only; the relative file is never materialized.
        return CliInvocation("grok", "grok", (
            "--prompt-file", "approved-payload.json", "--output-format", "json",
            "--max-turns", "1", "--no-memory", "--no-subagents", "--no-plan",
            "--disable-web-search",
        ), payload)

    def advise(self, payload: bytes) -> ProviderResponse:
        return fixture_advice(self.transport, self.plan(payload))
