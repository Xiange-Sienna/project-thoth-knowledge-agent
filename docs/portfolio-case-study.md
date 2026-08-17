# Project Thoth - Product Case Study

## One-line summary

Project Thoth tests whether an AI agent can turn distributed expert knowledge into a governed, searchable resource without presenting unapproved model output as organizational truth.

## Problem

Internal knowledge systems fail in two common ways: documents become stale, and conversational AI produces a confident answer without a clear owner. The product therefore had to solve both retrieval and governance.

The target experience was not “chat with everything.” It was a controlled loop where experts contribute knowledge, humans approve it, employees retrieve it, and the system admits uncertainty when it cannot answer.

## Users and jobs to be done

| User | Job to be done | Product response |
|---|---|---|
| Employee | Get a trustworthy answer without searching across tools | Retrieve only approved knowledge and show attribution |
| Subject-matter expert | Turn tacit experience into reusable guidance | Structured interview, material upload, and editable synthesis |
| Administrator | Keep published knowledge trustworthy | Final approval gate, rejection path, and escalation queue |

## Product decisions

### 1. Approval is part of retrieval, not an afterthought

Only entries in the final `approved` state are eligible for Q&A retrieval. Interview transcripts and draft synthesis stay outside the employee-facing answer path.

### 2. The response type is a product decision

The query flow returns one of three outcomes:

1. **Answer** when approved evidence is relevant.
2. **Clarification** when the question is too vague to retrieve safely.
3. **Routing** when a human expert is the more trustworthy next step.

This makes uncertainty visible in the interface and testable in the API.

### 3. Retrieval thresholds encode a business trade-off

A loose vector threshold increased answer coverage but also pulled unrelated knowledge into responses. Benchmark failures led the team to tighten the threshold and add an early-routing check for broad domain questions. The result improved routing from 0 / 6 to 5 / 6 without sacrificing higher-weight grounded-Q&A cases.

### 4. Standardized endpoints made the prototype measurable

All eight capabilities were exposed through a common benchmark contract. This turned qualitative demo claims into repeatable checks for behavior, latency, token use, persistence, and guardrails.

## Outcome

The final system scored **96.7 / 100** on the formal benchmark. Seven capability areas received full credit; the single missed routing test duplicated a grounded-Q&A prompt but expected a different response type.

## What I would do next

- Add confidence calibration and an admin-visible explanation for every response-type decision.
- Introduce knowledge freshness policies, review owners, and expiration notifications.
- Replace prototype authentication with SSO and role-based authorization.
- Enforce tenant isolation and row-level security before ingesting real enterprise data.
- Add evaluation sets based on production-like failure modes rather than only happy-path capability tests.

