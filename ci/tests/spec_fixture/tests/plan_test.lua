-- Fixture for ci/tests/test_spec_coverage.py
-- covers PLAN-002, PLAN-003
local ok = true
assert(ok, "PLAN-099 cited a second time")
local function test_PLAN_046() end
-- PALN-043: a typo in the prefix, one letter off PLAN
local MAX_PLAY_100 = 1 -- PLAY_100 in code is no typo
