# Page household history

## Decisions

Apply member filters before paging. Use a cursor with timestamp and stable ID tie-breaking. Preserve current limit-only callers and make member summaries independent of the household page size.

## Implementation and verification entry points

[__init__.py](../../../custom_components/smart_scale/household/__init__.py) · [history-list.ts](../../../frontend/src/history-list.ts) · [member-card.ts](../../../frontend/src/member-card.ts)
