# MVP Finalized Decisions

This file locks the three open MVP decisions from the product specification.

## 1) Client technology stack
**Chosen option: A** — Native mobile + Electron desktop.

- Android: **Kotlin**
- iOS: **Swift**
- Desktop (Windows/macOS/Linux): **Electron**

## 2) MVP size limits
- Groups: **2,000 members**
- E2EE channels: **100,000 subscribers**

These are MVP operational limits and do not change the v2/v3 requirement to scale E2EE channels toward 10M via broadcast-encryption/subset-cover R&D.

## 3) IP log retention (moderate privacy profile)
**Chosen retention: 14 days** for security/abuse-related IP logs.

Rationale: balances anti-abuse investigations with data minimization.
