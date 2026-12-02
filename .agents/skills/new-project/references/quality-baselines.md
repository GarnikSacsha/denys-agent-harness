# Default quality tooling for new projects

Use the existing project toolchain first. These are defaults for a new project, not permission to add dependencies without approval.

## Python

- Ruff for formatting and linting when no standard exists.
- Explicit type annotations at public and system boundaries; mypy or Pyright when approved.
- pytest for behavior-focused tests unless another framework is established.

## TypeScript and JavaScript

- The configured formatter and ESLint rules.
- TypeScript strict mode for new production code.
- Runtime validation at untrusted boundaries: compile-time types do not validate external data.
- One test runner; do not add a second overlapping framework.

## Java

- The repository's Maven or Gradle structure, supported JDK, and build lifecycle.
- One formatter and static-analysis stack (Spotless or Google Java Format; Checkstyle, PMD, SpotBugs, or Error Prone), not several overlapping ones.
- Explicit domain types, constructor injection, narrow interfaces, immutable data where practical.
- JUnit 5 for new tests; real or containerized dependencies for integration behavior instead of broad mocks.
- Run the real Maven or Gradle lifecycle, not isolated IDE checks.

## Every language

Record real commands for format, lint or static analysis, typecheck or compile, targeted tests, full relevant tests, and build. Report every required check that was not executed and why.
