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
| ZIA licensing | **UNDER REVIEW (reopened 2026-10-06).** Earlier believed ZPA-only, but ZIA appears to be present/active (the Default profile forwards ZIA = Tunnel / Enforce Proxy, not None - a ZIA-less tenant would show None). Not verifiable from the ZPA config API. The LGB profile MATCHES the Default (ZIA = Tunnel), so ZIA forwarding was NOT disabled - no breakage. If ZIA is confirmed active, the Z-Tunnel version governs internet-traffic throughput (see note below). |
| ZCC Forwarding Profile `LGB-ZPA-ONNET` | **Done** — mirrors Default + LGB trusted-network criteria. |
| ZCC App Profile `JZ` (Windows) | **Done + validated 2026-08-20** — Default-clone at Rule Order 1, forwarding profile = `LGB-ZPA-ONNET`. **Verified working for a test user on the LGB LAN** (lgb-* resolve to 10.1.x / bypassed; gc-* still tunneled). |
| **Fleet rollout** | **TODO** — broaden `JZ` from the test user to all (Users/Groups = None = catch-all), or an LGB group. |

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
| `lgb-corp-ad-smb` (`...756`) | `*.corp.jetzero.aero` | SMB 445 + AD 53/88/135/389/464 (DC-Locator/Kerberos for DFS targets) |
| `lgb-dfs1-smb` (`...761`) | `lgb-dfs1.corp…` | SMB 445 (DFS namespace) |
| `lgb-dc1-rdp` (`...760`) | `10.1.130.10`, `lgb-dc1.corp…` | RDP 3389 |
| `LGB-DFS1-RDP` (`...739`) | `lgb-dfs1.corp…`, `10.1.130.108` | RDP 3389 |
| `lgb-help-web` (`...790`) | `help.corp.jetzero.aero` | GLPI 80/443 |
| `lgb-homies-web` (`...800`) | `homies.jetzero.aero`, `*.homies…`, `10.1.130.60` | web |
| `lgb-pve0` (`...753`) | `lgb-pve0.corp…`, `10.1.2.20` | Proxmox 22/80/443/8006 |
| `lgb-pve-nodes-web` (`...797`) | `lgb-pve1/2.corp…` | Proxmox 8006 |
| `lgb-winutil0-rdp` (`...774`) | `lgb-winutil0.corp…` | RDP 3389 |
| `lgb-pv-deb0-ssh` (`...798`) | `pv-deb0.corp…`, `10.1.130.100` | SSH 22 |
| `lgb-henderson-…-rdp` (`...813`) | `10.1.3.30` | RDP 3389 |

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
- **CRITICAL — conditions must be combined as match ALL (AND), never match ANY (OR).**
  See the feedback-loop gotcha below. In short: `lgb-dc1.corp.jetzero.aero` and
  `10.1.130.10` are **themselves published ZPA app segments** (`lgb-ad-services` ...755,
  `lgb-dc1-rdp` ...760, both ON_NET), so off-network ZPA can *satisfy the
  hostname-resolves-to-IP check through the tunnel*. Under match-ANY that one check
  passes on its own and the device falsely detects trusted off-net. Match-ALL forces the
  **DNS Search Domain** and **DNS Server** conditions to hold too, and those reflect the
  *physical* adapter (ZPA does not change them), so they correctly fail off-net.

> ### Gotcha — the trusted test flapped on iOS (root-caused 2026-09-02)
> An off-network iPad oscillated between trusted and untrusted (LGB apps working, then
> not). Root cause: a **feedback loop**. The anti-spoof host in the trusted test
> (`lgb-dc1.corp.jetzero.aero` → `10.1.130.10`) is a **published ON_NET ZPA segment**, so:
> (1) off-net the DC is reachable *only through ZPA*; (2) with the tunnel up, ZCC can
> satisfy the resolve check via ZPA → **trusted**; (3) trusted **bypasses** the 12 ON_NET
> `lgb-*` segments, incl. the DC, so the ZPA path to the DC disappears → **untrusted**;
> (4) untrusted re-enables the tunnel → DC reachable again → **trusted** … flap. The
> trust signal and what it switches off were the same resource. It only bit iOS because
> Windows was validated *on* the LGB LAN (no loop) and evaluates against the physical
> adapter; iOS evaluated the check through the tunnel.
>
> **Fix applied:** the `LGB-Corp` criteria were set to match **ANY** — so the
> ZPA-satisfiable hostname check triggered on its own. Changed to match **ALL** so the
> physical-adapter conditions (DNS suffix + DNS server `10.1.130.10`) must also hold; those
> fail off-net, breaking the loop. **Do not revert to match-ANY.**
>
> **Stronger hardening (optional):** prefer a discriminator ZPA can't satisfy at all — the
> **DNS Server = `10.1.130.10`** condition (read from adapter config, never spoofed by ZPA)
> — or base any hostname-resolves check on a host that is **not** a published ZPA app, so
> ZPA cannot resolve it off-net.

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
- Tunnel Driver Type → **leave whatever the fleet runs today** (this tenant's profile
  shows **Packet Filter-Based**). ON_NET is driver-independent, so do **not** change it
  as part of this rollout. Moving to Route-Based (ZTunnel 2.0) is a separate,
  test-it-on-its-own modernization.

**Forwarding Profile Action — ZIA: match the Default, don't change it.** Tenant is
ZIA **appears to be present after all** (reopened 2026-10-06 - the Default forwards ZIA, not
None). Either way the rule is the same: **match the Default's ZIA action, don't change it** -
that keeps ZIA forwarding intact if it is in use, and is harmless if it is not. The guiding
principle for the whole profile:
**mirror the Default exactly; the one deliberate change is the Trusted Network Criteria
the Default lacks.** (The Default's ZIA, for reference: On-Trusted `Tunnel` /
Z-Tunnel 1.0, VPN-Trusted `Enforce Proxy`, Off-Trusted same-as-on-trusted = `Tunnel`.)

The **Default forwarding profile is read-only** in ZCC — you cannot edit it. Two paths:

- **Path A (often enough — check first):** trusted-network detection is *global* (from
  the `LGB-Corp` definition), and the forwarding profile only decides what to *do* per
  network state. If the Default profile's **ZPA On-Trusted = Tunnel** (the usual
  default), then `ON_NET` already works on the LGB LAN with no new profile — just
  verify. View the Default (read-only is fine) and check its ZPA section. The only gap
  the Default may have is **ZPA VPN-Trusted = None**, which matters *only* for users on
  a VPN (e.g. OpenVPN coexistence), not for on-LAN testing.
- **Path B (create + assign):** if the Default has a gap to fix (VPN-Trusted = None) or
  you want the refinements (Evaluate-all-adapters, Skip-VPN-adapters), **Add** a new
  forwarding profile with the settings above, then bind it: **Administration → App
  Profiles → (each App Profile LGB users fall under, per OS) → Forwarding Profile =**
  the new one. A new profile that isn't referenced by an App Profile does nothing.

No PAC change is required for `ON_NET`.

### What the live Default profile actually shows (2026-08-20)

Viewed the read-only **Default** forwarding profile. Findings:
- **ZPA actions are already correct** — On-Trusted / VPN-Trusted / Off-Trusted all
  **Tunnel**. No ZPA-action change needed (the Add-dialog's VPN-Trusted=None default was
  a red herring; the real Default is fine).
- **Trusted Network Criteria is EMPTY**, and Default is **read-only**. In current ZCC
  the forwarding profile's own Trusted Network Criteria drive on-trusted detection, so a
  device on the Default profile is **always off-trusted → ON_NET never bypasses.** The
  global `LGB-Corp` trusted network (Administration -> Trusted Networks) is **not** wired
  into this profile. This is the missing piece — not any ZPA-action setting.
- Driver: **Packet Filter-Based**, **Z-Tunnel 1.0**. ZIA On-Trusted: Tunnel.
  NOTE (2026-10-06): if ZIA is active (now believed so), **Z-Tunnel 1.0 throttles internet
  throughput** - Z-Tunnel 2.0 (DTLS/UDP 443, larger MTU) is the fix for slow internet via
  ZIA. Does not affect ZPA-app throughput (that's the connector path). Test per-machine.

**Decisive check:** on a machine physically at LGB, does ZCC show **On Trusted
Network**? If **no** (expected, given the empty criteria), do the fix below. If somehow
**yes**, detection is coming from elsewhere and you can just verify ON_NET bypass.

### Fix — new forwarding profile carrying the criteria, then assign it

1. **Add** a forwarding profile (Default can't be edited). **Mirror the Default** so the
   only functional delta is the criteria:
   - Name: e.g. `LGB-ZPA-ONNET`
   - **Trusted Network Criteria -> Add Condition** — add the LGB criteria (same as the
     `LGB-Corp` definition): **DNS Search Domain** contains `corp.jetzero.aero` **and**
     the strong check **hostname `lgb-dc1.corp.jetzero.aero` resolves to `10.1.130.10`**.
     This is the part the Default lacks.
   - Driver: **Packet Filter-Based** (match Default; don't change drivers here).
   - **ZPA**: On-Trusted **Tunnel**, VPN-Trusted **Same as On-Trusted** (Tunnel),
     Off-Trusted **Same as On-Trusted** (Tunnel) — mirrors Default.
   - ZIA: **match the Default exactly** (On-Trusted `Tunnel` / Z-Tunnel 1.0,
     VPN-Trusted `Enforce Proxy`, Off-Trusted same-as-on-trusted). Match Default; don't
     diverge (keeps ZIA forwarding intact if ZIA is in use - now believed so).
   - Trusted Network Evaluation (**deviates from Default, decided 2026-08-20**):
     Evaluate against All Default Route Adapters **ON**, Enable Split VPN-Trusted
     Network **OFF**, Skip Trusted Criteria match for VPN Adapters **ON**. Rationale:
     docked machines (wired+wifi) detect reliably, and VPN users (OpenVPN coexistence)
     don't falsely bypass.

**Complete deviation set from Default — nothing else changes:** (1) profile name,
(2) the two Trusted Network Criteria conditions added, (3) Evaluate-all-adapters ON,
(4) Skip-VPN-adapters ON. Every other field is a byte-for-byte copy of the Default
(driver Packet Filter-Based; all ZPA actions Tunnel; ZIA left matching Default - NOT disabled, which matters since ZIA now appears to be active).
   - **Save.**
2. **Assign it: Administration -> App Profiles -> (each App Profile LGB users fall under,
   per OS) -> Forwarding Profile = `LGB-ZPA-ONNET` -> Save.** A profile no App Profile
   references does nothing.
3. **Propagation to clients:** automatic on ZCC's next policy pull (login / network
   change / periodic). To force it on a test machine: ZCC tray icon -> **Update Policy**,
   or **Logout -> Login**. **No reboot/reinstall** — the driver is unchanged
   (Packet Filter-Based), so this is a pure policy refresh, not a driver swap.

**Update after viewing the live Default Windows Policy (2026-08-20):** it is
**essentially stock** — all factory defaults, Groups/Users = None (it's the catch-all,
Rule Order 2), Forwarding Profile = Default. Notably there is **no ZPA on/off toggle in
the App Profile** (ZPA is enabled by the forwarding profile's Tunnel actions, already
done), which was the main risk. So a new Windows policy built from the Add-dialog
defaults matches the Default closely; the only deliberate change is Forwarding Profile ->
`LGB-ZPA-ONNET`. Still glance at the collapsed AUTHENTICATION/PASSWORDS/ADVANCED sections
to confirm they're default.

**Roll out test-user-first:** create the new Windows policy with **Users = a test
account only**, Rule Order above Default, Forwarding Profile `LGB-ZPA-ONNET`. Only that
user is affected (everyone else falls through to Default). Validate at LGB, then broaden.
Before broadening to all/LGB-group, check what the existing **Order-1** policy targets so
the broad policy doesn't shadow it.

**App Profile: CLONE the Default, do not hand-build.** The Default Windows App Profile
is read-only, and the "Add Windows Policy" dialog shows Zscaler *factory* defaults, which
are **not** this tenant's Default (ZPA-enablement, auth/IdP, hostname, posture, passwords
were all customized at setup). A wrong field here can break ZCC for assigned users (e.g.
factory default with ZPA disabled = no private access). Safe path: **Duplicate/Copy** the
Default Windows policy (row kebab/copy action) to get an editable clone with every setting
preserved, then change **only** the Forwarding Profile to `LGB-ZPA-ONNET`, set membership
+ order, Save. No clone action available -> replicate field-for-field from the read-only
Default view. For a cautious rollout, scope the clone's membership to a small LGB test
group first, then broaden.

**Blast radius is safe fleet-wide:** the added criteria only change behavior for devices
that *match* them (physically at LGB). Every other user stays off-trusted and tunnels
exactly as today. So it's fine to point a broad App Profile at the new profile.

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
