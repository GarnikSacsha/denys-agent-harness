# Product, cost, and release policies

These policies elaborate `AGENTS.md` for LLM-powered products, paid experiments, durable agents, and releases. They do not expand agent authority. Security boundaries live in `SECURITY.md`.

## LLM, tools, and evidence in products

- Treat user and provider content as untrusted data; keep system instructions separate from data.
- Use schemas with required fields, enum constraints, and rejection of unexpected fields. Revalidate after every provider response.
- Tool calls require an allowlist, argument validation, authorization, and explicit confirmation for sensitive effects.
- Make writes idempotent where retries are possible.
- Preserve provenance between source, observation, transformation, and inference.
- Use a bounded retry and fallback policy; classify failures instead of hiding them.
- LLMs classify, extract, interpret, adapt, and explain; they are never the source of truth for facts, permissions, availability, or money.
- Use strict structured output when model output affects system behavior.
- Without evidence, return `unknown`, `unavailable`, or `needs_context`; never fabricate.
- Label mock or fallback modes clearly; never pretend to perform real provider analysis.
- Never expose prompts, hidden reasoning, raw provider payloads, credentials, internal identifiers, or stack traces to users.
- Benchmark on a varied real sample before freezing prompts, schemas, or ranking, and measure quality, latency, and cost separately.

## Cost and external providers

Before a paid experiment, state:

- the decision the experiment will inform;
- maximum attempts and a hard spending cap;
- expected cost range when known;
- how actual cost will be observed;
- which existing result can be reused instead.

Do not start mass scraping, batch analysis, paid infrastructure, or background automation from one successful example.

## Runtime and durability

For local coding tasks, Git, the progress file, and handoffs provide enough durability. Do not add a workflow engine to label a system agentic.

For long-running product agents, consider an event log, checkpointer, or durable workflow engine only when tasks must survive process failure, pause for human approval, retry idempotently, or run for long periods. Each resumable step records: run identifier, input reference, current state, completed action, result reference, retry count, next allowed transition, and approval state.

## Release policy

```text
local/mock → staging acceptance → explicit production decision → production smoke check
```

Deployment is complete only after actual deployment success and a relevant smoke test. Record version or SHA, service state, configuration gaps, and remaining unknowns. Documentation describes the deployed state, not the intended one.

## Default task budget

Unless the current task defines another budget:

```yaml
max_repair_cycles_without_new_evidence: 3
paid_external_calls: 0
production_changes: approval_required
new_dependencies: approval_required
architecture_changes: approval_required
```

This is a behavioral default, not a billing control.
