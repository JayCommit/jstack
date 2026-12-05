# Add an HLD case

1. Create `cases/<kebab-case-id>/HLD.md`. Write a realistic goal, named target,
   binding constraints, supplied fixtures, expected deliverables and what's out
   of scope. Never include secrets, real identifiers, the solution or the rubric.
2. Create `case.json` with matching `id`, `target` (`aws`, `azure`, `both`),
   relevant registered `skills`, at least one automated `checks` entry and
   a `review` array. Keep human checks independent of the candidate text; ask the
   reviewer for actual evidence, not confidence.
3. Add `examples/pass.plan.json` and `examples/fail.plan.json` with synthetic
   Terraform JSON-shaped facts. A pass should clear automatic gates but still
   require the human review. A fail should differ in a meaningful and expected
   way. If the case requires HOLD without Terraform, add `"mode": "hold"` and
   `examples/{pass,fail}.decision.json` as well.
4. Optionally add a separate `reference/` for a reviewer-owned implementation,
   pinned provider versions and lock file, mocked tests and a short explanation
   of remaining deployment prerequisites. Do not surface it in candidate runs.
5. Run `python tools/hld_eval.py list` and
   `python -m unittest discover -s tests -p 'test_hld*.py' -v`. Try each
   example through `grade --demo` before comparing behavioral results.

## Rule shape

```json
{
  "id": "worker-private",
  "description": "The worker does not request a public IP.",
  "level": "plan",
  "critical": true,
  "type": "aws_instance",
  "path": "values.associate_public_ip_address",
  "op": "equals",
  "expected": false,
  "min_matches": 1
}
```

- Resource selection is by `type`, optionally by exact-match `where`
  (for example `{"values.vpc_endpoint_type":"Gateway"}`), and root-only
  `scope` if needed. By default nested modules are included. Data sources are
  not counted as managed resources.
- Select a field using dots, including numeric array indices, such as
  `values.identity.0.type`. Field checks apply to **every** selected resource
  and fail if too few are found. Computed/unknown fields cannot prove a check.
- Use `count_at_least`, `count_equals`, or `absent` for resource counts; use
  `length_at_least` or `length_equals` for a list field. Use `number_at_least` for a minimum integer field. `contains` checks
  a string substring or exact list member; it is not a full IAM policy proof.
- Add `"source":"changes"` to inspect change records instead of final resource
  values (for example `previous_address` and `change.actions`). Grade against
  expected semantics, not a single mandatory Terraform resource address unless
  address identity is the thing under test.
- A review requirement takes an `id`, `description` and `critical` flag. Cross-
  resource ID binding, IAM conditions, effective reachability, expected denial,
  cost decisions and cleanup belong in a reviewer or runtime probe unless an
  independent machine checker actually verifies them.

An example fixture is not a test result. Keep generated Terraform, authentication,
state, unredacted plans and host logs out of this tree.
