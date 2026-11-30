## 1. Implementation and verification

- [x] 1.1 Re-apply a 30 ms interval with a 32 s supervision timeout every 5 s while connected (`tests/test_ms3001_link_params.py`).
- [ ] 1.2 Through the ESPHome proxy, confirm in its verbose log that the timeout returns to 32 s after the scale's request, and that weighings through the edge-of-range proxy reach HA.
