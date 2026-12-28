# IT leadership discovery story #347 finalisation

Status: complete.
Finalised: 2026-12-28.

| Slice | PR | Merge |
| --- | --- | --- |
| Classification | #349 | `b289328` |
| Discovery | #348 | `f62ea84` |
| Coupled publication repair | #351 | `b9b29df` |

The story adds Head of IT, IT-Leiter, Leiter IT, Engineering Manager,
Head of Product and Head of Development discovery across Austria, Germany
and Switzerland without increasing configured search request count.
Ambiguous roles require job-specific IT evidence; employer names alone
do not establish the role. Kubernetes and Site Reliability title evidence
is preserved, and negated IT responsibilities no longer qualify product
or development roles.

The combined revision `2993348` passed 780 tests and Ruff.
[Action 52312727744](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/52312727744)
published [digest #352](https://github.com/EnnioTorre/dach-exec-job-alerts/issues/352).
The new searches supplied 18 deduplicated candidates, 11 pool rows and two
published postings. All 15 rendered postings had distinct identities and
none lacked both city and region.

AGRANA posting `4502529589` passes both relevance gates in offline tests,
but was absent from the live scrape. A subsequent targeted Head of IT
search in Vienna returned it. A dedicated Vienna search slot is not part
of the delivered story, and this closeout does not claim AGRANA was published.
