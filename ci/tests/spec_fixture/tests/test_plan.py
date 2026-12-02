# Fixture for ci/tests/test_spec_coverage.py: the IDs in here are what the checker must find.
def check(ok, message):
    assert ok, message


check(True, "PLAN-001 Apply says which field, year and crop went in")
check(True, "PLAN-004 also checked offline")
check(True, "PLAN-042 written before the feature")
check(True, "PLAN-013 still cited although retired")
check(True, "PLAN-099 a typo: no spec defines it")
# not citations: their prefixes are no spec prefix
check(True, "SHA-256 of the zip, ISO-8601 dates")
# covers STORE-010
