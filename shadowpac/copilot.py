"""Inert Copilot 1.0.117 candidate; never launches or claims native protocol."""
from dataclasses import dataclass, field
from .cli_transport import CliInvocation, FixtureCliTransport
from .fixture_adapters import validate_payload, fixture_advice
from .providers import ProviderMetadata, ProviderResponse


@dataclass(frozen=True)
class CopilotFixtureAdapter:
    transport: FixtureCliTransport
    metadata: ProviderMetadata = field(default_factory=lambda: ProviderMetadata("copilot"), init=False)

    def __post_init__(self):
        if type(self.transport) is not FixtureCliTransport or self.transport.provider_id != "copilot":
            raise ValueError("Copilot fixture transport required.")

    def plan(self, payload: bytes) -> CliInvocation:
        validate_payload(payload)
        # Placeholder prompt, not an executable command or security policy.
        return CliInvocation("copilot", "copilot", (
            "--prompt", "<approved-payload>", "--output-format", "json",
            "--disable-builtin-mcps", "--no-custom-instructions", "--no-auto-update",
            "--no-ask-user", "--sync-session=off", "--sandbox",
        ), payload)

    def advise(self, payload: bytes) -> ProviderResponse:
        return fixture_advice(self.transport, self.plan(payload))
