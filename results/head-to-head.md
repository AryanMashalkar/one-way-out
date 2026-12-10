# Naive dead-end count vs Relate's closure test

Same stores, same home counts, inside city limits. "Naive" = homes on a road that touches a dead end. "Relate" = homes on a road that is the only way out for what lies behind it (`single_route`).

| city | Relate: homes with one way out | naive: homes on dead-end roads | naive finds | naive wrongly flags | naive misses | naive misses (share) |
|---|---:|---:|---:|---:|---:|---:|
| berkeley | 2,858 | 2,325 | 2,325 | 0 | 533 | 19% |
| boulder | 5,799 | 4,019 | 3,987 | 32 | 1,812 | 31% |
| tiburon | 2,324 | 1,659 | 1,624 | 35 | 700 | 30% |

A dead-end count only sees the last stretch of a cul-de-sac. It misses the trunk road everyone behind it shares, and the longer chains of streets that funnel into one road. The closure test is a graph question, so it finds them.

The definition of "naive" is mine and deliberately simple. A city planner may use a better rule of thumb; this is the baseline the closure test replaces, not a claim about any specific agency's method.
