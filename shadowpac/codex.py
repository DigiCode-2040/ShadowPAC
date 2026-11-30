"""Inert Codex 0.172.0 candidate; never launches or claims native protocol."""
from dataclasses import dataclass, field
from .cli_transport import CliInvocation, FixtureCliTransport
from .fixture_adapters import validate_payload, fixture_advice
from .providers import ProviderMetadata, ProviderResponse


@dataclass(frozen=True)
class CodexFixtureAdapter:
    transport: FixtureCliTransport
    metadata: ProviderMetadata = field(default_factory=lambda: ProviderMetadata("codex"), init=False)

    def __post_init__(self):
        if type(self.transport) is not FixtureCliTransport or self.transport.provider_id != "codex":
            raise ValueError("Codex fixture transport required.")

    def plan(self, payload: bytes) -> CliInvocation:
        validate_payload(payload)
        return CliInvocation("codex", "codex", (
            "exec", "--ephemeral", "--ignore-user-config", "--sandbox", "read-only",
            "--skip-git-repo-check", "--json", "-",
        ), payload)

    def advise(self, payload: bytes) -> ProviderResponse:
        return fixture_advice(self.transport, self.plan(payload))
