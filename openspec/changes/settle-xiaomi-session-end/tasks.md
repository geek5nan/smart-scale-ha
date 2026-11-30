## 1. Implementation and verification

- [x] 1.1 End an authenticated session without a new measurement quietly and retry it while the scale stays awake (`tests/test_ms3001_wake.py`).
- [x] 1.2 Retry a session whose link dropped before a report.
- [x] 1.3 Skip the status update after the entry has unloaded.
- [ ] 1.4 Restart the proxy, weigh, and confirm the missed first weighing leaves no warning and the next weighing during the same wake is recorded.
