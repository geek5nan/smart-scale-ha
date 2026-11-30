## 1. Implementation and verification

- [x] 1.1 Look up a missing route again on a timer after the packet that starts a session (`tests/test_ms3001_wake.py`).
- [x] 1.2 Retry a session without a report from a timer, 3 s after it ends, if the scale has advertised since.
- [x] 1.3 Through the proxy at the edge of range, measure the time from the scale lighting up to the session opening and compare with 2026-11-30 (12.7 s to the first session). With 0.1.2 the session opened 5.6 s after the scale lit up (11:04:11.5 → 11:04:17.1), and a retry after a dropped link 5.9 s after the drop (was 18.6 s).
