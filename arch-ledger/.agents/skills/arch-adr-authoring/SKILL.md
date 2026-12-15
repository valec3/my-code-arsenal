---
name: arch-adr-authoring
description: >-
  Use this skill when creating, drafting, or auditing Architecture Decision Records (ADRs)
  with DPO privacy impact sections using `arch-ledger`.
---

# Architecture Decision Record (ADR) Authoring

Author concise, evidence-backed ADRs that document architectural tradeoffs and privacy impact.

## Steps

1. Generate the numbered ADR skeleton:
   ```bash
   arch-ledger adr-new <adr_dir> "<Short Decision Title>" --owner "<Owner>" --dpo-impact <none|low|medium|high>
   ```
2. Complete all four required sections (`## Context`, `## Decision`, `## Tradeoffs`, `## DPO / Privacy Impact`) with concrete alternatives and measurable consequences.
3. Update `status` from `Proposed` to `Accepted` once approved (ADRs left in `Proposed` > 30 days trigger audit warnings).

## Verification

```bash
arch-ledger adr-audit <adr_dir> --json
```
Exit code must be `0`.
