# ZPA access matrix

**Generated 2026-12-14 by `scripts/zpa-access-matrix.py` from live ZPA state. Do not hand-edit
— re-run the script instead.** For design rationale, shadowing traps and
troubleshooting history see [app-segments.md](app-segments.md); this file answers only
"what is published and who can reach it".

Access is resolved the way ZPA evaluates it: candidate rules are those whose
`APP_GROUP` names the service's segment group, in `ruleOrder`; **the first match wins**.
Later matches are listed as shadowed and have no effect.

## Who can reach what

- **(`Grp-ZPA-Access-JZUsers` OR `zpa-lgb-admin` OR `Grp-ZPA-External-GLPI`)** → `lgb-help-web`
- **(`Grp-ZPA-Access-JZUsers` OR `zpa-lgb-admin`)** → `lgb-chat-web`, `lgb-facilities-web`, `lgb-homies-web`, `lgb-odoo-test-web`
- **(`NX_TC_Security` OR `Engineers_Security`)** → `gc-cadenas`, `gc-capital-essentials`, `gc-fsxtank0-smb`, `gc-jz-lic`, `gc-license-servers`, `gc-pointwise-licproxy`, `gc-syndeia`, `gc-teamcenter`, `gc-teamworkcloud`
- **(`zpa-gc-admin`)** → `aws-gc-utility-win0-rdp`, `gc-admin-rdp-ssh`, `gc-admin-rdp-ssh-byname`, `gc-cadenas-admin-rdp`, `gc-syndeia-rlm-admin`
- **(`zpa-lgb-admin`)** → `LGB-DFS1-RDP`, `lgb-dc1-rdp`, `lgb-pv-deb0-ssh`, `lgb-pve-nodes-web`, `lgb-pve0`, `lgb-winutil0-rdp`
- **(user `Chris Henderson (Chris.Henderson@jetzero.aero)` OR `zpa-lgb-admin`)** → `lgb-henderson-10-1-3-30-rdp`
- **all authenticated users (no identity condition)** → `aws-lz-zpa-app-segment-subnet`, `gc-ad-services`, `gc-ctb-dev-web`, `gc-ctb-web`, `gc-map-web`, `gc-portal-web`, `lgb-ad-services`, `lgb-corp-ad-smb`, `lgb-dfs1-smb`, `lzgc-awg-web`

## Service matrix

| Service | Targets | Ports | Connectors | Segment group | Who has access |
|---|---|---|---|---|---|
| `aws-gc-utility-win0-rdp` (`...749`) | `utility-win0.gc.jetzero.aero` | TCP 3389 | `aws-gc-app-con-grp` | `gc-admin-zpa-segment-grp` | (`zpa-gc-admin`) |
| `aws-lz-zpa-app-segment-subnet` (`...704`) | `172.17.0.0/16` | TCP 443, 22 | `aws-lz-zpa-app-con-grp` | `aws-lz-zpa-segment-grp` | **all authenticated users** (no identity condition) |
| `gc-ad-services` (`...773`) | `gc.jetzero.aero`, `*.gc.jetzero.aero` | TCP 53, 88, 135, 389, 464; UDP 53, 88, 389, 464 | `aws-gc-app-con-grp` | `jz-all-users-zpa-segment-grp` | **all authenticated users** (no identity condition) |
| `gc-admin-rdp-ssh` (`...765`) | `172.30.0.0/16`, `172.32.0.0/20` | TCP 22, 3389 | `aws-gc-app-con-grp` | `gc-admin-zpa-segment-grp` | (`zpa-gc-admin`) |
| `gc-admin-rdp-ssh-byname` (`...770`) | `*.gc.jetzero.aero` | TCP 22, 3389 | `aws-gc-app-con-grp` | `gc-admin-zpa-segment-grp` | (`zpa-gc-admin`) |
| `gc-cadenas` (`...809`) | `cadenas.gc.jetzero.aero` | TCP 80, 443, 445, 2004, 9020-9023 | `aws-gc-app-con-grp` | `gc-engineers-zpa-segment-grp` | (`NX_TC_Security` OR `Engineers_Security`) |
| `gc-cadenas-admin-rdp` (`...810`) | `cadenas.gc.jetzero.aero` | TCP 22, 3389 | `aws-gc-app-con-grp` | `gc-admin-zpa-segment-grp` | (`zpa-gc-admin`) |
| `gc-capital-essentials` (`...811`) | `capital-essentials.gc.jetzero.aero`, `172.30.1.45` | TCP 135, 49152-65535 | `aws-gc-app-con-grp` | `gc-engineers-zpa-segment-grp` | (`NX_TC_Security` OR `Engineers_Security`) |
| `gc-ctb-dev-web` (`...803`) | `internal-ctb-dev-frontend-private-1131377327.us-gov-west-1.elb.amazonaws.com` | TCP 80 | `aws-gc-app-con-grp` | `jz-all-users-zpa-segment-grp` | **all authenticated users** (no identity condition) |
| `gc-ctb-web` (`...792`) | `ctb.gc.jetzero.aero` | TCP 80, 443 | `aws-gc-app-con-grp` | `jz-all-users-zpa-segment-grp` | **all authenticated users** (no identity condition) |
| `gc-fsxtank0-smb` (`...772`) | `fsxtank0.gc.jetzero.aero` | TCP 445 | `aws-gc-app-con-grp` | `gc-engineers-zpa-segment-grp` | (`NX_TC_Security` OR `Engineers_Security`) |
| `gc-jz-lic` (`...806`) | `jz-lic.gc.jetzero.aero` | TCP 1-65535; UDP 1-65535 | `aws-gc-app-con-grp` | `gc-engineers-zpa-segment-grp` | (`NX_TC_Security` OR `Engineers_Security`) |
| `gc-license-servers` (`...766`) | `tc-glo.gc.jetzero.aero`, `tc-lic.gc.jetzero.aero` | TCP 1-65535; UDP 1-65535 | `aws-gc-app-con-grp` | `gc-engineers-zpa-segment-grp` | (`NX_TC_Security` OR `Engineers_Security`) |
| `gc-map-web` (`...791`) | `map.gc.jetzero.aero` | TCP 80, 443 | `aws-gc-app-con-grp` | `jz-all-users-zpa-segment-grp` | **all authenticated users** (no identity condition) |
| `gc-pointwise-licproxy` (`...824`) | `lp.jetzero.us` | TCP 6800-6820; UDP 1-65535 | `aws-gc-app-con-grp` | `gc-engineers-zpa-segment-grp` | (`NX_TC_Security` OR `Engineers_Security`) |
| `gc-portal-web` (`...802`) | `portal.gc.jetzero.aero` | TCP 5000, 5001, 5050, 8080 | `aws-gc-app-con-grp` | `jz-all-users-zpa-segment-grp` | **all authenticated users** (no identity condition) |
| `gc-syndeia` (`...818`) | `syndeia.gc.jetzero.aero`, `172.30.1.249` | TCP 5053, 5055, 9443 | `aws-gc-app-con-grp` | `gc-engineers-zpa-segment-grp` | (`NX_TC_Security` OR `Engineers_Security`) |
| `gc-syndeia-rlm-admin` (`...819`) | `syndeia.gc.jetzero.aero`, `172.30.1.249` | TCP 5054 | `aws-gc-app-con-grp` | `gc-admin-zpa-segment-grp` | (`zpa-gc-admin`) |
| `gc-teamcenter` (`...767`) | `acp.gc.jetzero.aero`, `sandbox.gc.jetzero.aero`, `prd.gc.jetzero.aero`, `dev1.gc.jetzero.aero` | TCP 80, 443, 3000, 4544, 8080 | `aws-gc-app-con-grp` | `gc-engineers-zpa-segment-grp` | (`NX_TC_Security` OR `Engineers_Security`) |
| `gc-teamworkcloud` (`...793`) | `teamworkcloud.jetzero.aero`, `172.30.1.228` | TCP 3579, 8111, 8443, 10002 | `aws-gc-app-con-grp` | `gc-engineers-zpa-segment-grp` | (`NX_TC_Security` OR `Engineers_Security`) |
| `lgb-ad-services` (`...755`) | `corp.jetzero.aero`, `lgb-dc1.corp.jetzero.aero` | TCP 53, 88, 135, 389, 445, 464; UDP 53, 88, 389, 464 | `lgb-pve-zpa-app-con-grp` | `lgb-zpa-segment-grp` | **all authenticated users** (no identity condition) |
| `lgb-chat-web` (`...830`) | `chat.corp.jetzero.aero` | TCP 80, 443 | `lgb-pve-zpa-app-con-grp` | `lgb-jzusers-zpa-segment-grp` | (`Grp-ZPA-Access-JZUsers` OR `zpa-lgb-admin`) |
| `lgb-corp-ad-smb` (`...756`) | `*.corp.jetzero.aero` | TCP 53, 88, 135, 389, 445, 464; UDP 53, 88, 389, 464 | `lgb-pve-zpa-app-con-grp` | `lgb-dfs-zpa-segment-grp` | **all authenticated users** (no identity condition) |
| `lgb-dc1-rdp` (`...760`) | `10.1.130.10`, `lgb-dc1.corp.jetzero.aero` | TCP 3389 | `lgb-pve-zpa-app-con-grp` | `lgb-admin-zpa-segment-grp` | (`zpa-lgb-admin`) |
| `LGB-DFS1-RDP` (`...739`) | `lgb-dfs1.corp.jetzero.aero`, `10.1.130.108` | TCP 3389 | `lgb-pve-zpa-app-con-grp` | `lgb-admin-zpa-segment-grp` | (`zpa-lgb-admin`) |
| `lgb-dfs1-smb` (`...761`) | `lgb-dfs1.corp.jetzero.aero` | TCP 445 | `lgb-pve-zpa-app-con-grp` | `lgb-dfs-zpa-segment-grp` | **all authenticated users** (no identity condition) |
| `lgb-facilities-web` (`...831`) | `facilities.corp.jetzero.aero` | TCP 80, 443 | `lgb-pve-zpa-app-con-grp` | `lgb-jzusers-zpa-segment-grp` | (`Grp-ZPA-Access-JZUsers` OR `zpa-lgb-admin`) |
| `lgb-help-web` (`...790`) | `help.corp.jetzero.aero` | TCP 80, 443 | `lgb-pve-zpa-app-con-grp` | `lgb-glpi-zpa-segment-grp` | (`Grp-ZPA-Access-JZUsers` OR `zpa-lgb-admin` OR `Grp-ZPA-External-GLPI`) |
| `lgb-henderson-10-1-3-30-rdp` (`...813`) | `10.1.3.30` | TCP 3389; UDP 3389 | `lgb-pve-zpa-app-con-grp` | `lgb-henderson-rdp-zpa-segment-grp` | (user `Chris Henderson (Chris.Henderson@jetzero.aero)` OR `zpa-lgb-admin`) |
| `lgb-homies-web` (`...800`) | `homies.jetzero.aero`, `10.1.130.60`, `*.homies.jetzero.aero` | TCP 80, 443 | `lgb-pve-zpa-app-con-grp` | `lgb-jzusers-zpa-segment-grp` | (`Grp-ZPA-Access-JZUsers` OR `zpa-lgb-admin`) |
| `lgb-odoo-test-web` (`...832`) | `odoo-test.corp.jetzero.aero` | TCP 80, 443 | `lgb-pve-zpa-app-con-grp` | `lgb-jzusers-zpa-segment-grp` | (`Grp-ZPA-Access-JZUsers` OR `zpa-lgb-admin`) |
| `lgb-pv-deb0-ssh` (`...798`) | `pv-deb0.corp.jetzero.aero`, `10.1.130.100` | TCP 22 | `lgb-pve-zpa-app-con-grp` | `lgb-admin-zpa-segment-grp` | (`zpa-lgb-admin`) |
| `lgb-pve-nodes-web` (`...797`) | `lgb-pve1.corp.jetzero.aero`, `lgb-pve2.corp.jetzero.aero` | TCP 8006 | `lgb-pve-zpa-app-con-grp` | `lgb-admin-zpa-segment-grp` | (`zpa-lgb-admin`) |
| `lgb-pve0` (`...753`) | `lgb-pve0.corp.jetzero.aero`, `10.1.2.20` | TCP 22, 80, 443, 8006 | `lgb-pve-zpa-app-con-grp` | `lgb-admin-zpa-segment-grp` | (`zpa-lgb-admin`) |
| `lgb-winutil0-rdp` (`...774`) | `lgb-winutil0.corp.jetzero.aero` | TCP 3389 | `lgb-pve-zpa-app-con-grp` | `lgb-admin-zpa-segment-grp` | (`zpa-lgb-admin`) |
| `lzgc-awg-web` (`...829`) | `awg.jetzero.us` | TCP 443 | `aws-lzgc-zpa-app-con-grp` | `jz-all-users-zpa-segment-grp` | **all authenticated users** (no identity condition) |

## Shadowed (inert) rules

- `lgb-corp-ad-smb` on `lgb-dfs-zpa-segment-grp`: rule `Allow lgb-dfs-zpa-segment-grp - groups` (order 9) is shadowed by `Allow lgb-dfs-zpa-segment-grp` (order 8). Its conditions — (`Grp-ZPA-Access-JZUsers` OR `Grp-ZPA-LGB-DFSAccess`) — have **no effect** until the earlier rule is removed.
- `lgb-dfs1-smb` on `lgb-dfs-zpa-segment-grp`: rule `Allow lgb-dfs-zpa-segment-grp - groups` (order 9) is shadowed by `Allow lgb-dfs-zpa-segment-grp` (order 8). Its conditions — (`Grp-ZPA-Access-JZUsers` OR `Grp-ZPA-LGB-DFSAccess`) — have **no effect** until the earlier rule is removed.

## Open to all authenticated users

These have no identity condition, so **anyone assigned to the ZPA app in Entra**
can reach them — including external-user accounts.

- `aws-lz-zpa-app-segment-subnet` (`aws-lz-zpa-segment-grp`)
- `gc-ad-services` (`jz-all-users-zpa-segment-grp`)
- `gc-ctb-dev-web` (`jz-all-users-zpa-segment-grp`)
- `gc-ctb-web` (`jz-all-users-zpa-segment-grp`)
- `gc-map-web` (`jz-all-users-zpa-segment-grp`)
- `gc-portal-web` (`jz-all-users-zpa-segment-grp`)
- `lgb-ad-services` (`lgb-zpa-segment-grp`)
- `lgb-corp-ad-smb` (`lgb-dfs-zpa-segment-grp`)
- `lgb-dfs1-smb` (`lgb-dfs-zpa-segment-grp`)
- `lzgc-awg-web` (`jz-all-users-zpa-segment-grp`)

## Rules that apply to every service

No `APP_GROUP` condition, so these are evaluated for all traffic.

- **DENY** — `Block-Sanctioned-Countries` (order 2): (CU OR SY OR BY OR VE OR MM OR SD OR NI OR IR OR KP OR RU OR ZW OR LY OR SO OR YE OR ML OR CF OR CD)

## Identity groups referenced by rules

| Group | Entra Object ID | In SCIM sync | Name source | ZPA SCIM record |
|---|---|---|---|---|
| `Engineers_Security` | `40331db6-1610-44dc-8d62-7d570d834276` | no | **Entra — confirmed** | — (not synced) |
| `Grp-ZPA-Access-JZUsers` | `7d5ac633-053d-4eb9-b95d-c8843a370a42` | yes | **Entra — confirmed** | ⚠️ `Grp-JZ-ZScalerUsers` (differs) |
| `Grp-ZPA-External-GLPI` | `04147f89-3338-4853-ad8b-7e31bef94447` | no | **Entra — confirmed** | — (not synced) |
| `Grp-ZPA-LGB-DFSAccess` | `1dc0148f-4ee3-4443-b2c2-1a084c000c4d` | no | **Entra — confirmed** | — (not synced) |
| `NX_TC_Security` | `043c783a-9c23-4aac-8ddb-daf1a16a7d9b` | no | **Entra — confirmed** | — (not synced) |
| `zpa-gc-admin` | `a1fac989-d432-41b2-a5a1-155e18b3ad1f` | no | **Entra — confirmed** | — (not synced) |
| `zpa-lgb-admin` | `96e38cc3-e263-4edc-b99f-d26245bd9577` | no | **Entra — confirmed** | — (not synced) |

> **Two independent caveats — don't conflate them.**
>
> 1. *Which* groups sync is authoritative here; their **names** are not. A SCIM
>    group's name is what it was called when provisioned and does **not** follow a
>    later rename in Entra. `7d5ac633` is a live example: Entra says
>    `Grp-ZPA-Access-JZUsers`, the SCIM record still says `Grp-JZ-ZScalerUsers`.
>    Only Entra is authoritative for a current name — hence the ⚠️ column above.
> 2. SCIM scope and the Entra SAML groups claim are configured **separately**, so a
>    group absent from the sync can still gate correctly (`NX_TC_Security` does).
>    "In SCIM sync = no" is not a fault.

Rules match on **Object ID**, never on name, so a stale name is cosmetic — but it
will mislead anyone reasoning about which group to add someone to.

## Individual users named by rules (single-user grants)

These rules gate on one person via a SAML **user** attribute, not a group.
Prefer `objectId` (immutable Entra GUID); `email`/`upn` values drift on rename.

| User | Matched on | Value |
|---|---|---|
| Chris Henderson (Chris.Henderson@jetzero.aero) | `objectId` | `9bab39e6-0274-43df-8fcf-7bd3c190d3fb` |

