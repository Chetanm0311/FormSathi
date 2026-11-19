"""Deterministic validation: the rules that DECIDE.

This package is the counterpart to the agents. The split is the core design rule:

  * Validators (here) decide facts: is the applicant eligible, is this document complete,
    does the name on the ID match. Same input, same answer, no randomness, easy to test.
  * Agents (app/agents) do the fuzzy work around those decisions: read messy input, write
    friendly sentences, summarise findings. An agent can NEVER overrule a validator.

What lives here:

  rules.py              loads the official rules (knowledge_base/rules/*.json)
  eligibility.py        evaluates a service's eligibility rules against an applicant
  checklist.py          required documents vs what was uploaded
  form_mapping.py       profile + documents -> application draft, listing what is missing
  identity.py           does an uploaded document belong to this applicant
  chat_input.py         turns a typed answer into a clean value (or None), plus fixed replies
  service_detection.py  which certificate is the citizen asking for
  admin_checks.py       the admin review findings and the APPROVE / REJECT recommendation
  models.py             the plain data types all of the above share

To keep that boundary honest, nothing in this package may import an LLM client, the
database, OCR, the web framework or the agents. tests/test_validation_boundary.py fails
the build if someone does.
"""
