# Crop plan (PLAN)
The crop plan of the fixture mod. Every list item below is one case of the self-test.

## Covered
- **PLAN-001** Cited in a check message of test_plan.py.
- **PLAN-002** Cited in a Lua comment that covers two IDs.
- **PLAN-003** Cited in the same Lua comment.
- **PLAN-004** A manual requirement that a test names anyway counts as covered. [manual]

## Manual, todo, untested
- **PLAN-040** The list scrolls with the mouse wheel. [manual]
- **PLAN-041** Suggestions can be sorted by profit per hour. [todo]
- **PLAN-042** A todo that a test already names still counts as todo. [todo]
- **PLAN-043** Nothing names this one, so it is untested.
- **PLAN-044** A requirement that goes on
  over a second line, with its tag at the end of the last line. [manual]
- **PLAN-045** A requirement with an ordinary list under it:
  - first point
  - second point, and nothing names it

## Retired
- ~~**PLAN-012**~~ Retired in 1.3.3.1, replaced by PLAN-001.
- ~~**PLAN-013**~~ Retired, but test_plan.py still cites it.

## Malformed
- **PLAN-31** Too few digits.
- PLAN-032 Not bold.
- **PLAN-033 Bold over the whole text.**
- **PLAN-034** A typo in the tag. [manaul]
**PLAN-035** Not a list item.

## Not requirements
- An ordinary list item that mentions PLAN-001 in its text.

```markdown
- **PLAN-077** Inside a code block: an example, not a requirement.
```

<!--
- **PLAN-078** Inside a comment: not a requirement.
-->

## Named by a test function
- **PLAN-046** Covered by test_PLAN_046 in plan_test.lua: an underscore counts as the dash.
- **PLAN-047** Each field shows its colour on the map. [manual]
