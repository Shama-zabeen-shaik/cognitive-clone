# Feedback and Friction Log

This folder records problems encountered while building Cognitive Clone / Seventh Sense on
Snapdragon X Elite hardware. It exists so that post-event feedback to Arduino, Qualcomm and the
hackathon organisers is based on dated evidence rather than recollection.

It is not a bug tracker for our own code. Defects in this repository belong in GitHub Issues.
What lands here is friction that cost us time and that someone outside the team could fix:
vendor tooling gaps, documentation that does not match shipped behaviour, host platform
behaviour, and process mistakes of ours that other teams would repeat.

## Files

| File | Contents |
| --- | --- |
| `issue-log.md` | Numbered issue register, newest section last. Primary artefact. |

## Conventions

Issue IDs are `CC-NNN`, assigned once and never reused. An entry is never deleted; if it turns
out to be wrong, its status becomes `Withdrawn` and the reason is stated in place.

Severity reflects impact on delivery, not on how irritating the problem was:

| Severity | Meaning |
| --- | --- |
| S1 | Blocks delivery. No workaround. |
| S2 | Blocks a phase, or costs significant time. Workaround exists. |
| S3 | Minor friction. Work continues. |
| S4 | Observation. Recorded for completeness; no action required yet. |

Status values: `Open`, `Resolved`, `Closed - not reproducible`, `Withdrawn`, `Monitoring`.

## Sanitisation rules

This folder is committed to a public repository. Before adding an entry, remove:

- usernames and absolute home-directory paths (write `<user>` and `%TEMP%`)
- device serial numbers, board serial numbers, hardware UIDs
- PnP instance path suffixes, which are host-specific (keep `VID_xxxx&PID_xxxx`, drop the rest)
- machine names, MAC addresses, IP addresses, Wi-Fi SSIDs
- anything from a vendor NDA or an internal organiser document

Vendor and product identifiers are kept. `VID_2341&PID_0078` is public information and is
needed for the entry to be reproducible.

## Writing an entry

State what was observed before stating what it means. Quote real command output rather than
describing it. If a conclusion is inference rather than measurement, say so in the entry — a log
that overstates its own certainty is worse than no log.
