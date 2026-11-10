# Zscaler App Connectors — AWS GovCloud

CloudFormation to stand up [Zscaler Private Access (ZPA)](https://www.zscaler.com/products/zscaler-private-access)
**App Connectors** in AWS GovCloud (`us-gov-west-1`), inside the existing
`general-vpc`.

App Connectors are the ZPA data-plane brokers that sit next to your private
applications and build outbound-only tunnels to the Zscaler cloud. Users reach
internal apps through the Zscaler cloud → App Connector path; **no inbound
ports are opened to the connectors**.

## What this deploys

| Layer | Resource | Notes |
|-------|----------|-------|
| Network | 2× `/28` private subnets (one per AZ) | `172.32.10.192/28` (1a), `172.32.10.208/28` (1b) |
| Network | Route table associations | Reuse `general-rtb-private-us-gov-west-1` → NAT egress |
| Compute | Auto Scaling Group (desired=2, spread across both AZs) | Self-healing; one connector per AZ |
| Compute | Launch Template | ZPA App Connector AMI, IMDSv2, encrypted gp3 root |
| Security | Security Group | All egress allowed; **zero ingress** (admin via SSM) |
| Identity | IAM role + instance profile | SSM Session Manager + read provisioning key from SSM |

## Repository layout

```
cloudformation/
  01-network.yaml              # App Connector subnets + RT associations
  02-app-connectors.yaml       # SG, IAM, launch template, ASG
  03-target-access-sg.yaml     # reusable SG: attach to any ZPA target host
  params/
    01-network.params.json
    02-app-connectors.params.json
    03-target-access-sg-tc.params.json
    03-target-access-sg-general.params.json
scripts/
  deploy.sh                    # thin wrapper around aws cloudformation deploy
docs/
  access-matrix.md             # GENERATED: every service + who can reach it
  entra-appgroup-migration.md  # REJECTED (D10): groups claim -> ApplicationGroup. Do not do
  app-segments.md              # published apps: rationale, shadowing, history
  architecture.md              # network + traffic-flow design
  decisions.md                 # decision log (why each choice was made)
  deployment.md                # step-by-step deploy / rollback runbook
  services-to-add.md           # intake list for requested services
  zscaler-api.md               # phase 2: API enrollment notes (WIP)
scripts/
  zpa-access-matrix.py         # regenerates docs/access-matrix.md from live ZPA
```

## Who can reach what

[`docs/access-matrix.md`](docs/access-matrix.md) is the single answer to "which
services are published and which groups have access". It is **generated from the
live ZPA API** — regenerate it after any app-segment or access-rule change:

```bash
./scripts/zpa-access-matrix.py      # rewrites docs/access-matrix.md
```

It resolves access the way ZPA evaluates it (first matching rule by `ruleOrder`
wins), so it also reports rules that are shadowed and therefore inert, and flags
services still open to all authenticated users.

A **pre-commit hook** regenerates it automatically. It is tracked in
`scripts/hooks/`, so enable it once per clone:

```bash
git config core.hooksPath scripts/hooks
```

The hook never blocks a commit — if ZPA or SSM is unreachable it warns and lets the
commit through. It also ignores the generated-date line when deciding whether
anything changed, so committing on a new day doesn't churn the file. To skip it:
`SKIP_ZPA_MATRIX=1 git commit`.

## Environment (discovered 2026-06-25)

- **Account:** `341370882819` (`aws-us-gov` partition)
- **Region:** `us-gov-west-1` (AZs `us-gov-west-1a`, `us-gov-west-1b`)
- **VPC:** `general-vpc` `vpc-09b4dbbf955d7862f` (`172.32.0.0/20`)
- **Private route table:** `rtb-07aa95919af0e668f` (`0.0.0.0/0` → `nat-0830a9934e632a10a`)
- **App Connector AMI:** `ami-0205b8fb8ca4d9883` (`zpa-connector-el9-2026.05`, x86_64, Marketplace product `by1wc5269g0048ix2nqvr0362`)

## Quick start

```bash
# 1. Network — create the two App Connector subnets
./scripts/deploy.sh network

# 2. App Connectors — SG, IAM, launch template, ASG
#    (requires the ZPA provisioning key in SSM first — see docs/deployment.md)
./scripts/deploy.sh connectors
```

See [`docs/deployment.md`](docs/deployment.md) for the full runbook and
[`docs/decisions.md`](docs/decisions.md) for the rationale behind each choice.

## Status

- [x] Network discovery
- [x] CloudFormation written + validated (subnets + ASG/launch template)
- [x] **Network stack deployed** (`zpa-network`): subnets `subnet-085c421a7cb00abb2` (1a), `subnet-0dbc8b2a2eea9086e` (1b)
- [x] **ZPA App Connector Marketplace subscription** active (`by1wc5269g0048ix2nqvr0362`, AMI `ami-0205b8fb8ca4d9883`)
- [x] **Connector stack deployed** (`zpa-app-connectors`). ASG `zpa-app-connectors-zpa-appconnectors`, SG `sg-008f102ef0043d5f1`, LT `lt-09908ff726d3505fa`
- [x] **ZPA API wired** — base `config.zpagov.us`, creds in SSM `/zscaler/zpa/api/*` (see [zpa-api-reference.md](docs/zpa-api-reference.md))
- [x] **Connector group `aws-gc-app-con-grp`** created (id `72058199628316742`, versionProfile Default)
- [x] **Provisioning key** `aws-gc-app-con-grp-key` (id `2468`, maxUsage 1000) minted → SSM `/zscaler/zpa/provisioning-key`
- [x] **ASG scaled to 2** (rolling-updated to launch-template v2 after the enrollment fix)
- [x] **Both connectors enrolled & healthy** — `ZPN_STATUS_AUTHENTICATED` in `aws-gc-app-con-grp`: `172.32.10.200` (1a), `172.32.10.215` (1b), v26.53.4
- [x] **Phase 2b** — apps published (see [app-segments.md](docs/app-segments.md)):
  - **gc**: `*.gc.jetzero.aero` wildcard + `utility-win0` RDP (3389), `tc_prod_sg` firewall rule, end-to-end verified
  - **lgb**: per-app (zero-trust) — `lgb-pve0` (`10.1.2.20`/`lgb-pve0.corp.jetzero.aero`, SSH/HTTP/HTTPS); broad subnet intentionally skipped
  - Cleanup: deleted orphaned `*.jetzero.aero` sample objects; removed unused `AWS`/`Sophos` placeholder connector groups + keys
- [x] **2026-07-29 additions** — `lgb-help-web` (GLPI), `gc-map-web`, `gc-ctb-web`, `gc-teamworkcloud`; DFS/SMB split into `lgb-dfs-zpa-segment-grp` with a staged JZUsers/DFSAccess rule
- [x] **lzgc landing zone (us-gov-east-1, acct `702620510598`), 2026-11-10** — connector group `aws-lzgc-zpa-app-con-grp` (`72058199628316825`), key `aws-lzgc-zpa-app-con-key` (`3489`); Terraform-built `gc-azpavpnp001/002` enrolled manually, both AUTHENTICATED. No apps yet. See [lzgc-connectors.md](docs/lzgc-connectors.md)
- [ ] **SG ingress for map + Teamwork Cloud** — two `authorize-security-group-ingress` calls, see [app-segments.md](docs/app-segments.md#sg-changes-still-needed-for-map--ctb--teamwork-cloud-2026-07-29)
- [ ] **Split-horizon DNS for `teamworkcloud.jetzero.aero`** — resolves to the public `licproxy` IP from the connectors; needs a Route 53 private hosted zone → `172.30.1.228`
- [ ] **Admin-vs-user access** (group-based policy) — wire the Entra `groups` SAML claim when ready; restrict `lgb-pve0` if it's admin-only
- [ ] Verify lgb path (lgb DNS registration of `lgb-pve0`, host firewall to `10.1.2.20`) — not testable from this account

> ✅ **App Connectors live; first apps published.** Users can reach
> `gc.jetzero.aero` (incl. RDP to `utility-win0`) through the aws-gc connectors.
> Publishing strategy: each environment by its own scope bound to its local
> connectors (aws-lz/lgb by subnet, gc by domain) — see
> [app-segments.md](docs/app-segments.md). Enrollment bug fixed earlier: the
> provisioning key must be readable by the `zscaler` user (decision D9).
