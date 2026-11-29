"""Xiaomi account and Mi Fitness, shared by every Xiaomi scale.

- account: Xiaomi Account sign-in (QR via Xiaomi Home, password and SMS) and
  passToken renewal of the Mi Fitness token.
- session: the saved Mi Fitness session and a client that renews it on expiry.
- fitness: the signed and encrypted Mi Fitness scale API (records, claim
  queue, members).
- members: Mi Fitness virtual members.
- devices: Bluetooth bindings of the account's scales, by model.
- flow: the sign-in steps a scale's config flow mixes in.

A scale package keeps only what is its own: Bluetooth protocol, report
decoding, composition and how a claim is uploaded.
"""
