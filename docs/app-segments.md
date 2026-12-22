# ZPA application segments (phase 2b)

How internal apps are published to users through the App Connectors. Created via
`scripts/zpa-provision-gc-apps.sh` (idempotent) against the Gov tenant on
2026-06-25.

## aws-gc — gc.jetzero.aero

All gc apps run on the `aws-gc-app-con-grp` connectors via server group
`aws-gc-zpa-server-grp` (`72058199628316747`, dynamic). Originally published with
a broad `*.gc.jetzero.aero` all-ports wildcard; **restructured 2026-06-30 to
FQDN-based, per access group** (see "AWS GovCloud servers" below for the full
group model). The old `aws-gc-zpa-segment-grp` + `aws-gc-domain` wildcard were
> **Looking for "what is published and who can reach it"?** See
> [access-matrix.md](access-matrix.md) — generated from live ZPA state by
> `scripts/zpa-access-matrix.py`, so it never drifts. This file is the *why*:
> design rationale, shadowing traps, and troubleshooting history.

retired; `aws-gc-utility-win0-rdp` (`utility-win0.gc.jetzero.aero:3389`) moved to
the `jz-all-users` group.

### DNS
No ZPA-side DNS object is needed: the App Connectors resolve `gc.jetzero.aero`
via the VPC resolver, which forwards to the AWS Managed AD DNS through the
existing Route53 Resolver rule `jetzero-gc-forward` (→ `172.30.1.251`,
`172.30.11.31`). Verified: connector subnet resolves `utility-win0.gc.jetzero.aero`
→ `172.30.1.134`.

### Required AWS firewall change
`utility-win0` (`172.30.1.134`) is in the **TC VPC** (`172.30.0.0/16`), reached
from the connectors over **Transit Gateway** `tgw-001c831e829b71b6f`. Its SG
`tc_prod_sg` (`sg-0cdbe2eabbb0e6418`) did not allow the connector subnets, so we
added inbound TCP 3389 from `172.32.10.192/28` and `172.32.10.208/28` (rules
`sgr-08e655091bf0b8325`, `sgr-0c90166f369db34ad`). `tc_prod_sg` is **not**
managed by our CloudFormation — this is applied via CLI:
```
aws ec2 authorize-security-group-ingress --region us-gov-west-1 --group-id sg-0cdbe2eabbb0e6418 \
  --ip-permissions 'IpProtocol=tcp,FromPort=3389,ToPort=3389,IpRanges=[{CidrIp=172.32.10.192/28,Description=ZPA aws-gc connectors RDP},{CidrIp=172.32.10.208/28,Description=ZPA aws-gc connectors RDP}]'
```
Verified: from the connector subnet, `172.30.1.134:3389` and
`utility-win0.gc.jetzero.aero:3389` are both reachable (OPEN).

## lgb — specific apps (corp.jetzero.aero)

We chose **per-app (zero-trust)** for lgb rather than a broad `10.1.0.0/16` subnet
segment. A wide-open subnet behaves like a traditional VPN (reach anything in the
subnet); the per-app model publishes only the exact host+ports needed. `lgb-dcs-grp`
is a *static* server group (single server `lgb-dc1`), so a new **dynamic** server
group was created for these apps.

> **On-site direct access (2026-08-20):** all 12 LGB-local segments were set to
> `bypassType: ON_NET` — direct over the LAN when on the LGB trusted network, tunneled
> via ZPA off-site. See `docs/trusted-network-lgb.md` for the trusted-network detection
> config and the `domain.bypass.not.same` shared-domain constraint.

| Object | Name | ID | Detail |
|--------|------|----|--------|
| Segment group | `lgb-zpa-segment-grp` | `72058199628316751` | |
| Server group | `lgb-zpa-server-grp` | `72058199628316752` | `dynamicDiscovery=true`, bound to `lgb-pve-zpa-app-con-grp` (`72058199628316729`) |
| App segment | `lgb-pve0` | `72058199628316753` | `10.1.2.20` **and** `lgb-pve0.corp.jetzero.aero`, TCP 22/80/443 (user) |
| App segment | `lgb-ad-services` | `72058199628316755` | `corp.jetzero.aero` + `lgb-dc1.corp.jetzero.aero` — AD essential-6: TCP 53/88/135/389/445/464, UDP 53/88/389/464 |
| App segment | `lgb-help-web` | `72058199628316790` | `help.corp.jetzero.aero` TCP **80/443** — GLPI service desk. Moved to `lgb-jzusers-zpa-segment-grp` 2026-08-01, then to its **own** `lgb-glpi-zpa-segment-grp` 2026-08-11 (see below) |
| Segment group | `lgb-glpi-zpa-segment-grp` | `72058199628316807` | **GLPI only.** Split from the jzusers group 2026-08-11 so external service-desk users do not also get `lgb-homies-web` |
| Access rule | `Allow lgb-glpi-zpa-segment-grp` | `72058199628316808` | ALLOW to `Grp-ZPA-Access-JZUsers` **OR** `zpa-lgb-admin` **OR** `Grp-ZPA-External-GLPI` |
| Segment group | `lgb-dfs-zpa-segment-grp` | `72058199628316794` | DFS/SMB split out of the user group 2026-07-29 so it can be gated separately |
| App segment | `lgb-corp-ad-smb` | `72058199628316756` | **`*.corp.jetzero.aero`** TCP 53/88/135/389/**445**/464 + UDP 53/88/389/464 — SMB to corp file servers (DFS targets) **plus the AD port set** so DC-Locator/Kerberos reach referral targets (broadened 2026-08-26, was 445-only) |
| App segment | `lgb-dfs1-smb` | `72058199628316761` | exact `lgb-dfs1.corp.jetzero.aero` TCP **445** — DFS namespace server (un-shadows the wildcard) |
| Access rule | `Allow lgb-zpa-segment-grp` | `72058199628316754` | ALLOW to all authenticated users — now covers **`lgb-ad-services` only** (see the group move below) |
| Access rule | `Allow lgb-dfs-zpa-segment-grp` | `72058199628316795` | ALLOW **open** — deliberately all-auth during the DFS rollout |
| Access rule | `Allow lgb-dfs-zpa-segment-grp - groups` | `72058199628316796` | ALLOW to `Grp-ZPA-Access-JZUsers` **OR** `Grp-ZPA-LGB-DFSAccess` — staged, **inert** until the open rule above is deleted |
| Segment group | `lgb-jzusers-zpa-segment-grp` | `72058199628316799` | lgb apps for any JZ user — **born gated** (2026-08-01). Holds **`lgb-homies-web`**, **`lgb-chat-web`**, **`lgb-facilities-web`** and **`lgb-odoo-test-web`** (service-desk GLPI moved out 2026-08-11) |
| App segment | `lgb-homies-web` | `72058199628316800` | `homies.jetzero.aero` + `*.homies.jetzero.aero` + `10.1.130.60` TCP **80/443** — resolved by the lgb DNS servers (not a `corp.` name) |
| App segment | `lgb-chat-web` | `72058199628316830` | `chat.corp.jetzero.aero` TCP **80/443**, `bypassType: ON_NET` — chat app for all JZ users (2026-11-13). Exact FQDN, so it shadows the `*.corp.jetzero.aero` wildcard for this host (AD/SMB ports no longer apply to `chat`) |
| App segment | `lgb-facilities-web` | `72058199628316831` | `facilities.corp.jetzero.aero` (10.1.130.112) TCP **80/443**, `bypassType: ON_NET` — facilities GLPI instance for all JZ users (2026-11-30). Separate from the service-desk GLPI (`help.`, `lgb-glpi-zpa-segment-grp`), so `Grp-ZPA-External-GLPI` does **not** get it. Exact FQDN, shadows the `*.corp.jetzero.aero` wildcard for this host |
| App segment | `lgb-odoo-test-web` | `72058199628316832` | `odoo-test.corp.jetzero.aero` (10.1.130.113) TCP **80/443**, `bypassType: ON_NET` — Odoo test instance for all JZ users (2026-12-14). Exact FQDN, shadows the `*.corp.jetzero.aero` wildcard for this host |
| Access rule | `Allow lgb-jzusers-zpa-segment-grp` | `72058199628316801` | ALLOW to `Grp-ZPA-Access-JZUsers` **OR** `zpa-lgb-admin` — **enforced, not staged** |

### GLPI split into its own segment group for external users (2026-08-11)

`Grp-ZPA-External-GLPI` (`04147f89-3338-4853-ad8b-7e31bef94447`) needs GLPI —
`help.corp.jetzero.aero`, TCP 80/443, unchanged ports — and **nothing else**.

Adding it as an operand on the existing rule `...801` would have been one edit, but that rule
covers the whole `lgb-jzusers-zpa-segment-grp`, which also held **`lgb-homies-web`**. External
service-desk users would silently have gained `homies.jetzero.aero` too. **An app segment
belongs to exactly one segment group**, so scoping GLPI differently from homies requires a
separate group — the same reason the DFS apps were split out in July.

What was done, in this order so GLPI was never left without a matching rule:

1. Segment group `lgb-glpi-zpa-segment-grp` (`...807`) created.
2. Rule `Allow lgb-glpi-zpa-segment-grp` (`...808`, order 11) created on it, gated to
   `Grp-ZPA-Access-JZUsers` **OR** `zpa-lgb-admin` **OR** `Grp-ZPA-External-GLPI`.
3. `lgb-help-web` (`...790`) moved from `...799` into `...807`. Ports, domains and server
   group untouched.

Existing access is preserved exactly: JZ users and lgb admins reach GLPI as before, and
`lgb-homies-web` remains in `...799` under rule `...801` with its gating unchanged.
`zpa-lgb-admin` is OR'd in explicitly per the no-inheritance convention — admins do not
inherit user access.

⚠️ **Two things to confirm outside ZPA for the external users:**
- **The group must be a security group.** Under `groupMembershipClaims: SecurityGroup` an M365
  or distribution group is never emitted and this rule would never match — the same trap that
  cost a same-day revert on rule `...769`. Verify `securityEnabled: true` and not
  `groupTypes: ["Unified"]`.
- **They must be able to log into ZPA at all.** If the enterprise app requires assignment,
  external users additionally need app assignment — that is what `Grp-ZPA-Access-ExternalUsers`
  (`90378717-…`) exists for. Membership in `Grp-ZPA-External-GLPI` grants the *service*, not
  the ability to authenticate.

### FSx ONTAP SMB (`gc-fsxtank0-smb`) — resolved: it was group membership, not the network
`net use \\fsxtank0.gc.jetzero.aero\pub0` failed for an engineer with **error 64**
("network name no longer available"), and `net view` gave **error 53**. We chased
several network theories (SMB Multichannel, MTU, DNS/Kerberos, DC-locator) — **all
wrong.** The definitive diagnosis came from the **ZPA Access Log**, which showed:

```
status:          BRK_MT_SETUP_FAIL_NO_POLICY_FOUND
domain:          fsxtank0.gc.jetzero.aero
applicationName: gc-fsxtank0-smb   (app segment matched)
connectorName:   Unavailable        (never reached a connector)
```

`NO_POLICY_FOUND` = ZPA matched the app segment but **no Access Policy rule
permitted the user**, so the broker closed the flow **before it ever touched a
connector**. Root cause: the user was **not a member of `NX_TC_Security`**, the
Entra group the engineers rule (`...769`) is gated to — so the SAML groups claim
didn't carry it and the rule denied. (Everything the client saw — "can't find",
error 64/53, the odd `100.64.x.x` ping — was downstream of that policy deny; the
`100.64` IP is just ZPA's synthetic IP, i.e. interception working normally.)

**Fix:** add the user to `NX_TC_Security` (and ensure the group is *assigned* to the
Zscaler ZPA app in Entra), then ZCC **Logout → Login** to mint a fresh SAML
assertion. Verified working 2026-06-30. Segment reverted to a clean
`fsxtank0.gc.jetzero.aero:445` (the LIF-IP / all-ports experiments were removed).

See [troubleshooting.md](troubleshooting.md) for the full method and the ZPA
status-code cheat-sheet — **the lesson: read the ZPA Access Log status first;
`BRK_MT_SETUP_FAIL_NO_POLICY_FOUND` is a policy/identity problem, never a network
one.**

### AD / DFS / SMB design notes
- **DFS is a domain-based namespace** (`\\corp.jetzero.aero\…`). The client gets a referral from a DC → namespace server (`lgb-dfs1`) → file target (`lgb-nas0`, `10.1.10.18` *(changes)*). So we publish: `corp.jetzero.aero` + the DC (`lgb-ad-services`) and **all** corp file targets via the **`*.corp.jetzero.aero` wildcard** (`lgb-corp-ad-smb`) — IP-churn-proof.
- **The wildcard must carry the AD port set, not just 445 (fixed 2026-08-26).** Off-net, opening a DFS link (corp namespace -> `lgb-dfs1` -> `lgb-nas0`) failed with *“The system cannot contact a domain controller to service the authentication request.”* Reaching the target (`lgb-nas0`) needs a fresh Kerberos ticket, so the client runs **DC-Locator** — SRV / `_msdcs.corp.jetzero.aero` lookups and a **CLDAP (UDP 389)** ping to the DC. Those names sit under `*.corp.jetzero.aero`, which carried **445 only**, so 88/389/464 were unreachable for every corp name except the two exact ones (`corp.jetzero.aero`, `lgb-dc1`). Listing `lgb-dfs1` still worked off a cached ticket; the second hop forced a new one and exposed the gap. Fix: `lgb-corp-ad-smb` (`...756`) now carries TCP 53/88/135/389/445/464 + UDP 53/88/389/464, mirroring `lgb-ad-services`. Exact `lgb-dc1`/`lgb-dfs1` segments still win most-specific for those hosts; the wildcard now covers `_msdcs`, any additional DC, and any referral target. Same all-auth rule (order 8) — no gating change.
- **Most-specific-match shadowing gotcha (real one we hit):** the DFS referral for `\\corp.jetzero.aero\share` is FQDN (`\\LGB-DFS1.CORP.JETZERO.AERO\Share`), so the namespace server is `lgb-dfs1`. But `lgb-dfs1` already had an **exact-FQDN** segment (`LGB-DFS1-RDP`, 3389 only); ZPA matches the most-specific domain segment, so SMB **445** to `lgb-dfs1` was shadowed out (the `*.corp:445` wildcard is less specific and didn't apply). `lgb-nas0` worked only because it had no exact segment. Fix: an **exact** `lgb-dfs1-smb` (`...761`, `lgb-dfs1.corp.jetzero.aero:445`) in the user group. **Lesson:** if an FQDN has any exact segment, every port you need for that FQDN must be on an exact segment too — the wildcard won't backfill it.
- **DFS short-name referral gotcha:** referrals currently return `\\lgb-nas0\…` (no domain). Fix on the AD side by re-adding the DFS **folder targets** as FQDNs (`\\lgb-nas0.corp.jetzero.aero\…`) and removing the short ones — **no namespace recreation needed**. On **domain-joined** clients the `corp.jetzero.aero` DNS suffix is already appended, so short referrals often resolve to the FQDN and hit the wildcard anyway.
- **DNS search suffix** (for non-domain-joined clients) is a **Zscaler Client Connector** App-Profile setting (ZCC/Mobile portal), *not* a ZPA-API/app-segment setting.
- **NetBIOS `\\jz\` — confirmed not workable, test segment removed.** ZPA has no NetBIOS/WINS path and the bare `jz` single label doesn't resolve (`nslookup jz` = NXDOMAIN), so `\\jz\share` fails even though `\\corp.jetzero.aero\share` works. Standardize users on the FQDN path (push via GPO/login-script drive mapping). Only way to make `\\jz\` resolve would be an AD-DNS **GlobalNames Zone** entry for `jz` → a DC — secondary to just using the FQDN.

### Admin vs user structure (gating staged, not yet enforced)
Structure is now in place so enforcing admin-only later is a **one-line change to a single rule** (add a SAML `groups` condition). There are **no users provisioned** yet, so the open rules expose nothing today.

| Segment group | ID | Apps | Access rule (today) | Later |
|---------------|----|------|---------------------|-------|
| `lgb-zpa-segment-grp` (user) | `72058199628316751` | `lgb-ad-services`, `lgb-corp-smb`, `lgb-dfs1-smb` | `Allow lgb-zpa-segment-grp` (`...754`) — all auth | keep (users) |
| `lgb-admin-zpa-segment-grp` (admin) | `72058199628316758` | `LGB-DFS1-RDP` (3389), `lgb-pve0` (22/80/443/**8006**), `lgb-pve-nodes-web` (`...797`, **8006**, `lgb-pve1`/`lgb-pve2`), `lgb-dc1-rdp` (3389, `lgb-dc1.corp.jetzero.aero`/`10.1.130.10`), `lgb-winutil0-rdp` (`...774`, 3389, `lgb-winutil0.corp.jetzero.aero` — FQDN only), `lgb-pv-deb0-ssh` (`...798`, 22, `10.1.130.100` + `pv-deb0.corp.jetzero.aero`) | `Allow lgb-admin-zpa-segment-grp` (`72058199628316759`) — gated to `zpa-lgb-admin` | ✅ gated |

To enforce admin-only later, add an identity operand to rule `72058199628316759`:
`{"objectType":"SAML","lhs":"72058199628316728","rhs":"<admin Entra group Object ID>"}`.

Notes:
- `lgb-pve0` (Proxmox mgmt) is now in the **admin** group alongside `LGB-DFS1-RDP`.
- **Proxmox web UI, 8006 (2026-07-30):** added TCP **8006** to `lgb-pve0` and created
  `lgb-pve-nodes-web` (`...797`) for `lgb-pve1` / `lgb-pve2` on 8006. Split across two
  segments on purpose — `lgb-pve0` already had an exact-FQDN segment, so its 8006 **must**
  live there (most-specific-match shadowing); `lgb-pve1`/`lgb-pve2` have no other segment,
  so one shared segment covers both. `lgb-pve1`/`lgb-pve2` are **FQDN-only** — no IPs known
  from this account, and like `lgb-pve0` the names only work once registered in the lgb AD
  DNS. Deliberately scoped to 8006 only: `lgb-pve1`/`lgb-pve2` get **no** SSH/80/443, unlike
  `lgb-pve0`. Consolidate into one segment if cluster-wide SSH is wanted.
- **`lgb-pv-deb0-ssh` (`...798`, 2026-07-30):** TCP 22 to **`10.1.130.100`** and
  **`pv-deb0.corp.jetzero.aero`** (name confirmed by the lgb admin), admin-only. IP works
  immediately; the name works once it's registered in the lgb AD DNS.
  ⚠️ **This host now has an exact-FQDN segment, so `*.corp.jetzero.aero:445`
  (`lgb-corp-smb`) no longer applies to it** — the wildcard does not backfill ports for an
  FQDN that has an exact segment. If `pv-deb0` is ever an SMB/DFS file target, add **445**
  to this segment; it will not fall through to the wildcard.
- **`lgb-homies-web` (`...800`, 2026-08-01):** TCP **80/443** to **`10.1.130.60`**,
  **`homies.jetzero.aero`** and **`*.homies.jetzero.aero`**, on the lgb connectors (`lgb-zpa-server-grp` → dynamic →
  `lgb-pve-zpa-app-con-grp`). Put in a **new** `lgb-jzusers-zpa-segment-grp` (`...799`)
  rather than `lgb-zpa-segment-grp`, because that group's rule (`...754`) is still open to
  all authenticated users — which includes `Grp-ZPA-Access-ExternalUsers`. The new group's
  rule (`...801`) is gated to `Grp-ZPA-Access-JZUsers` from day one, so "JZ users only"
  is actually enforced. This group is also the natural destination for `lgb-help-web` when
  the open lgb user rule is retired.
  **The name is deliberately `homies.jetzero.aero`, not a `corp.` name** — unlike every
  other lgb host published here. It is NXDOMAIN in *public* DNS, but the **lgb DNS servers
  hold records for it** (confirmed by the lgb admin, 2026-08-01) and the connectors resolve
  against those, so by-name access works without waiting on anything. The IP is published
  alongside as the usual fallback.
  **Wildcard:** `*.homies.jetzero.aero` is on the **same segment** — same host
  (`10.1.130.60`), same 80/443. Keeping the apex and the wildcard together means there is
  no most-specific-match shadowing between them. If a port is added later it must be added
  **here**; and any exact `<name>.homies.jetzero.aero` segment created elsewhere would take
  precedence for that name and would have to carry its own full port list.
- **`lgb-help-web` moved into `lgb-jzusers-zpa-segment-grp` (2026-08-01).** GLPI was the one
  app in `lgb-zpa-segment-grp` that is a *service for users* rather than AD plumbing, and
  that group's rule (`...754`) is open to all authenticated — including
  `Grp-ZPA-Access-ExternalUsers`. It is now under the gated rule `...801`, so GLPI requires
  `Grp-ZPA-Access-JZUsers` membership. `lgb-zpa-segment-grp` is left holding
  **`lgb-ad-services` only**, which is open by design (AD auth/DNS/DFS referral must work
  for anyone ZPA lets on at all).
  **This is a live access change, not a staging one.** Anyone who reaches GLPI today but is
  not in `Grp-ZPA-Access-JZUsers` loses it, and will fail with
  `BRK_MT_SETUP_FAIL_NO_POLICY_FOUND`. All three gating conditions apply — group
  membership, the group **assigned to the Zscaler ZPA app** in Entra, and a ZCC
  **Logout → Login** so the fresh SAML assertion carries the claim.
- **ZPA has no partial-label wildcard.** `lgb-pve*.corp.jetzero.aero` is not expressible —
  wildcards only work at a label boundary (`*.corp.jetzero.aero`), and that wildcard is
  already taken by `lgb-corp-smb` on 445. Each Proxmox node must be listed by FQDN.
- **To type short names** (`https://lgb-pve1:8006` instead of the FQDN), set the DNS search
  domain `corp.jetzero.aero` in the **Zscaler Client Connector App Profile** (ZCC/Mobile
  portal). That is a ZCC setting, **not** a ZPA API/app-segment setting — it cannot be done
  from this repo. The client appends the suffix before resolving, so the existing FQDN
  segments match unchanged.
- **`LGB-DFS1-RDP` fix (2026-06-30):** it was bound to the **static** `lgb-dcs-grp`, whose only server is `lgb-dc1` (`10.1.130.10`) — so RDP to `lgb-dfs1` was actually landing on the **DC**. Rebound to the dynamic `lgb-zpa-server-grp` and added the correct IP **`10.1.130.108`** (`lgb-dfs1`'s real address) to its domains. `lgb-dcs-grp` (`72058199628316733`) + server object `lgb-dc1` (`...734`, `10.1.130.10`) are now **unused** — candidate cleanup (kept in case the lgb team wants a DC static group).
- Moving `LGB-DFS1-RDP` out left the default **`Internal Application Group`** (`72058199628316676`) **empty**. Its rule `Allow Internal Application Group` (`72058199628316678`) still grants `aws-lz-zpa-segment-grp` (`703`), so don't delete the group/rule without first trimming that operand. Candidate for a later tidy-up.

**Defined by IP and FQDN on purpose:** the IP (`10.1.2.20`) works immediately; the
FQDN (`lgb-pve0.corp.jetzero.aero`) starts working once it's registered in the lgb
AD DNS (`lgb-dc1` = `10.1.130.10`) — no rework needed.

> ⚠️ **Unverified from this account** (the lgb network / `lgb-pve` connectors are
> not in this GovCloud account, so unlike gc this couldn't be tested here):
> - whether `lgb-pve0.corp.jetzero.aero` is registered in the lgb DNS;
> - whether the `lgb-pve` connectors can route to `10.1.2.20` and its host firewall
>   allows them on 22/80/443.
> The lgb admin should confirm both.

> ⚠️ **Access scope:** `lgb-pve0` looks like a **Proxmox VE hypervisor** management
> interface (ssh/web). It's currently open to **all authenticated users** to match
> the existing pattern. If it should be **admin-only**, that's the trigger to wire
> Entra group-based policy (SAML `groups` claim, attr `72058199628316728`) and
> re-gate this rule — see "Admin vs user access" below.

## Access gating — Entra groups

Group-scoped via the `Microsoft` USER IdP (`72058199628316717`) **groups** SAML
attribute `72058199628316728` (no SCIM). Rule condition = `(APP_GROUP)` **AND**
`{objectType:SAML, lhs:72058199628316728, rhs:<group Object ID/GUID>}`.

| Rule (segment group) | Entra group (Object ID) | Status |
|----------------------|-------------------------|--------|
| engineers (`gc-engineers-zpa-segment-grp`) | `NX_TC_Security` (`043c783a-9c23-4aac-8ddb-daf1a16a7d9b`) **OR** `Engineers_Security` (`40331db6-1610-44dc-8d62-7d570d834276`) | ✅ gated 2026-06-30, second group added 2026-08-07 |
| gc-admin (`gc-admin-zpa-segment-grp`) | `zpa-gc-admin` (`a1fac989-d432-41b2-a5a1-155e18b3ad1f`) | ✅ gated 2026-06-30 |
| lgb-admin (`lgb-admin-zpa-segment-grp`) | `zpa-lgb-admin` (`96e38cc3-e263-4edc-b99f-d26245bd9577`) | ✅ gated 2026-06-30 |
| lgb DFS (`lgb-dfs-zpa-segment-grp`) | `Grp-ZPA-Access-JZUsers` **OR** `Grp-ZPA-LGB-DFSAccess` | ⏸ rule built (`...796`) but **inert** — the open rule `...795` still wins. Delete `...795` to enforce, **after** the DFS rollout. |
| lgb JZ users (`lgb-jzusers-zpa-segment-grp` — homies + help) | `Grp-ZPA-Access-JZUsers` (`7d5ac633-053d-4eb9-b95d-c8843a370a42`) **OR** `zpa-lgb-admin` (`96e38cc3-e263-4edc-b99f-d26245bd9577`) | gated + enforced 2026-08-01 (rule `...801`) — no open rule was ever created for this group |
| lgb users (`lgb-zpa-segment-grp` — AD only) | — (open / all authenticated) | open by design: AD auth/DNS/DFS referral. `lgb-help-web` moved out to the gated group 2026-08-01 |
| jz-all-users (`jz-all-users-zpa-segment-grp`) | should be `Grp-ZPA-Access-JZUsers` | ⏳ still open / all authenticated |

### `Engineers_Security` added to the engineers rule (2026-08-07)

`Engineers_Security` (`40331db6-1610-44dc-8d62-7d570d834276`) is an **OR** peer of
`NX_TC_Security` on rule `...769`, so its members get **everything** the engineers group has:
`gc-teamcenter`, `gc-license-servers` (incl. `jz-lic`), `gc-fsxtank0-smb`, `gc-teamworkcloud`.

One rule change was sufficient because `NX_TC_Security` is referenced by **exactly one** rule
— verified across the whole ACCESS_POLICY set. Structure is unchanged: rule operator stays
`AND` (app-group AND identity), with the two groups `OR` peers *inside* the identity
condition, matching `Allow lgb-jzusers-zpa-segment-grp` (`...801`).

#### Why it replaced `Engineering` (`a5f4a1b9`) — a group that could never have matched

`a5f4a1b9` was added first, then **removed the same day**. It is an **M365 (Unified)** group,
and the ZPA app's `groupMembershipClaims` is **`SecurityGroup`** — which emits security groups
only. An M365 group never appears in the assertion, so that operand was **permanently
unmatchable**: it looked correct in both Entra and ZPA and would have granted nothing, forever.

`Engineers_Security` is a purpose-built **security** group populated with the members of the
engineering M365 groups, which is what makes it work under the current claim scope. Chosen
over the alternatives on blast radius: no Attributes & Claims change, no app-assignment
sequence, and no widening of who can log into ZPA. See
[entra-appgroup-migration.md](entra-appgroup-migration.md) for the option comparison. The
`ApplicationGroup` migration described there is **rejected — do not do it** (decision D10);
the >150-group overage it would have fixed is an accepted risk, documented in
[troubleshooting.md](troubleshooting.md).

**Lesson worth generalising:** before gating on a group, confirm it is `securityEnabled` and
not `groupTypes: ["Unified"]`. A wrong-type operand fails silently and looks like a working
config. Mail-enabled *security* groups are fine; pure M365 and distribution groups are not.

Members need only a ZCC **Logout → Login** — no app assignment is required, since the claim
scope is `SecurityGroup`.

### Entra group inventory (Object IDs, confirmed 2026-07-29)

> **The names in this table are correct; ZPA's SCIM records disagree with some of them.**
> A SCIM group's name in ZPA is what the group was called when it was *provisioned* and does
> not follow a later rename in Entra. Confirmed 2026-08-07: `7d5ac633` is
> `Grp-ZPA-Access-JZUsers` in Entra — the "All JZ users" group — while ZPA's SCIM record
> still reads `Grp-JZ-ZScalerUsers`. Rules match on **Object ID**, never on name, so this is
> cosmetic; but treat **Entra** as authoritative for names and this table as the reference.
> [access-matrix.md](access-matrix.md) now flags any such disagreement in a dedicated column.


**All names below confirmed against the Entra group list 2026-08-07.**

| Group | Object ID | Type | Purpose |
|-------|-----------|------|---------|
| `Grp-ZPA-Access-JZUsers` | `7d5ac633-053d-4eb9-b95d-c8843a370a42` | Security | **The "All JZ users" group.** Grants JZ users access to ZPA at all; membership ⇒ every "any JZ user" service |
| `Grp-ZPA-Access-ExternalUsers` | `90378717-d607-4f2c-b0a6-d66c0004ed82` | Security | Lets non-JZ users onto ZPA but grants **no** services — intentionally has **no ZPA rule**; Entra app-assignment only |
| `Grp-ZPA-LGB-DFSAccess` | `1dc0148f-4ee3-4443-b2c2-1a084c000c4d` | Security | Explicit DFS/SMB grant, mainly for non-JZ users (JZ users get it via JZUsers) |
| `Grp-ZPA-Access-IT` | `e3fe58f8-6e11-4b38-aad0-5a32571c0838` | Security | **Still mapped to no ZPA rule — grants nothing today.** See "IT access" below |
| `zpa-gc-admin` | `a1fac989-d432-41b2-a5a1-155e18b3ad1f` | Security | gc admin |
| `zpa-lgb-admin` | `96e38cc3-e263-4edc-b99f-d26245bd9577` | Security | lgb admin |
| `NX_TC_Security` | `043c783a-9c23-4aac-8ddb-daf1a16a7d9b` | Security | **Engineers — this is the one rule `...769` gates on** |
| `NX/TC Users` | `3bc59318-ad5a-473a-8fa0-e6e4fb81ab9e` | **Distribution** | Same members as `NX_TC_Security`. ⚠️ **Never gate on this** — see below |
| `Engineers_Security` | `40331db6-1610-44dc-8d62-7d570d834276` | Security | **On rule `...769`** as an OR peer of `NX_TC_Security`. Purpose-built security group holding the members of the engineering **M365** groups |
| ~~`Engineering`~~ | `a5f4a1b9-484d-4224-a734-e402e2a716fe` | M365 | ⚠️ **Superseded, referenced by nothing.** Briefly on rule `...769` (2026-08-07) before being replaced — see below |

⚠️ **Two NX/TC groups exist — the rule uses the security one, which is correct.**
`NX/TC Users` (`3bc59318`) is a **distribution** group holding the same members as
`NX_TC_Security` (`043c783a`). Rule `...769` gates on `043c783a`. Keep it that way: a
distribution group is not a security group, so it is **absent from a "Security groups" SAML
claim** and gating on it would match nobody (or break if the claim scope is ever narrowed).
The distribution group is recorded here only so nobody swaps it in by mistake.

### IT access — `Grp-ZPA-Access-IT` grants nothing yet

ZPA has no inheritance (see "Admins do not inherit user access" above), and **nesting
`Grp-ZPA-Access-IT` inside `Grp-ZPA-Access-JZUsers` will not work** for the same reason
nesting fails for admins: the SAML claim carries **direct** memberships only, so an IT user
would never present `7d5ac633`.

So "IT automatically gets what JZ users get" has to be one of:

1. **OR `Grp-ZPA-Access-IT` into every JZUsers-gated rule** — the same convention already used
   for `zpa-lgb-admin` on `...801`. Today that means `...801` and `...796`; also `...771` and
   `...795`→`...796` when their gating is enforced. Keeps one Entra group per role with no
   duplicated membership, at the cost of remembering the OR on every future gated rule.
2. **Put IT users in `Grp-ZPA-Access-JZUsers` as direct members too** — zero ZPA changes, now
   or ever, and every future JZUsers-gated rule covers them automatically. Cost: membership
   lives in two places, so removing someone from IT does not remove their JZ-user access.

> ⚠️ The "user" rules are still **open to all authenticated**, i.e. anyone assigned to the
> ZPA app in Entra — which includes `Grp-ZPA-Access-ExternalUsers`. Until the open rules
> are removed, external users can reach the lgb AD services, the DFS/SMB apps and the gc
> AD services. This is a deliberate hold during the DFS rollout, **not** the end state.

### Admins do not inherit user access — you have to say so on every rule

ZPA has **no group nesting and no policy inheritance**, and an app segment belongs to
**exactly one** segment group, so "admins also get the user apps" cannot be done by putting
a segment in two groups. It is expressed as an extra SAML operand OR'd into the identity
condition of the *user* rule. Done on rule `...801` (2026-08-01): admins
(`zpa-lgb-admin`) reach `lgb-homies-web` / `lgb-help-web` without JZUsers membership.

**Convention going forward:** every user-facing rule that gets gated needs the matching
admin group OR'd in, or admins silently lose access to ordinary user apps. Still to do
whenever their gating is enforced: `...796` (lgb DFS) and `...771` (jz-all-users).

**Do not try to do this by nesting the groups in Entra.** The SAML groups claim emits
**direct** memberships only — nested group membership is not transitive in the assertion —
so an admin would never carry `Grp-ZPA-Access-JZUsers` and the rule would not match. It
looks correct in Entra and fails in ZPA.

### The Entra app and its groups claim (confirmed from the manifest 2026-08-07)

The enterprise app ZPA authenticates users against is **`Zscaler Private Access (ZPA)`**
(appId `2a045b1b-5f31-40c6-96b2-a9708fc27552`). Identified unambiguously by its identifier
URI, which embeds the ZPA **USER** IdP ID:
`https://samlsp.zpagov.us/auth/metadata/72058199628316717`.

> Do not confuse it with **`ZScaler ZIA SSO`** (`zscalergov.net`,
> `login.zscalergov.net/sfc_sso`), a separate app for Internet Access. That one emits its
> groups claim as **`cloud_displayname`**, so if ZPA ever pointed at it every rule here
> would fail — they all match Object IDs, not names.

| Setting | Value | Consequence |
|---|---|---|
| `groupMembershipClaims` | **`SecurityGroup`** | **Membership alone is sufficient.** A security group appears in the claim without being assigned to the app |
| `optionalClaims` | `null` | Groups are emitted as **Object IDs (GUIDs)**, which is what every rule matches |
| Group types emitted | security groups only | **Distribution groups are excluded** — hence `NX/TC Users` (`3bc59318`) can never gate anything |

**This corrects an earlier claim in these docs.** They previously stated the claim was
scoped to "Groups assigned to the application". It is not — it is `SecurityGroup`. So
per-group app assignment is **not** a precondition for gating, and a new group (e.g.
`Engineering`) needs only membership plus a fresh login.

App assignment is still a separate, real control: if the enterprise app has *"User
assignment required"* set, it governs **who can use ZPA at all**. That is not the same thing
as whether a group lands in the claim, and the two were previously conflated here.

⚠️ **The >150-group overage is NOT mitigated.** These docs claimed the assigned-groups
scoping avoided it. Under `SecurityGroup`, *every* security group a user belongs to is
emitted, so any user over the SAML limit gets a Graph **link** instead of the group list.
ZPA cannot follow it, so gating fails **silently** for that user while working for everyone
else. If that ever appears, the fixes are to switch to `ApplicationGroup` (and assign every
gating group) or to configure group filtering on the claim.

> ⚠️ **Gating gotcha (cost us the fsxtank0 saga, 2026-06-30):** for a gated rule to
> match, **two** things must both be true — (1) the user is a **member** of the Entra
> **security** group, and (2) the user has **re-authenticated** since the change (ZCC
> Logout → Login) so the group is in the SAML assertion. Miss either and the rule denies
> with `BRK_MT_SETUP_FAIL_NO_POLICY_FOUND` — see [troubleshooting.md](troubleshooting.md).
>
> Revised 2026-08-07: this used to list a third condition, "the group is assigned to the
> ZPA app". That is **not** required — the app's `groupMembershipClaims` is `SecurityGroup`,
> not `ApplicationGroup`, so membership alone puts a security group in the claim. App
> assignment separately controls who may use ZPA at all; it is not a claim precondition.

## AWS GovCloud servers — gc-admin / engineers / jz-all-users (2026-06-30)

User-group-based access to GovCloud EC2 (general-vpc + TC VPC, reached via the
aws-gc connectors over TGW). **FQDN-based** so name access (`prd` /
`prd.gc.jetzero.aero`) maps to the right group (restructure 2026-06-30; the broad
all-ports wildcard was retired). All bound to `aws-gc-zpa-server-grp` (`...747`).

| Segment group | ID | App segment | Targets | Ports | Access rule (open) |
|---------------|----|-------------|---------|-------|--------------------|
| `gc-admin-zpa-segment-grp` | `...762` | `gc-admin-rdp-ssh` (`...765`) | `172.30.0.0/16` + `172.32.0.0/20` — **by IP** | TCP 22, 3389 | `Allow gc-admin-...` (`...768`) |
| | | `gc-admin-rdp-ssh-byname` (`...770`) | `*.gc.jetzero.aero` — **by name** | TCP 22, 3389 | (same rule) |
| | | `aws-gc-utility-win0-rdp` (`...749`) | `utility-win0.gc.jetzero.aero` (**admin-only**) | TCP 3389 | (same rule) |
| `gc-engineers-zpa-segment-grp` | `...763` | `gc-license-servers` (`...766`) | `jz-lic` / `tc-glo` / `tc-lic`.gc.jetzero.aero (jz-lic folded back in 2026-12-22, dynamic discovery) | **all** TCP+UDP | `Allow gc-engineers-...` (`...769`) |
| | | `gc-teamcenter` (`...767`) | `prd` / `sandbox` / `dev1` / `acp`.gc.jetzero.aero | TCP 80, 443, 3000, 4544, 8080 | (same rule) |
| | | `gc-fsxtank0-smb` (`...772`) | `fsxtank0.gc.jetzero.aero` (FSx ONTAP SVM SMB LIF `172.30.1.193`) | TCP 445 | (same rule) |
| | | `gc-teamworkcloud` (`...793`) | `teamworkcloud.jetzero.aero` + `172.30.1.228` (`jetzeroteamworkcloud`) | TCP 3579, 8111, 8443, 10002 | (same rule) |
| | | `gc-cadenas` (`...809`) | `cadenas.gc.jetzero.aero` → `CADENAS` `172.30.1.98` (TC VPC) | TCP 80, 443, 445, 2004, 9020-9023 | (same rule) |
| | | `gc-capital-essentials` (`...811`) | `capital-essentials.gc.jetzero.aero` + `172.30.1.45` (`CapitalManagerEssentials`, TC VPC) | TCP 135, 49152-65535 (**RPC/DCOM, experimental**) | (same rule) |
| `jz-all-users-zpa-segment-grp` | `...764` | `gc-ad-services` (`...773`) | `gc.jetzero.aero` + `*.gc.jetzero.aero` — gc AD/DC (Kerberos/LDAP/locator) | TCP 53/88/135/389/464, UDP 53/88/389/464 | `Allow jz-all-users-...` (`...771`) |
| | | `gc-map-web` (`...791`) | `map.gc.jetzero.aero` → `map-web` `172.32.8.67` | TCP 80, 443 | (same rule) |
| | | `gc-ctb-web` (`...792`) | `ctb.gc.jetzero.aero` → internal ALB `ctb-frontend-private` (`172.32.10.27/.56`) | TCP 80, 443 | (same rule) |
| | | `gc-portal-web` (`...802`) | `portal.gc.jetzero.aero` → `linux0` `172.30.1.183` (TC VPC) | TCP 5000, 5001, 5050, 8080 | (same rule) |
| | | `gc-ctb-dev-web` (`...803`) | `internal-ctb-dev-frontend-private-1131377327.us-gov-west-1.elb.amazonaws.com` → internal ALB `ctb-dev-frontend-private` (`172.32.10.165/.90`) | TCP 80 | (same rule) |

### `gc-ctb-dev-web` — CTB dev frontend by raw ALB name (2026-08-06)
Requested as `http://internal-ctb-dev-frontend-private-1131377327.us-gov-west-1.elb.amazonaws.com/parts-management`
for all JZ users. Published as the **host on TCP 80** — the ALB has a single
**HTTP :80** listener, no 443.

⚠️ **ZPA cannot scope an app segment to a URL path.** Segments are host+port, so
publishing this grants the **whole** CTB dev frontend, not just `/parts-management`.
That distinction is moot here anyway: `/` and `/parts-management` both return the
same 815-byte `<title>Jetzero</title>` index, i.e. it is a single-page app and
`/parts-management` is a client-side route. Path-level restriction would need a
reverse proxy or app-level authz, not ZPA.

**No SG change needed.** The ALB SG (`sg-0c5952760814a55ab`) already allows TCP 80
from `172.32.0.0/16` and `172.30.0.0/16`; both connector `/28`s are inside the former.
The ALB is in **general-vpc**, the same VPC as the connectors, so this path is local
VPC routing — no TGW hop, unlike the TC-VPC services.

**Published by ALB name only, not by IP:** ALB addresses rotate, and an exact-IP
segment would shadow `gc-admin-rdp-ssh` (`...765`, `172.32.0.0/20` on 22/3389) for
whichever IPs it currently holds. Worth giving this a friendly CNAME
(e.g. `ctb-dev.gc.jetzero.aero`) and republishing on that name — the raw ELB name is
unpleasant to type and changes if the ALB is ever recreated.

### `gc-portal-web` — three dashboards on non-standard ports (2026-08-06)
`portal.gc.jetzero.aero` resolves to **`172.30.1.183`**, which is the instance tagged
**`linux0`** (`i-009987e5e35ef71c8`, TC VPC, `tc_test_sg`) — i.e. the host previously listed
under "pending Tier-4, ports TBD" is the portal. Scanned from `utility-win0` (same subnet):

| Port | State | What answers |
|---|---|---|
| **5000** | open | HTTP 200, title *Dashboard - License Poll…* |
| **5001** | added 2026-08-20 | published by request (all JZ users); not in the 2026-08-06 scan — presumed a newly-stood-up service on `linux0` |
| **5050** | open | HTTP, `Werkzeug/3.0.1 Python/3.9.23`, 302 → `/login` |
| **8080** | open | HTTP 200, title *Dashboard* |
| 8000 | closed | the "maybe 8000" guess — nothing listening |
| 80 / 443 / 3000 / 8443 | closed | — |

All three are **plain HTTP** — a TLS handshake on 5050 fails with "unexpected packet
format", and `https://` fails on all three. So no 443 was published (unlike map/ctb, where
443 was pre-published for future TLS; here TLS would land on these same non-standard ports).

**No SG change was needed.** `tc_test_sg` (`sg-0a337e8b1b7270905`) already has an
**all-protocols** ingress rule from `172.30.0.0/16` **and** `172.32.0.0/20`, and both
connector `/28`s fall inside the latter — so every port on this host is already reachable
from the connectors. That same rule is why scanning from `utility-win0` (`172.30.1.134`)
is a faithful proxy for the connector path.

⚠️ **Published by FQDN only, deliberately.** Adding `172.30.1.183` to this segment would
make it an exact-IP segment and **shadow `gc-admin-rdp-ssh` (`...765`, `172.30.0.0/16` on
22/3389)** for this host, silently removing admin RDP/SSH-by-IP to `linux0`. Name-only
avoids that. See the most-specific-match note below for the by-name consequence.

**map / ctb are HTTP-only today.** `map-web` listens on **80** only (no 443), and the
`ctb-frontend-private` ALB has a single **HTTP :80** listener. 443 is published on
both segments anyway so nothing needs re-publishing when TLS is added — until then
443 just gets connection-refused.

### `gc-cadenas` — CADENAS PARTsolutions (2026-08-19)
`cadenas.gc.jetzero.aero` → **`172.30.1.98`**, the instance tagged **`CADENAS`**
(`i-08824a28abf3a0b36`, r5.xlarge, Windows + SQL Server Standard, TC VPC,
`subnet-0853e3c664a6f4ef5`, `tc_prod_sg`). Published into
`gc-engineers-zpa-segment-grp` (`...763`), so it inherits rule `...769` —
**`NX_TC_Security` OR `Engineers_Security`**. No new rule was needed.

| Port | Process | What it is | Verified listening |
|------|---------|------------|--------------------|
| 80, 443 | System (`http.sys`) | Web frontend / IIS | yes |
| 445 | System | SMB — the `CADENAS_DATA` share | yes |
| 2004 | `cnsmaster` | CADENAS license server | yes |
| 9020-9023 | `pappserver` | PARTapplicationServer | yes |

All eight ports confirmed open from `utility-win0` (`172.30.1.134`, same subnet) on
2026-08-19, and DNS resolves correctly: `cadenas.gc.jetzero.aero -> 172.30.1.98`. No
split-horizon problem here, unlike Teamwork Cloud.

**AWS firewall change applied (2026-08-19) — via the reusable SG, not by widening
`tc_prod_sg`.** `tc_prod_sg` (`sg-0cdbe2eabbb0e6418`) already allowed the connector
`/28`s on 80/443/445/3000/3389/4544/8080 from the 2026-06-30 restructure, but **not**
2004 or 9020-9023. CADENAS is therefore the **first consumer of
`zpa-connector-access-tc`** (`sg-0e5f07e276529a6b6`, stack `zpa-target-access-tc`,
deployed 2026-08-19 — see the section below):

```
eni-05975176a5afe1442  ->  tc_prod_sg  +  zpa-connector-access-tc
```

The SG allows all TCP+UDP from both connector `/28`s, so every CADENAS port is
reachable from the connectors and **only** the ports on segment `...809` are actually
exposed — ZPA policy is the control, which is the whole point of the pattern.

Four rules were briefly added to `tc_prod_sg` (TCP 2004 and 9020-9023 from both `/28`s)
and then **revoked** once the reusable SG was attached; `tc_prod_sg` is back to exactly
its 2026-06-30 state. Widening it would have opened those ports from the connectors to
*every* host on that SG (PRD, utility-win0, …) rather than just CADENAS.

Path verified at every layer below ZPA: CADENAS shares `subnet-0853e3c664a6f4ef5` with
`utility-win0` (a target already working end-to-end over ZPA), and that subnet's NACL is
allow-all inbound.

Note the scan from `utility-win0` is **not** a faithful proxy for the connector path
on this host: `tc_prod_sg` has an all-protocols allow for `172.30.1.0/24`, so
utility-win0 reaches every port regardless. It proves the services listen; it says
nothing about connector reachability. That had to be read off the SG itself.

**Published by FQDN only, deliberately** — same reasoning as `portal` and `map`.
Adding `172.30.1.98` would make this an exact-IP segment and shadow
`gc-admin-rdp-ssh` (`...765`, `172.30.0.0/16` on 22/3389), removing admin
RDP-by-IP to the host. Name-only avoids that.

**Admin RDP/SSH by name is preserved via a second segment on the same FQDN**
(`gc-cadenas-admin-rdp`, `...810`, added 2026-08-19). The exact `gc-cadenas` segment
(`...809`) is more specific than `gc-admin-rdp-ssh-byname` (`...770`, `*.gc:22,3389`),
so once it existed the wildcard stopped applying to this name — ZPA does **not**
backfill 22/3389 onto an FQDN that already has an exact segment. Rather than send
admins to the IP, a second exact segment carries the disjoint admin ports:

| Segment | Ports | Segment group | Gated to |
|---|---|---|---|
| `gc-cadenas` (`...809`) | 80, 443, 445, 2004, 9020-9023 | `gc-engineers-...` (`...763`) | `NX_TC_Security` OR `Engineers_Security` |
| `gc-cadenas-admin-rdp` (`...810`) | 22, 3389 | `gc-admin-...` (`...762`) | `zpa-gc-admin` (rule `...768`) |

ZPA permits two segments on one FQDN while their port ranges are disjoint, and each
is gated by its own rule — so engineers get the app ports, admins get RDP/SSH by
name, and neither inherits the other. This is the **`lgb-dfs1` pattern** applied
deliberately (`LGB-DFS1-RDP` 3389 for admins + `lgb-dfs1-smb` 445 for users, two
exact segments on the one host). Admin-by-IP via `gc-admin-rdp-ssh` (`...765`) still
works too; this just restores by-name convenience.

Note admins do **not** automatically get the engineer app ports — ZPA rules do not
inherit. A `zpa-gc-admin` who is not also in an engineer group reaches 22/3389 only.
If admins should have the true superset (app ports + RDP), add `zpa-gc-admin` as a
third operand on the engineers rule `...769`; that was left as an explicit decision,
not assumed.

### `gc-capital-essentials` — Siemens Capital over RPC/DCOM (experimental, 2026-08-19)
`capital-essentials.gc.jetzero.aero` → **`172.30.1.45`**, the instance tagged
`capital-essentials` (`i-0b95ed19f78aefa2a`, Windows Server 2022, TC VPC). Published
into `gc-engineers-zpa-segment-grp` (`...763`) so it inherits rule `...769` —
**`NX_TC_Security` OR `Engineers_Security`**. Users run a thick Capital client; they
do **not** RDP the host.

**Why the ports look the way they do.** A direct listener enumeration on the box
(`Get-NetTCPConnection -State Listen`, 2026-08-19) showed the `CapitalManagerEssentials`
service binding **only dynamic RPC ports** — `49901` and `49907` at the time, in the
ephemeral `49152-65535` range — reached via the **RPC endpoint mapper on TCP 135**.
There is **no** fixed FlexLM/web/DB port (1717/27000/28000/29000, 80/443/8080, 1433/1521
all confirmed closed). The dynamic ports change whenever the service restarts.

Published therefore as **TCP 135 + 49152-65535, on both the FQDN and the IP**:

| | |
|---|---|
| Segment | `gc-capital-essentials` (`...811`) |
| Targets | `capital-essentials.gc.jetzero.aero` **and** `172.30.1.45` |
| Ports | TCP 135 (endpoint mapper) + 49152-65535 (dynamic range) |
| SG path | reusable `zpa-connector-access-tc` (`sg-0e5f07e276529a6b6`) attached to `eni-0de5a5c285fcc342b` alongside `tc_prod_sg` |

**Both name and IP are published on purpose.** RPC is a two-hop protocol: the client
asks the endpoint mapper (135) where the service is, gets a *binding*, then opens a
**second** connection to the dynamic port. That binding may name the server by **IP**,
so the second hop must match a segment whether it arrives by name or by `172.30.1.45`.
FQDN-only would risk the classic half-failure — mapper lookup succeeds, data connection
matches nothing, session hangs.

**Known ways this can still half-work** (all inherent to RPC/DCOM over a zero-trust
proxy, not fixable by port config):
- **DCOM callbacks.** If the Capital server initiates connections *back* to the client,
  that direction cannot cross ZPA (clients are outbound-only). This is the most likely
  residual failure.
- **Binding to a name we don't publish** (NetBIOS short name, a different interface IP).
  Mitigated by publishing both name and IP, but a hard-coded third identity would miss.
- **Port drift beyond the range** — covered, since 49152-65535 is the whole Windows
  ephemeral range.

**The clean alternative if it half-works:** pin Capital's RPC to a fixed TCP port
(Windows RPC port restriction via `HKLM\SOFTWARE\Microsoft\Rpc\Internet`, or a
Capital-side setting) and republish that single port. That removes the 135 indirection
and the wide range entirely. Hand this to whoever owns the Capital server if the test
below fails.

**Shadowing consequence (accepted).** The exact-IP entry `172.30.1.45` is more specific
than `gc-admin-rdp-ssh` (`...765`, `172.30.0.0/16` on 22/3389), so admin RDP/SSH **by
IP** to this host is now shadowed — and admin-by-name (`...770`) is shadowed by the
exact FQDN. Both are moot today (nobody RDPs Capital). If admin access is ever needed,
add a `gc-capital-admin-rdp` segment on the pattern used for CADENAS (`...810`).

**Not yet verified end-to-end** — this is a live experiment. Confirm from a ZCC client
in an engineer group by launching the Capital client against the server, and read the
ZPA Access Log: a 135 hit followed by a successful dynamic-port session = working; a 135
hit with no follow-on session, or a follow-on that resets = the half-work case above.

### `gc-pointwise-licproxy` — Cadence/Pointwise license proxy (2026-10-06)
Jessica Aftosmis (Mac) needed Pointwise to reach the Cadence license proxy at
`lp.jetzero.us` over ZPA; published for **engineers** (NX_TC_Security OR Engineers_Security).

| Object | ID | Detail |
|---|---|---|
| Server | `licproxy-lp` | `...822` — `172.30.0.122` (instance `licproxy`, Cadence License Proxy 24.01, TC VPC) |
| Server group | `gc-licproxy-server-grp` | `...823` — **`dynamicDiscovery=false`**, bound to `aws-gc-app-con-grp` |
| App segment | `gc-pointwise-licproxy` | `...824` — `lp.jetzero.us` TCP **6800-6820**, in `gc-engineers-zpa-segment-grp` |

**Whole 6800-6820 range, not just 6800** — the proxy takes the first connection on 6800
then hands each client off to a worker port (6801-6808 today), so every port must be in the
segment.

**Static server group solves the DNS problem (no Route 53).** `lp.jetzero.us` is a public
CNAME to the licproxy **public** IP `3.30.120.80`; from general-vpc the connectors would
resolve it publicly and the traffic would hairpin out the NAT and be dropped by the proxy
firewall. With `dynamicDiscovery=false` the connector **ignores DNS and forwards to
`172.30.0.122`** (private). Same pattern as `gc-jz-lic` / `gc-teamworkcloud`. The planned
Route 53 private hosted zone was therefore **not** created.

**AWS SG change applied:** `licproxy-public-sg` (`sg-09569dc1cbb701c4e`) gained TCP 6800-6820
from the connector `/28`s (`sgr-01e29d7ffb2b5fff0` = `172.32.10.192/28`,
`sgr-075b49924f962b80a` = `172.32.10.208/28`). Done as an explicit targeted rule rather than
attaching the all-ports reusable SG, because licproxy is the one public-facing host and
minimal ingress is preferable there. (CIDR not source-SG: SG refs don't traverse the TGW.)

**Client side (not ZPA - for the Mac user):** set `CDS_LIC_FILE=6800@lp.jetzero.us` (and
`launchctl setenv` for Finder/Dock-launched apps), remove the old `5080@jz-lic` /
`JZeroServer`, and have ZCC signed in with ZPA on and the old OpenVPN profile off. The proxy
logs each request (`journalctl -u licproxy -f`); a working path shows `Init2 ... from
172.32.10.x`. The `LMC-021038 cannot read reply` error with nothing in the log = not reaching
the proxy (check segment range, DNS/static-group, then the SG rule).

**Static means brittle:** if the licproxy IP changes, update `licproxy-lp` (`...822`); no DNS
fallback.


**DIAGNOSTIC WIDENING (2026-10-15) — Pointwise still errored "cannot read reply from the
license agent" (LMC-021038) after the client connects.** That error = the TCP port was
reachable but the license handshake didn't complete, which is usually NOT a missing-port
problem. Temporarily widened to isolate it:
- Segment `...824` opened to **all TCP+UDP**, and **`172.30.0.122` added as a domainName**
  alongside `lp.jetzero.us` (so a handshake that references the server's bare IP is also
  intercepted, not just the name). `zpa-connector-access-tc` attached to the licproxy ENI
  so the SG permits the wider range.
- **Tighten back** to TCP 6800-6820 and name-only once the needed ports/behaviour are known.
  Note the all-ports exact-IP `172.30.0.122` currently shadows `gc-admin-rdp-ssh` for that
  host (admin SSH-by-IP to licproxy routes via the engineers segment while this is in place).

**If it STILL fails after this, it is not ZPA ports — prime suspects, in order:**
1. **MTU/MSS in the tunnel.** "Connects but can't read the reply" is the classic signature
   of the license reply packet being too large for the reduced tunnel MTU and getting
   dropped. Test: lower the Mac's MTU, or clamp MSS on the path.
2. **The Cadence License Proxy's upstream.** `licproxy` is a *proxy* - it forwards to a real
   Cadence license backend (Supercritical/Cadence). If that upstream is unreachable or the
   CLP isn't configured for this client, the client connects but gets no license reply.
   licproxy is **not SSM-managed**, so this needs someone with SSH to it to check the CLP
   logs/config and upstream reachability.
3. **Client config** - `CDS_LIC_FILE=6800@lp.jetzero.us` actually in effect (launchctl), old
   `5080@jz-lic` removed, ZCC on ZPA.
### `gc-syndeia` + Syndeia/RLM — engineering MBSE stack (2026-09-30)
Published the Siemens/Intercax modeling stack for engineers. All hosts are in the TC VPC
and reached via `zpa-connector-access-tc` (`sg-0e5f07e276529a6b6`), attached to the TWC and
Syndeia ENIs (no per-host SG edits).

| Segment | Host / target | Ports | Group |
|---|---|---|---|
| `gc-teamworkcloud` (`...793`) | `teamworkcloud.jetzero.aero` + `172.30.1.228` (`jetzeroteamworkcloud`) | TCP 3579/8111/8443/10002 | engineers |
| `gc-syndeia` (`...818`) | `syndeia.gc.jetzero.aero` + `172.30.1.249` (`SyndeiaCloudWithRLM`) | TCP 9443 (Syndeia web), 5053 (RLM), 5055 (ISV intercax) | engineers |
| `gc-syndeia-rlm-admin` (`...819`) | same host | TCP 5054 (RLM web admin) | `zpa-gc-admin` |
| `gc-license-servers` (`...766`) | `jz-lic` (was static `gc-jz-lic` `...806` until 2026-12-22) | FlexNet 27000/1101 already covered by all-TCP | engineers |

**RLM is `172.30.1.249`, not `172.30.5.116`.** The address on the license sheet
(`172.30.5.116`) is a **retired** interface — a standalone ENI tagged "Syndeia License MAC
- OLD", currently detached (nothing listens there). Proof it moved: the active license
(`/opt/rlm/.../...IHD-5669.lic`) is `HOST localhost 06acce12b089 5053`, and the Syndeia
host's eth0 MAC is `06:ac:ce:12:b0:89` == the license hostid. So the RLM license is
MAC-locked to and valid on `172.30.1.249`; `rlm`+`intercax` listen on 5053/5054/5055 there.
Clients use `5053@172.30.1.249` (or `@syndeia.gc.jetzero.aero`). **Action for whoever owns
Syndeia:** correct the `172.30.5.116` reference in the client/license docs; the old ENI can
be cleaned up.

**`gc-syndeia` and `gc-syndeia-rlm-admin` share the host FQDN/IP with disjoint ports**
(9443/5053/5055 engineers vs 5054 admin) — the lgb-dfs1 two-segment pattern, so each is
gated by its own group's rule.

**FlexNet `jz-lic` (27000/1101) needed no new work** — `jz-lic` is published with all
TCP/UDP to engineers (at the time via the static `gc-jz-lic` `...806`; since 2026-12-22 in
`gc-license-servers` `...766`, dynamic discovery to `172.30.1.9`).

**TWC-by-name — fixed with a static server group (2026-09-30).** The name could not be
made to resolve internally: the connectors resolve `teamworkcloud.jetzero.aero` publicly to
`3.30.120.80` (licproxy), the gc AD DNS (`172.30.11.31`/`172.30.1.251`) returns nothing for
it, and the private answer on the Syndeia box was only a local `/etc/hosts` test entry
(`172.30.1.228 teamworkcloud.jetzero.aero  # Temporarily point Syndeia ...`), not a DNS
record. Rather than change DNS or the cert, `gc-teamworkcloud` (`...793`) was switched to a
**static server group** (`gc-teamworkcloud-server-grp` `...821`, `dynamicDiscovery=false`,
server `twc-server` `...820` -> `172.30.1.228`, bound to `aws-gc-app-con-grp`). With dynamic
discovery off, the connector **ignores DNS and forwards to `172.30.1.228`** regardless of
what the name resolves to. The client keeps using `teamworkcloud.jetzero.aero`, so the TLS
cert (issued for that name) still validates. Same pattern as `gc-jz-lic`.

**Static means brittle (same caveat as jz-lic):** if the TWC host IP ever changes, update
the `twc-server` (`...820`) address - there is no DNS to fall back on. Route 53 private zone
was ruled out by the owner; this static override is the ZPA-only equivalent.

### `gc-teamworkcloud` — split-horizon DNS is required (not yet done)
Ports verified listening on `jetzeroteamworkcloud` (`172.30.1.228`): **3579** (MagicDraw/CATIA
desktop client API, plaintext), **10002** (same API over TLS), **8443** (web UI + auth
server), **8111** (REST API).

⚠️ **`teamworkcloud.jetzero.aero` resolves to the wrong address from the connectors.**
It is a CNAME to `twc.jetzero.us`, whose public A record is **`3.30.120.80`** — and that
IP is the **`licproxy`** host (`172.30.0.122`), a public reverse proxy, *not* the TWC
server. Verified from `general-vpc`: the connectors get `3.30.120.80`, so by-name traffic
would hairpin out the NAT gateway to the public proxy instead of going direct over the TGW.
The segment therefore also lists **`172.30.1.228`**, which works immediately (same
IP-and-FQDN pattern as `lgb-pve0`).

## ⏸ TODO — come back to Teamwork Cloud

**Nothing further has been done here. The segment is published but TWC is not usable over
ZPA yet** (SG ingress missing, and the name still resolves to the public proxy). Parked
2026-07-30 at the user's request. Everything below was established 2026-07-29/30 — start
from here, don't re-derive it.

### What's true today

| Fact | Detail |
|---|---|
| Host | `jetzeroteamworkcloud` `i-098096245211f9099`, `172.30.1.228`, TC VPC, RHEL. SGs `twc-sg` + `tc_prod_sg` |
| Ports verified listening | **3579** MagicDraw/CATIA desktop client API (plaintext), **10002** same API over TLS, **8443** web UI + auth server, **8111** REST API |
| Internal name | **none.** `teamworkcloud` / `twc` / `tc` / `jetzeroteamworkcloud`.gc.jetzero.aero all **NXDOMAIN**. TWC was never registered in the gc AD zone |
| Public name | `teamworkcloud.jetzero.aero` → CNAME `twc.jetzero.us` → **`3.30.120.80`**, which is the **`licproxy`** host (`172.30.0.122`) — a public reverse proxy, *not* TWC |
| Cert | Let's Encrypt, `CN = teamworkcloud.jetzero.aero`, **that one SAN only**. Renewed by `certbot-renew.timer` on the TWC host, `/etc/letsencrypt/live/twc` |
| Cert validation | **`authenticator = dns-cloudflare`** (DNS-01 via the Cloudflare API), `/etc/letsencrypt/renewal/twc.conf`. `jetzero.aero` is on Cloudflare (`ed`/`mary.ns.cloudflare.com`) |
| Host self-reference | `/etc/hosts` on the box pins `172.30.1.228 teamworkcloud.jetzero.aero` |

### gc DNS — it exists and already works from the connectors
Authoritative internal zone `gc.jetzero.aero` = **AWS Managed AD** (`172.30.11.31`,
`172.30.1.251`). Both VPCs' DHCP option sets set `domain-name gc.jetzero.aero`; TC VPC
(`dopt-07ee271df1da1b8ec`) points **straight at the AD DNS**, while general-vpc — where the
connectors live — uses AmazonProvidedDNS plus resolver rule `jetzero-gc-forward`
(`gc.jetzero.aero.` → those two IPs). So any `*.gc.jetzero.aero` name already resolves
correctly from the connectors. TWC simply has no such name.

### Two findings that make this easier than it looks
1. **Renewal is not tied to the public path.** DNS-01 through Cloudflare means nothing about
   renewal depends on `twc.jetzero.us`, on `licproxy`, or on the name resolving publicly to
   any particular address. Overriding the name privately **cannot** break the cert.
2. **`gc.jetzero.aero` has no public NS delegation**, so Cloudflare is authoritative for
   `_acme-challenge.teamworkcloud.gc.jetzero.aero`. certbot's existing plugin can therefore
   issue for a gc name whose A record only ever exists in internal AD DNS.

### Recommended fix (two steps)
1. Add `teamworkcloud.gc.jetzero.aero` **A → `172.30.1.228`** to the AD zone (`utility-win0`
   is domain-joined and SSM-online, so it can be done from there), and republish
   `gc-teamworkcloud` on that name.
2. Reissue with both names — same authenticator, no new plumbing:
   `certbot certonly --dns-cloudflare -d teamworkcloud.jetzero.aero -d teamworkcloud.gc.jetzero.aero`

**Stopgap if the cert shouldn't be touched yet:** a Route 53 **private hosted zone**
`teamworkcloud.jetzero.aero` associated with general-vpc (`vpc-09b4dbbf955d7862f`), apex
**A → `172.30.1.228`**. Keeps the current cert valid; one object; only affects general-vpc
(TC VPC bypasses Route 53 entirely and the host has `/etc/hosts` anyway).

### Open decision — the vendor
TWC is reached **from the internet** today via `licproxy`, with `licproxy-public-sg`
(`sg-09569dc1cbb701c4e`) allowlisting prefix list `pl-032a51635fd7bca9e` on 3579
(**plaintext**), 8111 and 8443:

| CIDR | Description |
|---|---|
| `56.136.168.216/32` | Workspaces |
| `3.32.15.252/32` | JZ AWS VPN IP |
| `62.11.123.140/32` | Arcfield/STC Vendor |

Once ZPA is the path these can be dropped — **but Arcfield/STC is an outside vendor.** Under
the access model they'd be `Grp-ZPA-Access-ExternalUsers`, while `gc-teamworkcloud` sits in
the engineers group gated to `NX_TC_Security`, which they are presumably not in. Retiring
the public path needs a decision on how the vendor gets TWC. **Unanswered.**

Also still outstanding: the `twc-sg` ingress for the connector `/28`s (see the SG section
below) — without it TWC won't pass traffic even once DNS is fixed.

**Most-specific-match (by design):** gc-admin **by-name** RDP/SSH to the engineer
hosts (prd/sandbox/dev1/acp, tc-glo/tc-lic/jz-lic), utility-win0, and now **map**, **ctb**
and **portal** is shadowed by their exact FQDN segments → admins reach those **by IP** (the
CIDR segment); every other gc host works by name via the `*.gc:22,3389` wildcard.

**Two hard dependencies before any of this passes traffic:**
1. **Target security groups** must allow the connector subnets (`172.32.10.192/28`, `172.32.10.208/28`) on the app ports. The TC-VPC server SGs are **manual (not CloudFormation)** so they're edited directly (drift-free). Done for the engineer servers (2026-06-30): `tc_prod_sg` (PRD/utility-win0) + `tc_test_sg` (ACP/Dev1/Sandbox) = TCP 80/443/3000/4544/8080/3389; `tc_license_sg` (TC-GLO/TC-LIC/jz-lic) = all TCP+UDP. Still pending: gc-admin RDP/SSH to the other ~23 servers, and the general-vpc web servers whose SGs **are** CFN-managed (stacks `kol-server`, `awg-server`, `simplerisk`, `boomi-atom-*` — not in this repo → update there).
2. **Group gating:** the `jz-all-users` rule is **open (all-auth)** today; restricting it to
   `Grp-ZPA-Access-JZUsers` needs the Object ID added as a `SAML` condition (attr `...728`).

### `jz-lic` — the published name points at the NIC without the license-port ingress (2026-08-07)

**Superseded 2026-12-22 — see "Workaround retired" at the end of this section.** The
2026-08-07 ZPA-only fix below is history; the static objects it describes no longer exist.

`jz-lic.gc.jetzero.aero` resolves to **`172.30.1.9`**, which is the *second* NIC on the
license host `i-02ba8695851cfb74a` (tagged `jzeroserver-m4 (jz-lic)`). The all-TCP+UDP
connector ingress added 2026-06-30 went to `tc_license_sg`, which is attached to the
**other** NIC:

| ENI | IP | Security groups | What the connector `/28`s get |
|---|---|---|---|
| `eni-02fe6d8f1754cf028` (device 0) | `172.30.1.62` | `Licproxy-allow-internal-sg`, **`tc_license_sg`** | **all TCP+UDP** |
| `eni-0f92fe2f128771921` (device 1, *"Non-Siemens License NIC 0"*) | **`172.30.1.9`** ← what DNS returns | `Licproxy-allow-internal-sg`, **`tc_prod_sg`** | only TCP 80/443/445/3000/3389/4544/8080 |

`Licproxy-allow-internal-sg` only admits `licproxy-public-sg`, not the connectors, so on the
`.9` NIC every real license port is refused.

**Not a binding problem.** Verified on the host: the daemons listen on `::` (all
interfaces) — `5080` lmgrd, `27000` lmadmin, `27100`/`27101` rlm, `30000` cdslmd, plus
`5053`, `7005`, `8090`, `25734`/`25735`, `28000`, `1101` cameo. The service is live on both
addresses; only the SG differs.

`tc-glo` (`172.30.1.122`) and `tc-lic` (`172.30.1.60`) are unaffected — their ENIs carry
`tc_license_sg`.

#### Why this is a ZPA problem at all — connectors are the source

Worth stating plainly, because it is the thing that makes ZPA differ from the VPN:
**a ZCC session terminates in the Zscaler cloud, and the connector opens a fresh TCP
connection to the app from its own address.** Every target therefore sees
`172.32.10.192/28` or `172.32.10.208/28` as the source and must admit those `/28`s.

This is exactly why the license server works over OpenVPN but not ZPA. VPN clients arrive
from inside `172.30.0.0/16`, and `tc_prod_sg` has a broad all-traffic rule covering
`172.30.1.0/24`, `172.30.5.0/24`, `172.30.11.0/24`, `172.30.15.0/24`, `172.30.20.0/24` and
`172.30.0.87/32` (OpenVPNAS0). The connectors are at `172.32.10.x`, which none of those
match. Same host, same daemons, different source address.

#### Fix applied (2026-08-07): static server group, no AWS change

The obvious fix — attach `tc_license_sg` to `eni-0f92fe2f128771921` — was **deliberately not
taken**, to avoid changing a shared AWS SG on a working license host for ZPA's benefit.
Instead the override lives entirely in ZPA:

| Object | ID | Detail |
|---|---|---|
| Server | `jz-lic-licnic` | `...804` — address **`172.30.1.62`** (the device-0 NIC, which has `tc_license_sg`) |
| Server group | `gc-jz-lic-server-grp` | `...805` — **`dynamicDiscovery=false`**, bound to `aws-gc-app-con-grp` |
| App segment | `gc-jz-lic` | `...806` — `jz-lic.gc.jetzero.aero`, all TCP+UDP, in `gc-engineers-zpa-segment-grp` |
| App segment | `gc-license-servers` | `...766` — `jz-lic` **removed**; now `tc-glo` + `tc-lic` only |

With `dynamicDiscovery=false` the connector forwards to the configured Server address instead
of resolving the FQDN, so the client keeps typing `jz-lic.gc.jetzero.aero` while traffic lands
on `.62`. The daemons listen on `::`, so they answer identically there. `jz-lic` had to be
removed from `...766` first — ZPA rejects the same FQDN in two segments with overlapping ports.

That a static server group overrides DNS is not theory: **`LGB-DFS1-RDP` was bound to the
static `lgb-dcs-grp` whose only server was `lgb-dc1`, and RDP landed on the DC despite the
FQDN being `lgb-dfs1`** (fixed 2026-06-30). Same mechanism, used deliberately.

⚠️ **Static means brittle.** If that ENI's IP ever changes, `gc-jz-lic` breaks silently with
no DNS to fall back on — the exact failure mode of the DFS1 bug. If the `.9` NIC ever gains
`tc_license_sg`, delete `...806`/`...805`/`...804` and fold `jz-lic` back into `...766` to
return to dynamic discovery.

#### Workaround retired (2026-12-22)

At the user's request jz-lic now goes to the address DNS returns (`172.30.1.9`):

1. AWS: attached `zpa-connector-access-tc` (`sg-0e5f07e276529a6b6`, connector `/28`s all
   TCP+UDP only) to `eni-0f92fe2f128771921`. Its existing SGs (`Licproxy-allow-internal-sg`,
   `tc_prod_sg`) are unchanged. `tc_license_sg` was deliberately **not** used: it also opens
   all traffic from `172.30.0.0/16`.
2. ZPA: deleted `gc-jz-lic` (`...806`), then added `jz-lic.gc.jetzero.aero` back to
   `gc-license-servers` (`...766`, all TCP+UDP, dynamic `aws-gc-zpa-server-grp`); deleted
   `gc-jz-lic-server-grp` (`...805`) and `jz-lic-licnic` (`...804`).

No static server remains, so the silent-break-on-IP-change risk is gone. Still to confirm
from a ZCC client: a real license checkout (FlexNet `27000`/`5080`, rlm `27100`).

**Not verifiable from inside AWS:** `tc_license_sg` also allows all traffic from
`172.30.0.0/16`, so a test from any TC-VPC host succeeds via that rule regardless and proves
nothing about the connector path, and no SSM-managed instance sits inside the connector
`/28`s. Confirm from a ZCC client against `jz-lic.gc.jetzero.aero` on `27100` or `5080`, or
read the ZPA Access Log status.

### `zpa-connector-access` — the reusable target-side SG (2026-08-07)

> **Deployed 2026-08-19 for the TC VPC:** stack `zpa-target-access-tc`,
> SG **`sg-0e5f07e276529a6b6`** (`zpa-connector-access-tc`). First and so far only
> consumer: **CADENAS** (`eni-05975176a5afe1442`). `zpa-target-access-general` is
> still **not deployed**.
>
> Retrofit candidates, each an open "published but no traffic" item that this SG
> closes without touching a shared per-host SG: `map-web` (`sg-065bd1a89fe5e0e79`,
> general-vpc — needs the *general* stack), Teamwork Cloud (`twc-sg`
> `sg-02d7a6ab4683e7c96`, TC VPC — can use the SG that now exists), and `jz-lic`,
> whose static-server-group workaround (`...806`/`...805`/`...804`) can be retired
> once `eni-0f92fe2f128771921` carries this SG. **(jz-lic done 2026-12-22.)**

Every "published but no traffic" bug so far has the same shape: the app segment is right and
the target's security group does not admit the connector `/28`s. It has cost us `map-web`,
`twc-sg`, and `jz-lic`. The fix is to stop editing per-host SGs and instead attach one shared
SG to whatever ZPA should reach.

`cloudformation/03-target-access-sg.yaml` creates it — **one stack per VPC**, because security
groups are VPC-scoped and can only attach to ENIs in their own VPC:

```bash
./scripts/deploy.sh sg-tc        # zpa-connector-access-tc      (vpc-027787006d6308eab)
./scripts/deploy.sh sg-general   # zpa-connector-access-general (vpc-09b4dbbf955d7862f)
```

Default is **all TCP + all UDP** from both connector `/28`s (`AllPorts=true`). The reasoning:
ZPA access policy already decides who reaches which app on which ports, so a per-host SG
duplicating that is a second, drift-prone copy of the same intent. `AllPorts=false` gives a
22/80/443/445/3389 subset for hosts where a network-layer backstop is wanted too.

Note this is **narrower than what some hosts already permit** — `tc_test_sg` allows *all
protocols* from the whole of `172.30.0.0/16` **and** `172.32.0.0/20`, i.e. both VPCs entirely.
A connector-only all-ports rule is a tightening there, not a loosening.

**Ingress is by CIDR, not by source SG, on purpose.** SG-to-SG references do not traverse a
Transit Gateway, and TC-VPC targets are reached from general-vpc over
`tgw-001c831e829b71b6f`. CIDR keeps one identical pattern in both VPCs, and the `/28`s are
static and CFN-managed in `01-network.yaml`.

**Attaching is a separate, manual step** — the target hosts are not managed by this repo.
`--groups` **replaces** the whole set, so list the existing SGs too:

```bash
# read the current set first
aws ec2 describe-network-interfaces --region us-gov-west-1 \
  --network-interface-ids <eni-id> --query 'NetworkInterfaces[].Groups[].GroupId'

# then attach additively
aws ec2 modify-network-interface-attribute --region us-gov-west-1 \
  --network-interface-id <eni-id> --groups <existing...> <zpa-connector-access-sg-id>
```

Once deployed, three open items collapse into "attach the SG":

| Target | Today | After |
|---|---|---|
| `map-web` `172.32.8.67` | BLOCKED — `MAP-web-server-sg` lacks the `/28`s on 80 | attach `-general` |
| `jetzeroteamworkcloud` `172.30.1.228` | BLOCKED — `twc-sg` lacks 3579/8111/8443/10002 | attach `-tc` |
| `jz-lic` `eni-0f92fe2f128771921` (`172.30.1.9`) | worked around with a **static server group** | **DONE 2026-12-22**: `-tc` attached, workaround retired |

Retiring the `jz-lic` workaround afterwards means deleting `gc-jz-lic` (`...806`),
`gc-jz-lic-server-grp` (`...805`) and `jz-lic-licnic` (`...804`), then adding
`jz-lic.gc.jetzero.aero` back to `gc-license-servers` (`...766`) — returning that host to
dynamic discovery and removing the silent-break-if-the-IP-changes risk.

**Also update the CFN-managed web-server SGs' own repos** (`kol-server`, `awg-server`,
`simplerisk`, `boomi-atom-*`) only if you prefer their templates to carry the rule. Attaching
this SG avoids touching them at all, which is the drift-free option.

### SG changes still needed for map / ctb / Teamwork Cloud (2026-07-29)
Neither SG below is CloudFormation-managed (no `aws:cloudformation:*` tags), so they are
edited directly, drift-free — same as `tc_prod_sg`. **These two commands have not been run
yet**; the app segments are published but `map` and Teamwork Cloud will not pass traffic
until they are.

```bash
# map-web (172.32.8.67) — MAP-web-server-sg currently allows :80 only from
# prefix list pl-018d27af24668683e (OpenVPNAS0 172.30.0.87/32)
aws ec2 authorize-security-group-ingress --region us-gov-west-1 --group-id sg-065bd1a89fe5e0e79 \
  --ip-permissions 'IpProtocol=tcp,FromPort=80,ToPort=80,IpRanges=[{CidrIp=172.32.10.192/28,Description=ZPA aws-gc connectors HTTP},{CidrIp=172.32.10.208/28,Description=ZPA aws-gc connectors HTTP}]'

# jetzeroteamworkcloud (172.30.1.228) — twc-sg currently allows 3579/8111/8443
# only from licproxy-public-sg (sg-09569dc1cbb701c4e), and 10002 not at all
aws ec2 authorize-security-group-ingress --region us-gov-west-1 --group-id sg-02d7a6ab4683e7c96 \
  --ip-permissions \
    'IpProtocol=tcp,FromPort=3579,ToPort=3579,IpRanges=[{CidrIp=172.32.10.192/28,Description=ZPA connectors TWC client API},{CidrIp=172.32.10.208/28,Description=ZPA connectors TWC client API}]' \
    'IpProtocol=tcp,FromPort=8111,ToPort=8111,IpRanges=[{CidrIp=172.32.10.192/28,Description=ZPA connectors TWC REST},{CidrIp=172.32.10.208/28,Description=ZPA connectors TWC REST}]' \
    'IpProtocol=tcp,FromPort=8443,ToPort=8443,IpRanges=[{CidrIp=172.32.10.192/28,Description=ZPA connectors TWC web/auth},{CidrIp=172.32.10.208/28,Description=ZPA connectors TWC web/auth}]' \
    'IpProtocol=tcp,FromPort=10002,ToPort=10002,IpRanges=[{CidrIp=172.32.10.192/28,Description=ZPA connectors TWC client API TLS},{CidrIp=172.32.10.208/28,Description=ZPA connectors TWC client API TLS}]'
```

**ctb needs no SG change** — `ctb-private-alb-sg` (`sg-0b119ba6f2bc3aaf1`) already allows
TCP 80 from `172.32.0.0/16`, which covers both connector `/28`s.

Pending Tier-4 (ports TBD): Cadenas, capital-essentials, SyndeiaCloudWithRLM,
licproxy; web (80/443?) awg-web, kol-web, simplerisk. (`linux0` is `portal` — its three web
dashboards are published as `gc-portal-web`; any *other* service on that host is still TBD.)

### Single-user grant: Chris Henderson RDP to `10.1.3.30` (LGB, 2026-08-19)
First use of a **per-user** gate instead of a group. ZPA has no "assign an app to a
user" object; you scope an access rule to one person by matching a SAML **user**
attribute. Chris is matched on his Entra `objectidentifier`
(`9bab39e6-0274-43df-8fcf-7bd3c190d3fb`) — the immutable GUID, chosen over
email/UPN so it survives a rename.

| Object | ID | Detail |
|---|---|---|
| Segment group | `lgb-henderson-rdp-zpa-segment-grp` | `...812` — holds LGB hosts Chris may RDP |
| App segment | `lgb-henderson-10-1-3-30-rdp` | `...813` — `10.1.3.30` TCP **3389** + UDP **3389** (UDP added 2026-10-06), `lgb-zpa-server-grp` (`...752`), lgb-pve connectors (IP history: `10.1.10.181` -> `10.1.10.63` 2026-08-21 -> `10.1.3.30` 2026-09-28) |
| Access rule | `Allow lgb-henderson-rdp` | `...814` (order 12) — `APP_GROUP=...812` **AND** (`SAML objectidentifier = 9bab39e6…` **OR** `zpa-lgb-admin` group) |

Published **by IP** — only an IP was supplied, and IP-only means no DNS dependency
and no most-specific-match shadowing to reason about.

**`zpa-lgb-admin` added to the identity condition (2026-08-19)** so lgb admins can
test the path themselves — OR'd alongside Chris, not a separate rule. A successful
RDP by an admin therefore proves the *network path* (connectors -> host -> 3389) but
**not** that Chris's per-user operand resolves; only Chris connecting proves that.

**Preconditions / unverified (all outside what the ZPA config API can show):**
- **Chris must be assigned to the ZPA enterprise app in Entra** or he cannot
  authenticate to ZPA at all — the access rule only scopes *which segments* an
  already-authenticated user reaches. He is an internal Member, so likely already in
  `Grp-ZPA-Access-JZUsers`; confirm if RDP does not connect.
- **lgb connector reachability to `10.1.3.30`** — the connectors sit at
  `10.1.130.106/107` (a different subnet); this depends on LGB internal routing.
- **The host firewall on `10.1.3.30` must admit the lgb connector addresses on
  3389.** Not testable from AWS.
- Verify from Chris's ZCC client, then read the ZPA Access Log.

**RDP-over-UDP (added 2026-10-06) — RESOLVED the intermittent drag.** Chris reported
intermittent "drags to a halt" RDPing this host remotely over ZPA; a local LGB tester (no
ZPA) saw no slowness, isolating the issue to the ZPA path / Chris's remote link
(loss/jitter). RDP's **UDP transport** tolerates loss/jitter far better than TCP, so UDP
3389 was published alongside TCP 3389. **Confirmed 2026-10-06:** with UDP added, Chris's
RDP quality went from **Poor to Good with UDP enabled** - issue resolved. Root cause was
loss/jitter on the remote ZPA path, which TCP handled poorly.

**Pattern for other RDP segments:** every other RDP segment here is **TCP 3389 only**
(gc-admin-rdp-ssh/byname, aws-gc-utility-win0-rdp, lgb-dc1-rdp, LGB-DFS1-RDP,
lgb-winutil0-rdp, gc-cadenas-admin-rdp). Remote users on variable links would benefit from
UDP 3389 on those too - worth adding if anyone else reports RDP drag. UDP engagement needs
the host's "Remote Desktop - User Mode (UDP-In)" firewall rule allowed from the connectors;
otherwise it silently falls back to TCP (no harm).

**Scope note:** this is deliberately a one-off exception. A second host for Chris goes
in `...812`; a second *user* for this host needs its own rule. Per-user gates do not
scale — groups remain the tool for anything recurring. The generator
(`zpa-access-matrix.py`) now recognises user-attribute operands and lists them under
"Individual users named by rules" rather than mislabelling them as unknown groups.

## Per-environment publishing strategy

`corp.jetzero.aero` resources exist in **more than one** network, so a single
`*.corp.jetzero.aero` wildcard is avoided (it could only bind to one connector
set, and with the flat TGW, connector selection wouldn't stay local). Instead,
each environment is published by its **own scope** bound to its **local**
connectors:

| Environment | Scope | Server group → connectors | Status |
|-------------|-------|---------------------------|--------|
| aws-lz | `172.17.0.0/16` (by subnet, TCP 443/22) | `aws-lz-zpa-server-grp` → `aws-lz-zpa-app-con-grp` | exists |
| lgb | **per-app** (e.g. `lgb-pve0`); broad `10.1.0.0/16` subnet intentionally skipped | `lgb-zpa-server-grp` (dynamic) → `lgb-pve-zpa-app-con-grp` | created (above) |
| aws-gc | `*.gc.jetzero.aero` (by domain) | `aws-gc-zpa-server-grp` → `aws-gc-app-con-grp` | created |

(`10.1.0.0/16`-by-subnet remains a valid option if you later want VPN-style broad
lgb access — best gated to an admin group, not all users.)

## Cleanup (2026-06-25)

Deleted orphaned ZPA getting-started **sample objects** (created 2026-04-29 by the
system-default admin, non-functional):
- App segment `Internal Application` (`*.jetzero.aero`, all ports) — `72058199628316675`
- Empty server group `Server Group` (no connectors) — `72058199628316674`

Kept: `Internal Application Group` segment group (still used by `LGB-DFS1-RDP`)
and its ALLOW policy.

**Still unused, NOT deleted (admin-created placeholders — confirm before removing):**
connector groups `AWS` (`72058199628316697`) and `Sophos` (`72058199628316698`),
and the unused provisioning keys `AWS_Deloitte`, `AWS-Test Key`, `Sophos-FQL`.

## Verify / re-run

```bash
./scripts/zpa-provision-gc-apps.sh          # idempotent — re-running reuses existing objects
# End-user test: on the Zscaler Client Connector, RDP to utility-win0.gc.jetzero.aero
```
