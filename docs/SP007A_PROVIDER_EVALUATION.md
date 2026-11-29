# SP-007A — Provider evaluation (2026-11-29)

Status: public documentation research complete; local readiness unverified. Baseline: SP-005/006 delivery, accepted on owner-supplied independent QA (153 tests). No live requests or software installation authorized by this evaluation.

## Candidates and sources

- GrokBot is the user's primary operational preference. Grok Build is a distinct, documented Windows/headless CLI candidate, not an established direct GrokBot API. Verify account eligibility and billing before selecting it. https://docs.x.ai/build/overview ; https://docs.x.ai/build/cli/headless-scripting ; https://docs.x.ai/grok-bot/get-started ; https://docs.x.ai/x-subscription/extra-usage
- Copilot Free includes CLI access, limited included credits and automatic model selection. Programmatic mode is documented. Session limits are preview, soft, and have a minimum of 30 credits; not hard financial ceilings. https://docs.github.com/en/copilot/get-started/plans ; https://docs.github.com/en/copilot/how-tos/copilot-cli/automate-copilot-cli/run-cli-programmatically ; https://docs.github.com/en/copilot/how-tos/copilot-cli/use-copilot-cli/set-session-limit
- ChatGPT Plus includes Codex usage subject to shared allowances. Codex exec is a supported noninteractive candidate, not identical to ChatGPT chat or its project memory. https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan ; https://help.openai.com/en/articles/20001625-understanding-chatgpt-and-codex-usage-limits ; https://developers.openai.com/blog/codex-as-a-platform
- Copilot sandbox scope is not equivalent to enclosing the CLI itself. https://docs.github.com/en/copilot/concepts/security-governance-and-network-settings/understanding-local-sandboxing

## Decision recommendation

Evaluate one shared bounded CLI transport with thin adapters, starting with Grok Build if included entitlement is verified. Alternative: manual delegation (no added dependency, slower); direct paid APIs (cleaner inference boundary, incompatible with current zero-additional-spend preference unless free entitlement independently verified). No provider is runtime-enabled. No new dependencies in this package. Native Windows process-tree containment and filesystem/network isolation must be demonstrated, not inferred from cwd or model instructions. Existing ProviderMetadata/ProviderResponse contracts explicitly reject non-synthetic output; do not remove this guard before a separate live authorization design is accepted.

## Local readiness evidence (owner)

Check installed CLI versions and account plan/remaining included usage. Do not share tokens, credentials, account identifiers or raw config. Verify provider billing settings: auto top-up disabled, no paid credits/overage route enabled for these jobs; if a zero-additional-cost boundary cannot be established, keep the adapter disabled. Confirm local sandbox capabilities and exact installed-version flags. No actual inference is required for this check. Provider-side data handling and retention remain to be assessed before any real disclosure.

## Proposed SP-007B acceptance

Offline fake executable/transport fixtures first; fixed executable/argument construction (no shell interpolation), bounded stdout/stderr and process tree lifetime; explicit fresh session, sanitized environment and task workspace, disabled tool/MCP/extension access where supported. Aegis evaluates exact task data for each destination, Comptroller reserves before dispatch, preserve unknown usage and conservative failure accounting. CLI harness may generate additional context/network traffic; canonical input alone does not establish exact wire content. No real subprocess provider execution until isolation, entitlement, and separate human authorization gates pass. Test malformed output, output cap, timeout, child termination, nonzero exit, unknown usage, denied dispatch, and unchanged mock regressions. No fallback implementation in B.

## Proposed fallback rules

Outer routing layer, not implicit broker retry. At most one eligible operational fallback (Grok to Copilot). Fresh destination-specific Aegis check and reservation, same cumulative session budget, account for prior attempt, no fallback on policy/resource denial, ambiguous side effects, invalid response or security failure. Initially only explicitly classified quota/unavailability before work starts; timeout fallback only after confirmed termination and safe disposition. No strategic fallback by default. Independent reviewer cannot be the implementing provider; same underlying model may weaken diversity. No automatic spending, credential switching, API-key fallback, or permission escalation. Queue when unavailable. Rollback: disable adapter/router configuration; retain offline broker and tests.

## Next gate

Local readiness report, approved adapter/containment design and offline implementation review. Synthetic live tests require separately scoped owner authorization; D-006 remains unchanged until then. Track success, latency, included usage, incremental cost, review/correction time and failure rates; do not assume relative token efficiency.

## Owner-supplied local evidence (2026-11-29)

Windows with Python 3.15.0 via `py -3.15`; default `python` resolved to 3.9.6. Baseline tests: owner reports 153 passed in 0.701 seconds. Installed version/help reports: Grok Build 1.0.92 (b06756fd6256), Copilot CLI 1.0.117, Codex CLI 0.172.0. Grok help advertises prompt-file, JSON output, max-turns, no-memory, no-subagents, no-plan, disable-web-search, tools/deny and sandbox profiles; exact sandbox semantics and raw response format not established. Copilot help advertises JSONL, usage-output-file, max-ai-credits, available/excluded tools, sandbox, MCP restrictions, no-auto-update and sync-session controls. Codex exec advertises stdin prompt, ephemeral, ignore-user-config, read-only sandbox, JSON events and output schema. Help output establishes advertised capabilities only. No authentication, billing, effective isolation or inference was verified.

B1 uses the inert Grok request plan and normalized fixtures only. B2 must demonstrate real local synthetic-process containment and bounded output before any provider launcher is considered.
