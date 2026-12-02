---
name: plan-vertical-slice
description: Turn a product idea or feature request into one narrow real end-to-end slice with acceptance criteria and a commit map. Use for feature planning, MVP scoping, task decomposition, or when a request is too broad to implement safely in one step.
---

# Plan a vertical slice

1. State the user-visible outcome and one real scenario, from real input to useful output.
2. Inspect the existing implementation and constraints; pick the smallest change that fits the current architecture.
3. Specify in scope, out of scope, states (empty, loading, error, partial), data, and failure behavior.
4. Write observable acceptance criteria and how each will be verified, before any code.
5. Separate decisions that belong to Denys (product, scope, cost, risk) from reversible engineering choices you may make.
6. Write the commit map: ordered coherent outcomes, expected paths, and focused verification for each.
7. Produce a copy-paste-ready task contract using `.harness/templates/TASK.md`.
