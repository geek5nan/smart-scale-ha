## 1. Implementation and verification

- [x] 1.1 Start one session per wake from per-packet advertisements, including an identical advertisement after a silence (`tests/test_ms3001_wake.py`).
- [x] 1.2 Retry a failed session while the scale stays awake, at most three times, and do not count a packet without a connectable route.
- [x] 1.3 Report Connected only after the connection opens.
- [ ] 1.4 Weigh twice within five minutes through an ESPHome proxy and confirm both sessions receive a report.
