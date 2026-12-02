---
name: security-review
description: Check a change or system against the Harness security constitution before acceptance. Use for commercial projects and any change touching authentication, authorization, customer data, secrets, uploads, payments, external providers, databases, infrastructure, deployment, or production.
---

# Security review

1. Read `.harness/SECURITY.md` and the project's security documents (threat model, data inventory, access matrix) when they exist.
2. Identify changed trust boundaries, assets, actors, entry points, data flows, tools, credentials, network destinations, and side effects.
3. Verify least privilege structurally: the agent and the application should lack permissions they do not need.
4. Check backend tenant and object authorization, input validation, output encoding, secret handling, logging and retention, provider disclosure, SSRF on URL fetches, retry idempotency, and destructive paths.
5. Confirm local, staging, and production separation, and that production access is absent unless explicitly authorized.
6. Run available secret scanning (gitleaks through pre-commit), dependency review, static analysis, and focused security tests. Record every unavailable check explicitly.
7. Classify findings critical, high, medium, or low with evidence and the affected boundary. Critical and high block acceptance; medium and low need an owner and a decision.
8. Never copy a discovered secret value into chat, logs, or reports. Report its type and location only.
