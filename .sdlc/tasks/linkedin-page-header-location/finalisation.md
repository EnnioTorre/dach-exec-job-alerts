# Story 18 finalisation

Status: complete.
Finalised: 2026-12-28.

Implementation #302 and integration #345 are merged. Integration merge:
`4f36c63f2b03d232b51d3c352f998bf76e507937`.
The regression repair and feature freeze are closed.

Published evidence:

- [Digest #339](https://github.com/EnnioTorre/dach-exec-job-alerts/issues/339):
  original combined regression acceptance.
- [Digest #346](https://github.com/EnnioTorre/dach-exec-job-alerts/issues/346):
  15 distinct postings, no double-unknown locations; Imagetwin and Journi in Wien.
- [Digest #352](https://github.com/EnnioTorre/dach-exec-job-alerts/issues/352):
  final combined follow-up audit; 15 distinct postings, no double-unknown
  locations, Journi once, reported Hofer role absent.

Follow-up #351 excludes EU-only ads without verified target geography rather
than geocoding an EU-wide label as a city. It merged as `b9b29df`.
The combined revision `2993348` passed 780 offline tests and Ruff, and
[Action 52312727744](https://github.com/EnnioTorre/dach-exec-job-alerts/actions/runs/52312727744)
published #352.

Story 17's warm-up/BAC-20 audit remains a separate outstanding acceptance item.
