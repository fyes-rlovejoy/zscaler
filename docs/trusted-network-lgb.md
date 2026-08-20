# LGB Trusted Network — direct on-site access (ON_NET bypass)

**Goal:** when a device is physically on the LGB corp LAN, let it reach LGB-local
services **directly over the LAN** instead of hairpinning up to the Zscaler cloud
and back through an App Connector. Off-site, the same names transparently fall
back to ZPA. Set up 2026-08-20.

## Status (2026-08-20, live-verified)

| Piece | State |
|---|---|
| ZPA app-segment `ON_NET` flips (12 LGB segments) | **Done** — verified live: 12 ON_NET, 0 NEVER |
| `gc-portal-web` TCP 5001 | **Done** — live ports 5000/5001/5050/8080, stays `NEVER` |
| ZCC Trusted Network `LGB-Corp` | **Done** (per the operator who set it up) |
| **ZCC Forwarding Profile** | **TODO** — the one remaining step (§ below). Manual: it lives in the ZCC/Mobile-Admin portal, not the ZPA config API, so it cannot be scripted from this repo. |

The ZPA config side (segments + ports) is fully applied and re-checked against
live state; nothing further is needed there. What remains is a portal edit plus
on-LAN verification.

## How it works — two pieces

1. **App-segment `bypassType: ON_NET`** (the ZPA side — **done**, see below). A
   segment marked `ON_NET` is *bypassed* (client resolves via local DNS and
   connects directly) when the Client Connector says it's **on a trusted network**,
   and *tunneled through ZPA* otherwise. `NEVER` = always tunnel.
2. **A Trusted Network definition in Zscaler Client Connector (ZCC)** — the
   "is this device in the LGB building?" detector that `ON_NET` keys off. **This is
   the portal config drafted below** (ZCC admin; not the ZPA app API).

> ⚠️ Do **not** disable ZPA wholesale on the trusted network (Forwarding Profile
> ZPA = Disabled). That would break the **AWS `gc-*`** apps (CTB, portal,
> Teamcenter, …), which are only reachable *through* ZPA even from LGB — there is
> no direct LGB→AWS route. ZPA stays **enabled** in every network state; the
> per-app `ON_NET` flag is what sends LGB-local traffic direct. Keep every `gc-*`
> and `aws-lz-*` segment `NEVER`.

## What changed on the ZPA side (already applied)

**All 12 LGB-local app segments** were flipped from `NEVER` to **`ON_NET`** (2026-08-20).
They're the `corp.jetzero.aero` / `homies.jetzero.aero` / `10.1.x` resources served by
the LGB connectors — anything physically in the building now goes direct on-site and
tunnels off-site.

| Segment | Domains | Ports |
|---|---|---|
| `lgb-ad-services` (`...755`) | `corp.jetzero.aero`, `lgb-dc1.corp…` | AD 53/88/135/389/445/464 |
| `lgb-corp-smb` (`...756`) | `*.corp.jetzero.aero` | SMB 445 (DFS targets) |
| `lgb-dfs1-smb` (`...761`) | `lgb-dfs1.corp…` | SMB 445 (DFS namespace) |
| `lgb-dc1-rdp` (`...760`) | `10.1.130.10`, `lgb-dc1.corp…` | RDP 3389 |
| `LGB-DFS1-RDP` (`...739`) | `lgb-dfs1.corp…`, `10.1.130.108` | RDP 3389 |
| `lgb-help-web` (`...790`) | `help.corp.jetzero.aero` | GLPI 80/443 |
| `lgb-homies-web` (`...800`) | `homies.jetzero.aero`, `*.homies…`, `10.1.130.60` | web |
| `lgb-pve0` (`...753`) | `lgb-pve0.corp…`, `10.1.2.20` | Proxmox 22/80/443/8006 |
| `lgb-pve-nodes-web` (`...797`) | `lgb-pve1/2.corp…` | Proxmox 8006 |
| `lgb-winutil0-rdp` (`...774`) | `lgb-winutil0.corp…` | RDP 3389 |
| `lgb-pv-deb0-ssh` (`...798`) | `pv-deb0.corp…`, `10.1.130.100` | SSH 22 |
| `lgb-henderson-…-rdp` (`...813`) | `10.1.10.181` | RDP 3389 |

Everything else (`gc-*`, `aws-lz-*`) stays `NEVER` — reached only through ZPA.

**Gotcha for future edits — `domain.bypass.not.same`:** ZPA requires every app segment
that *shares a domainName* to have the **same** `bypassType`, so shared-domain segments
must be changed in lock-step. Two such pairs exist here:
- `lgb-ad-services` ↔ `lgb-dc1-rdp` (share `lgb-dc1.corp.jetzero.aero`)
- `lgb-dfs1-smb` ↔ `LGB-DFS1-RDP` (share `lgb-dfs1.corp.jetzero.aero`)

A single-PUT flip of one deadlocks (the other still differs). Transition each pair by
temporarily dropping the shared domain from one segment → flipping both → restoring the
domain. (Wildcard vs. exact — e.g. `*.corp.jetzero.aero` vs `corp.jetzero.aero` — does
**not** trip the check; it compares exact domainName strings.)

## ZCC Trusted Network — config to apply in the portal

**Client Connector Portal → Administration → Trusted Networks → Add**

- **Name:** `LGB-Corp`
- **Condition (use ALL that apply; combine for spoof-resistance):**
  - **DNS Search Domains** contains: `corp.jetzero.aero`
  - **DNS Servers** (any of): `10.1.130.10` (lgb-dc1) *(add the secondary DC IP if one exists)*
  - **Hostname → resolved IP** (the strong check): hostname `lgb-dc1.corp.jetzero.aero`
    must resolve to `10.1.130.10`. This is what makes it un-spoofable off-net — a
    random network can advertise the suffix, but only the LGB DC answers this name
    with this IP.
- Recommendation: require **DNS suffix AND the hostname-resolves-to-IP** check, so
  guest/again-untrusted wifi that happens to share a suffix still won't qualify.

**Client Connector Portal → Administration → Forwarding Profile → (the profile in
use) → Edit.** Assign **`LGB-Corp`** as the On-Trusted-Network condition, then set:

**Forwarding Profile Action — ZPA (the critical part):**
- On-Trusted Network → **Tunnel** — *not None.* `ON_NET` does the per-app direct
  routing; ZPA must keep tunneling so the `NEVER` apps (all `gc-*`: CTB, portal,
  Teamcenter) still work in-building. `None` here = ZPA off on-site = those apps break.
- VPN-Trusted Network → **Same as On-Trusted Network** (= Tunnel).
- Off-Trusted Network → **Tunnel.**
- Dynamic ZPA Service Edge Assignment → **Off** (no private Service Edges).

**Trusted Network Evaluation:**
- Evaluate Trusted NW against All Default Route Adapters → **Enable** (docked laptops =
  wired + wifi; safe given the strong hostname check — validate on a docked machine).
- Skip Trusted Criteria match for VPN Adapters → **Enable** (so a VPN user, incl. a
  leftover OpenVPN during migration, isn't mis-detected as on-LAN).
- Enable Split VPN-Trusted Network → **Off.**

**Windows Driver Selection:**
- Tunnel Driver Type → **Route-Based** (modern ZTunnel; fall back to Packet-Filter
  only on a specific NDIS/compat issue).

**Forwarding Profile Action — ZIA:** unrelated to the ON_NET change.
- ZPA-only tenant → leave as-is / `None`.
- ZIA in use → simplest is **Tunnel** (or Tunnel w/ Local Proxy) in all states; set
  On-Trusted → `None` only if LGB has its own on-prem web proxy. Leave
  Block-Unreachable / Dynamic-ZIA-Edge / System-Proxy at default unless there's a ZIA
  design reason.
- **OPEN QUESTION — confirm before setting the ZIA action:** is ZIA licensed/used in
  this tenant, or ZPA-only? Evidence is ambiguous: a `ZScaler ZIA SSO` enterprise app
  exists in Entra (`zscalergov.net`, see `entra-appgroup-migration.md`), which shows
  ZIA SSO was provisioned — but an SSO app is not proof ZIA is licensed or actively
  forwarding web traffic, and that same app is flagged elsewhere as misconfigured.
  This repo has **no** ZIA/ZCC API access to check definitively. Confirm from the ZCC
  app profile (which services are enabled) or the Zscaler subscription.

No App Profile / PAC change is required for `ON_NET`.

## DNS / routing assumptions (already true, worth confirming)

- On-net, the LGB DC (`10.1.130.10`) resolves `corp.jetzero.aero` /
  `*.corp.jetzero.aero` to the LGB private IPs, and the device has a LAN route to
  them → direct connect. Off-net, ZPA intercepts the same names and tunnels.
- Split-horizon is satisfied automatically: local DNS answers on-net; ZPA answers
  off-net.

## Verify

**On the LGB LAN** (device shows Trusted Network = `LGB-Corp` in ZCC):
- `\\<fileserver>.corp.jetzero.aero` (SMB) opens; a path trace shows the **local
  file server IP**, not a Zscaler synthetic `100.64.x`/`198.18.x` address.
- ZCC → ZPA app list shows `lgb-*` as **Bypassed** (not Tunneled).
- `gc-*` apps (CTB/portal) still show **Tunneled** and work.

**Off-site** (any non-LGB network):
- Same `corp.jetzero.aero` names resolve to a ZPA synthetic IP and are **Tunneled**;
  access still works through the LGB connectors.

## Caveats

- **Audit/visibility:** on-net `ON_NET` traffic is plain LAN — ZPA access-policy
  enforcement and logging do **not** apply to those apps while in-building. Fine for
  internal file shares; note it if you need ZPA-level audit on-site.
- **Trust detection must match routability:** if a device is on LGB *guest* wifi
  with no route to `10.1.x`, it must **not** match `LGB-Corp` (else it bypasses and
  fails). The hostname-resolves-to-IP check guards this — validate on the guest VLAN.
- **Connectors still required off-net:** don't decommission the LGB App Connectors;
  remote users continue to reach these services through them.
