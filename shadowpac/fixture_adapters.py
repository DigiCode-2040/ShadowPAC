"""Shared normalized *synthetic* CLI protocol, not provider wire formats."""
import json
from .aegis import _canonical_payload_bytes
from .cli_transport import CliFailure, CliTransportError
from .providers import ProviderFailure, ProviderUnavailable, ProviderResponse, ProviderUsage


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


def validate_payload(payload):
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


def fixture_advice(transport, invocation):
    try:
        raw = transport.run(invocation)
    except CliTransportError as error:
        # Only explicit, trusted synthetic availability states permit routing.
        eligible = {CliFailure.TIMEOUT: ProviderFailure.PROVIDER_TIMEOUT,
                    CliFailure.UNAVAILABLE: ProviderFailure.PROVIDER_UNAVAILABLE,
                    CliFailure.QUOTA_EXHAUSTED: ProviderFailure.QUOTA_EXHAUSTED}
        if error.reason in eligible:
            raise ProviderUnavailable(eligible[error.reason]) from None
        raise
    try:
        result = _decode(raw)
        if type(result) is not dict or set(result) != {"text", "usage"}:
            raise ValueError
        usage = result["usage"]
        if type(usage) is not dict or set(usage) != {"input_tokens", "output_tokens"}:
            raise ValueError
        return ProviderResponse(invocation.provider_id, result["text"], ProviderUsage(
            usage["input_tokens"], usage["output_tokens"]))
    except (ValueError, TypeError, UnicodeError, RecursionError):
        raise ValueError("Invalid synthetic CLI response.") from None
