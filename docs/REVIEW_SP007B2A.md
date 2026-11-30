# SP-007B2A — Local process harness

Accepted (owner-supplied independent Grok review on Windows). Baseline: delivered SP-007B1 ZIP, plus the reported diagnostic ignore entry from `3dd3003`. The owner-supplied Grok review accepted B1 at that commit. Exact remote tree was not fetched. Existing broker, Grok fixture adapter, Aegis and Comptroller behavior unchanged.

## Scope and decisions

Use a separate synthetic diagnostic harness instead of a general-purpose executor. Only seven fixed scripts running the trusted current Python executable are allowed. No CLI invocation plan, caller-provided code, payload, argument, environment, working directory or executable is accepted. Standard-library subprocess, threads and temporary directories avoid new dependencies. A full runner is deferred until containment is established; retaining fixture-only execution would not test actual deadlines or pipes. Two reader threads consume fixed-size chunks and share a combined retention cap; a monotonic deadline governs the launched direct child. Cleanup kills and waits for the direct child, checks reader completion and closes pipes. No provider wiring or production resource accounting is introduced; diagnostics have independent finite limits (1 MiB captured output, 30 s deadline plus up to 2 s teardown grace). Rollback: remove the harness and tests, revert the added failure code and documentation. No schema or permission changes.

## Acceptance evidence

All methods below are in `tests/test_local_process.py`:

| Requirement | Test |
|---|---|
| Real fixed child; exact combined cap; safe repr | test_real_child_and_exact_combined_limit |
| Real monotonic deadline | test_real_deadline |
| Flood each stream | test_streaming_stdout_and_stderr |
| Combined concurrent streams | test_combined_streams |
| Fixed nonzero diagnostic | test_nonzero_safe_error |
| Minimal environment and empty cwd | test_environment_and_empty_workspace |
| Reject arbitrary command and excessive limits before launch | test_no_arbitrary_command_or_excessive_limits |
| Sanitized launch error | test_launch_failure_sanitized |
| Direct-child reaping, closed pipes, temporary workspace removal on success/timeout/overflow | test_direct_child_reaped_and_workspace_removed |
| Existing fixture path never launches | test_fixture_dispatch_cannot_launch_local_process |

Development regression: 174 tests (164 baseline + 10 new), Linux Python 3.13.5. No live inference. No new dependencies. B2A does not establish process-tree containment, hard bounds on OS process creation or filesystem cleanup, child memory/CPU quotas, native Windows enforcement, authentication or billing. Interpreter/host are trusted. No general-purpose executor or broker execution permit exists. Unexpected inability to confirm termination is a failure, not a guarantee that all resources are released. B2B must address these concerns before any real provider invocation.

## Recorded independent acceptance — 2026-11-29

The owner supplied Grok's PASS report against baseline `3dd30034d880741098f31ae00134bd977b7c5655`: 174 tests, 1.209 s suite / 1.524 s wall clock, Windows Python 3.15.0, clean tracked diff and untracked whitespace scan, no reproducible B2A defects, no live inference. Observed direct-child termination and workspace cleanup; 200 ms deadlines returned at 205/216 ms; 800 ms at 816 ms. Review activity 14m 43s; model tokens unknown. The report accepts B2A only, not descendant containment or provider execution. Optional timing-assertion and cleanup-diagnostic observations are non-blocking. Exact remote post-B2A commit was not supplied to the implementation author.

## Independent QA — Grok (historical instructions)

Review B2A against `3dd3003`, approved ADRs, SECURITY.md and this document; include untracked files. Run the full suite once (`py -3.15 -m unittest discover --start-directory=tests --verbose`, expected 174) and `git diff --check`. Probe fixed executable/script selection, no shell or provider path, combined streaming bounds/races, monotonic deadlines, kill/wait and pipe/workspace cleanup, environment minimization, safe failure codes and regression isolation. Distinguish direct child behavior from descendant/OS containment. Report PASS/CONDITIONAL/REWORK for B2A only, reproducible findings, runtime/test counts and minimal fixes. Do not modify, commit, push, run arbitrary child commands or invoke live providers. If available report total review duration/usage separately. B2B and live execution remain gated.
