## 1. Implementation and verification

- [x] 1.1 Re-apply a 30 ms interval with a 32 s supervision timeout every 5 s while connected (`tests/test_ms3001_link_params.py`).
- [x] 1.2 Through the ESPHome proxy, confirm in its verbose log that the timeout returns to 32 s after the scale's request, and that weighings through the edge-of-range proxy reach HA. On 2026-11-30 with 0.1.3, the scale's `timeout=90` request at 12:35:42.230 was replaced by `timeout=3200` at 12:35:42.693, the scale did not ask again, and both weighings (12:36:06 and 12:36:42) reached HA over one connection.
