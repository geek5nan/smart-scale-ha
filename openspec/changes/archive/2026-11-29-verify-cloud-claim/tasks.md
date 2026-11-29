## 1. Implementation and verification

- [x] 1.1 Add fake-cloud cases for a shared record, conflicting IDs, another device, missing evidence and one view lagging behind.
- [x] 1.2 Make cleanup depend on positive identity verification and repeat the pending-item check immediately before deletion.
- [x] 1.3 Run the existing timeout, retry and cascading-deletion restoration regressions; verify conflicts cause zero cleanup calls and successful replay produces exactly one member record.
