"""Status-first, local terminal command center for the offline vertical slice.

No web server, shell dispatch, live model, credential lookup or scheduler.
Only synthetic data may be entered. An explicit Archive path is required.
"""
import argparse
from dataclasses import asdict
from datetime import date, datetime, timezone
import json
import sqlite3
import sys

from .aegis import ClassifiedDisclosureValue, TrustedDisclosureContext, TrustedLocalEgressPolicy
from .archive import Archive
from .cli_transport import CliFailure, CliLimits, FixtureCliTransport, FixtureExecution
from .codex import CodexFixtureAdapter
from .comptroller import Comptroller, ProviderAllowance, ResourceBudget
from .copilot import CopilotFixtureAdapter
from .delegation import TaskType
from .grok import GrokFixtureAdapter
from .lifecycle import Lifecycle
from .objectives import ObjectiveStatus, WorkType
from .providers import ProviderBroker
from .records import CostEstimate, Disposition, OutcomeStatus
from .routing import IntelligenceRouter, RoutingMode
from .royal_seal import RoyalSeal


_PLAN_ACTIONS = {'approve': Disposition.APPROVED, 'reject': Disposition.REJECTED,
                 'revise': Disposition.REVISION_REQUESTED, 'defer': Disposition.DEFERRED}
_STATUS_ACTIONS = {'activate': ObjectiveStatus.ACTIVE, 'resume': ObjectiveStatus.ACTIVE,
                   'pause': ObjectiveStatus.PAUSED, 'complete': ObjectiveStatus.COMPLETED,
                   'cancel': ObjectiveStatus.CANCELLED}


def _render(value):
    return json.dumps(value, ensure_ascii=True, indent=2, sort_keys=True, allow_nan=False)


def _fixture(text):
    return FixtureExecution(json.dumps({'text': text, 'usage': {'input_tokens': None,
                            'output_tokens': None}}, ensure_ascii=True).encode('utf-8'))


def fixture_session(grok_state='available'):
    """Explicit trusted demo budgets, not real subscription entitlements."""
    captures = {'available': _fixture('Synthetic operational fixture: compare evidence and alternatives.'),
                'unavailable': FixtureExecution(b'', availability_failure=CliFailure.UNAVAILABLE),
                'quota': FixtureExecution(b'', availability_failure=CliFailure.QUOTA_EXHAUSTED),
                'timeout': FixtureExecution(b'', timed_out=True)}
    if grok_state not in captures:
        raise ValueError('Unknown fixture scenario.')
    limits = CliLimits(8192, 1000)
    adapters = [GrokFixtureAdapter(FixtureCliTransport('grok', limits, captures[grok_state])),
                CopilotFixtureAdapter(FixtureCliTransport('copilot', limits, _fixture('Synthetic fallback operational fixture.'))),
                CodexFixtureAdapter(FixtureCliTransport('codex', limits, _fixture('Synthetic strategic/validation fixture; not independent factual QA.')))]
    zero = CostEstimate('0', 'USD', 'Offline fixture; no provider billing')
    allowance = ProviderAllowance(8192, 512, 512, zero)
    guard = Comptroller(ResourceBudget(24, 24*1024, 24*8192, 24*512, 24*512, zero, 60*10**9),
                        {a.metadata.provider_id: allowance for a in adapters})
    rules = {(p, task): {'topic': 'PUBLIC'} for p in ('grok', 'copilot')
             for task in ('research', 'drafting', 'analysis')}
    rules.update({('codex', task): {'topic': 'PUBLIC'} for task in ('analysis', 'validation')})
    policy = TrustedLocalEgressPolicy(rules, policy_revision='fixture-center-1', max_payload_bytes=1024)
    return IntelligenceRouter(ProviderBroker(policy, adapters, guard)), guard


def _context(topic):
    return TrustedDisclosureContext({'topic': ClassifiedDisclosureValue(topic, 'PUBLIC')})


def dossier(lifecycle, objective_id):
    objective = lifecycle.objective(objective_id)
    archive = lifecycle.archive
    tickets = archive.list_delegated_tickets(objective_id)
    proposals = archive.list_proposals(objective_id)
    return {'objective': objective.to_dict(), 'tickets': [t.to_dict() for t in tickets],
            'evidence': [e.to_dict() for e in lifecycle.evidence_for(objective_id)],
            'proposals': [{'proposal': p.to_dict(), 'decisions': [d.to_dict() for d in archive.list_decisions(p.proposal_id)]}
                          for p in proposals],
            'outcomes': [o.to_dict() for o in archive.list_outcomes(objective_id)]}


def status_snapshot(lifecycle, guard, *, today=None):
    """Compute status on demand; no invented percentages or background work."""
    if today is None:
        today = datetime.now(timezone.utc).date()
    objectives, approvals, events = [], [], []
    for objective in lifecycle.archive.list_objectives():
        data = dossier(lifecycle, objective.objective_id)
        outcomes = data['outcomes']
        anchor = max([objective.created_at.date()] + [datetime.fromisoformat(o['observed_at']).date() for o in outcomes])
        ongoing = objective.status in (ObjectiveStatus.ACTIVE, ObjectiveStatus.PAUSED)
        objectives.append({'id': objective.objective_id, 'title': objective.title,
            'type': objective.work_type.value, 'status': objective.status.value,
            'tickets': len(data['tickets']), 'evidence': len(data['evidence']),
            'proposals': len(data['proposals']), 'outcomes': len(outcomes),
            'review_due': bool(ongoing and objective.review_interval_days is not None and
                               (today-anchor).days >= objective.review_interval_days),
            'target_overdue': bool(ongoing and objective.target_date is not None and today > objective.target_date)})
        events.append((objective.created_at.isoformat(), 'objective_created', objective.objective_id))
        for ticket in data['tickets']:
            events.append((ticket['created_at'], 'ticket_created', ticket['ticket_id']))
        for item in data['evidence']:
            if item['provenance']['retrieved_at']:
                events.append((item['provenance']['retrieved_at'], 'synthetic_evidence', item['evidence_id']))
        for entry in data['proposals']:
            p = entry['proposal']
            decisions = entry['decisions']
            plans = [d for d in decisions if d['disposition'] in {v.value for v in _PLAN_ACTIONS.values()}]
            if objective.status is ObjectiveStatus.ACTIVE and (not plans or plans[-1]['disposition'] in ('DEFERRED', 'REVISION_REQUESTED')):
                approvals.append({'proposal_id': p['proposal_id'], 'title': p['title'],
                                  'latest_plan_disposition': plans[-1]['disposition'] if plans else None})
            events.append((p['created_at'], 'proposal_created', p['proposal_id']))
            for d in decisions:
                events.append((d['decided_at'], 'decision_' + d['disposition'].lower(), d['decision_id']))
        for outcome in outcomes:
            events.append((outcome['observed_at'], 'outcome_recorded', outcome['outcome_id']))
    objectives.sort(key=lambda o: (o['status'] != 'ACTIVE', o['title'], o['id']))
    return {'mode': 'OFFLINE SYNTHETIC ONLY', 'live_execution': 'DISABLED',
            'objectives': objectives, 'pending_plan_reviews': approvals,
            'council': {'work': 'grok -> copilot (eligible synthetic availability failures only)',
                        'think_validate': 'codex synthetic', 'governance': 'local deterministic'},
            'session_resources': asdict(guard.snapshot()),
            'recent_record_activity': [{'at': a, 'event': b, 'id': c} for a,b,c in sorted(events, reverse=True)[:12]],
            'monitoring': 'On-demand only; not scheduled. Resource counters reset with a new fixture session.'}


_HELP = '''Commands (synthetic data only; IDs appear in status/inspect):
  status | help | exit
  demo                         create synthetic initiative, ticket, evidence, proposal
  new task|project|initiative  create draft objective
  activate|pause|resume|complete|cancel OBJECTIVE_ID
  ticket OBJECTIVE_ID research|analysis|drafting|validation
  work TICKET_ID | think TICKET_ID | validate TICKET_ID IMPLEMENTATION_EVIDENCE_ID
  propose OBJECTIVE_ID
  inspect OBJECTIVE_ID
  decide PROPOSAL_ID approve|reject|revise|defer
  save PROPOSAL_ID             separate exact Markdown export approval
  outcome OBJECTIVE_ID success|partial_success|failure|inconclusive
No arbitrary commands or provider execution.'''


class CommandCenter:
    def __init__(self, lifecycle, router, guard, *, input_fn=input, output_stream=None):
        self.lifecycle, self.router, self.guard = lifecycle, router, guard
        self.seal = RoyalSeal(lifecycle)
        self.input = input_fn
        self.output = output_stream if output_stream is not None else sys.stdout

    def emit(self, value):
        print(_render(value), file=self.output)

    def prompt(self, text):
        return self.input(text)

    def _topic(self):
        topic = self.prompt('Synthetic public topic (no real private data): ')
        self.emit({'topic': topic})
        if self.prompt('Type PUBLIC to explicitly classify this synthetic topic: ') != 'PUBLIC':
            raise ValueError('Classification not confirmed.')
        return _context(topic)

    def _collect(self, ticket_id, mode, context, implementation=None):
        result = self.lifecycle.collect_advice(ticket_id, self.router, mode, ('topic',), context,
                                              implementation_evidence_id=implementation)
        self.emit({'attempts': [{'provider': a.provider_id, 'failure': a.failure.value if a.failure else None}
                               for a in result.routing.attempts],
                   'failure': result.routing.result.failure.value if result.routing.result.failure else None,
                   'evidence': result.evidence.to_dict() if result.evidence else None})
        return result.evidence

    def _approval(self, card):
        print(card.preview, file=self.output)
        print(f'Expires in {card.expires_in_seconds} seconds. Exact confirmation: {card.confirmation}', file=self.output)
        try:
            confirmation = self.prompt('Confirmation (blank cancels): ')
            if not confirmation:
                print('Declined; no action performed.', file=self.output)
                return
            result = self.seal.confirm(card.request_id, confirmation)
            self.emit({'recorded_decision': result.to_dict()} if hasattr(result, 'to_dict') else {'saved': str(result)})
        finally:
            self.seal.cancel()

    def _proposal(self, objective_id, title, summary, action, rationale, risks, ids, cost=None):
        proposal = self.lifecycle.propose(objective_id, title, summary, action, rationale,
            evidence_ids=ids, risks=risks, estimated_cost=cost)
        self.emit({'proposal': proposal.to_dict(), 'next': 'decide ' + proposal.proposal_id + ' approve|reject|revise|defer'})
        return proposal

    def _demo(self):
        objective = self.lifecycle.create('Synthetic Vanguard initiative', 'Practice governed research without external inference.',
            WorkType.INITIATIVE, constraints=('Offline fixtures only.',),
            success_criteria=('Review synthetic evidence and record a human decision.',), review_interval_days=7)
        self.lifecycle.transition(objective.objective_id, ObjectiveStatus.ACTIVE)
        self.emit({'objective_id': objective.objective_id, 'note': 'Synthetic initiative activated.'})
        ticket = self.lifecycle.ticket(objective.objective_id, TaskType.RESEARCH, 'Compare candidate patterns.', 'Synthetic evidence.')
        evidence = self._collect(ticket.ticket_id, RoutingMode.WORK, _context('Synthetic architecture improvement'))
        if evidence is None:
            print('No evidence; objective remains active for human review.', file=self.output)
            return
        strategy = self.lifecycle.ticket(objective.objective_id, TaskType.ANALYSIS, 'Evaluate trade-offs.', 'Synthetic strategic advice.')
        strategic = self._collect(strategy.ticket_id, RoutingMode.THINK, _context('Synthetic trade-off analysis'))
        validation = self.lifecycle.ticket(objective.objective_id, TaskType.VALIDATION, 'Review the worker result.', 'Synthetic review, not factual QA.')
        reviewed = self._collect(validation.ticket_id, RoutingMode.VALIDATE, _context('Synthetic review task'), evidence.evidence_id)
        ids = tuple(x.evidence_id for x in (evidence, strategic, reviewed) if x is not None)
        self._proposal(objective.objective_id, 'Review synthetic improvement evidence',
            'Practice the decision workflow.', 'Review recorded fixtures only; do not execute external actions.',
            'Demonstrate separation of operational, strategic and human decision roles.',
            ('All evidence is synthetic; no adoption recommendation.',), ids,
            CostEstimate('0', 'USD', 'Offline fixture'))

    def execute(self, command):
        parts = command.split()
        if not parts:
            return True
        op, args = parts[0].lower(), parts[1:]
        if op == 'exit' and not args:
            return False
        if op == 'status' and not args:
            self.emit(status_snapshot(self.lifecycle, self.guard))
        elif op == 'help' and not args:
            print(_HELP, file=self.output)
        elif op == 'demo' and not args:
            self._demo()
        elif op == 'new' and len(args) == 1:
            work_type = WorkType(args[0].upper())
            title = self.prompt('Synthetic title: ')
            description = self.prompt('Synthetic description: ')
            constraint = self.prompt('Constraint (blank for none): ')
            criterion = self.prompt('Success criterion (blank for none): ')
            target = self.prompt('Target date YYYY-MM-DD (optional): ')
            interval = self.prompt('Review interval days (required for initiative): ')
            objective = self.lifecycle.create(title, description, work_type,
                constraints=(constraint,) if constraint else (), success_criteria=(criterion,) if criterion else (),
                target_date=date.fromisoformat(target) if target else None,
                review_interval_days=int(interval) if interval else None)
            self.emit(objective.to_dict())
        elif op in _STATUS_ACTIONS and len(args) == 1:
            current = self.lifecycle.objective(args[0]).status
            if ((op == 'activate' and current is not ObjectiveStatus.DRAFT)
                    or (op == 'resume' and current is not ObjectiveStatus.PAUSED)):
                raise ValueError('Invalid current objective state.')
            self.emit(self.lifecycle.transition(args[0], _STATUS_ACTIONS[op]).to_dict())
        elif op == 'ticket' and len(args) == 2:
            ticket = self.lifecycle.ticket(args[0], TaskType(args[1].upper()),
                self.prompt('Synthetic instruction: '), self.prompt('Expected synthetic output: '))
            self.emit(ticket.to_dict())
        elif op in ('work', 'think', 'validate') and len(args) == (2 if op == 'validate' else 1):
            self._collect(args[0], RoutingMode(op), self._topic(), args[1] if op == 'validate' else None)
        elif op == 'inspect' and len(args) == 1:
            self.emit(dossier(self.lifecycle, args[0]))
        elif op == 'propose' and len(args) == 1:
            self.emit({'available_evidence': [e.to_dict() for e in self.lifecycle.evidence_for(args[0])]})
            ids = tuple(self.prompt('Supporting evidence IDs, separated by spaces: ').split())
            title = self.prompt('Proposal title: ')
            summary = self.prompt('Summary: ')
            action = self.prompt('Proposed action (advisory only): ')
            rationale = self.prompt('Rationale: ')
            risk = self.prompt('Risk: ')
            amount = self.prompt('Estimated USD cost (blank = unknown): ')
            self._proposal(args[0], title, summary, action, rationale, (risk,), ids,
                CostEstimate(amount, 'USD', 'Local synthetic estimate') if amount else None)
        elif op == 'decide' and len(args) == 2 and args[1] in _PLAN_ACTIONS:
            self._approval(self.seal.request_decision(args[0], _PLAN_ACTIONS[args[1]]))
        elif op == 'save' and len(args) == 1:
            raw_path = self.prompt('New Markdown destination: ')
            if raw_path:
                self._approval(self.seal.request_save(args[0], raw_path))
        elif op == 'outcome' and len(args) == 2:
            outcome = self.lifecycle.record_outcome(args[0], self.prompt('Synthetic observation: '),
                OutcomeStatus(args[1].upper()), proposal_id=self.prompt('Related proposal ID (optional): ') or None)
            self.emit(outcome.to_dict())
        else:
            print('Unsupported command. Type help.', file=self.output)
        return True

    def run(self):
        print('ShadowPAC Command Center — OFFLINE SYNTHETIC ONLY. Do not enter private data.', file=self.output)
        self.emit(status_snapshot(self.lifecycle, self.guard))
        print(_HELP, file=self.output)
        while True:
            try:
                if not self.execute(self.prompt('shadow> ')):
                    return 0
            except (EOFError, KeyboardInterrupt):
                self.seal.cancel()
                print('\nSession ended; pending approvals discarded.', file=self.output)
                return 0
            except (ValueError, OSError, sqlite3.Error, RuntimeError, OverflowError):
                self.seal.cancel()
                # Do not echo raw error details or path/content. Already-recorded
                # steps remain; no transactional claim across an entire demo.
                print('Command declined or failed. Inspect status; no pending approval retained.', file=self.output)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Local synthetic-only ShadowPAC command center')
    parser.add_argument('--archive', required=True, help='Explicit local synthetic SQLite path or :memory:')
    parser.add_argument('--fixture-grok', choices=('available', 'unavailable', 'quota', 'timeout'), default='available',
                        help='Synthetic scenario, not real provider availability')
    args = parser.parse_args(argv)
    try:
        router, guard = fixture_session(args.fixture_grok)
        with Archive(args.archive) as archive:
            return CommandCenter(Lifecycle(archive), router, guard).run()
    except (ValueError, OSError, RuntimeError, sqlite3.Error):
        print('Could not open synthetic command center.', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
