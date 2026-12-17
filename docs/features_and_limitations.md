# Implemented features and known limitations

## Implemented
- Business profiles (create, edit, delete) with custom industries
- Posts: manual add, edit, delete, CSV template, validation, duplicate skipping
- Dashboard, analytics, 30-day comparison, strong and weak patterns, domain-by-format view
- AI agent, content generator, outcome feedback, lessons and campaign results
- Hindsight retain, recall, reflect, memory listing, stale-document removal, bank per business
- Memory comparison with field-by-field differences
- Synthetic demo data and guided demo

## Verification status
| Area | Status |
|---|---|
| Database, metrics, CSV, error states | Covered by automated tests |
| Hindsight request/response handling | Tested with the real SDK against a local stand-in server |
| **Live Hindsight Cloud** | **Not verified** (no API key was available) |
| **Live Groq** | **Not verified** (no API key was available) |
| Windows installation | Not tested (built and tested on Linux, Python 3.13) |

## Limitations
- No login or user accounts. Run it locally; anyone with access sees every workspace.
- No Instagram or LinkedIn API connection.
- Patterns are correlations from small samples; no statistical significance testing.
- Platforms measure reach differently, so cross-platform rates are only roughly comparable.
- "How memory influenced the answer" is reported by the model itself.
- Model output varies between runs even with a fixed seed and low temperature.
- Retain is synchronous and may take minutes for a full sync. The screen waits.
- Groq free-tier rate limits can interrupt repeated comparisons; wait and retry.
- Deleting a post or lesson affects Hindsight only after the next sync.
- The agent answers one question at a time; it does not keep a chat transcript.
- The web font loads from Google Fonts; offline, a system font is used.
