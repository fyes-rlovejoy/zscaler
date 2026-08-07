# Decision log

Chronological record of design decisions and the reasoning behind them, so
future changes are made with the original intent in view.

## D1 — Place connectors in new private subnets, not existing ones
**Decision:** Create two dedicated `/28` private subnets for App Connectors
rather than reusing the general/ctb private subnets.
**Why:** Clean blast-radius and tagging boundary; lets us reason about and
restrict the connector tier independently. Cost is negligible (subnets are free).

## D2 — `/28` subnet size (11 usable IPs per AZ)
**Decision:** `172.32.10.192/28` (1a) + `172.32.10.208/28` (1b).
**Why:** "Small" per the requirement. A handful of connectors per AZ is plenty;
ASG `MaxSize=4` total fits easily. Carved contiguously after the existing
`ctb` subnets in the `172.32.10.0/24` block, leaving `.224/28` for a possible
3rd AZ. **Reversible-ish:** subnet CIDR can't change after creation, but the
stack can be extended with more/larger subnets later.

## D3 — Reuse the existing private route table (NAT egress)
**Decision:** Associate new subnets with `general-rtb-private-us-gov-west-1`
(`rtb-07aa95919af0e668f`) instead of creating a new RT.
**Why:** That RT already provides everything connectors need — `0.0.0.0/0` → NAT
(reach Zscaler cloud), `172.30.0.0/16` → TC VPC (reach peered private apps), and
the S3 gateway endpoint. No new routing to maintain.

## D4 — Auto Scaling Group, desired=2
**Decision:** One ASG spanning both subnets, `desired=2` (one connector per AZ),
`min=2 max=4`, EC2 health checks, rolling updates one-at-a-time.
**Why:** ZPA needs ≥2 connectors for HA. ASG self-heals on instance failure and
makes AMI/version upgrades a controlled rolling replace. Trade-off: replaced
instances enroll as *new* connectors — stale entries are pruned via the ZPA
portal/API in phase 2.

## D5 — Marketplace AMI pinned, IMDSv2, encrypted root
**Decision:** Pin `ami-0205b8fb8ca4d9883` (`zpa-connector-el9-2026.05`,
Marketplace product `by1wc5269g0048ix2nqvr0362`) as a parameter; enforce IMDSv2;
override the root volume (`/dev/xvda`, 64 GiB) to **encrypted gp3**.
**Why:** Reproducible deploys; the raw Marketplace AMI ships an unencrypted
root, which we don't want in GovCloud. AMI is a parameter so version upgrades
are a one-line change + rolling update.
**Correction (2026-06-25):** the first attempt used `ami-00814956d4ff7ac6c`
(`...pricpa...`, product `i7l2axzva5jclhk90srmtkgv`) — that is the **ZIA Cloud
Connector**, not the ZPA App Connector. Re-discovered the correct ZPA App
Connector AMI and switched. Root device also changed `/dev/sda1` → `/dev/xvda`
and min size 16 → 64 GiB to match the EL9 image.

## D6 — Provisioning key via SSM SecureString, fetched at boot
**Decision:** The ZPA provisioning key lives in SSM Parameter Store
(SecureString). User-data reads it at boot via the instance role; only the
parameter **name** appears in the template. Parameter typed as `String` (not
`AWS::SSM::Parameter::Name`) so infra can deploy before the key exists.
**Why:** Keeps the secret out of the template, launch-template user-data, git,
and CloudFormation history. The instance role can read exactly one parameter.
Note: ZPA provisioning keys are *enrollment tokens* with a max-use count and
expiry (not long-lived secrets), but we still treat them as secrets.
**Alternative rejected:** injecting the key as a `NoEcho` parameter into
user-data — still retrievable via `ec2:DescribeLaunchTemplateVersions` and
on-box, so weaker.

## D7 — Admin via SSM Session Manager, zero inbound by default
**Decision:** No inbound SG rules by default; administration through SSM Session
Manager. Optional `AllowSshCidr` adds a single restricted `:22` rule for
break-glass.
**Why:** Smallest attack surface; no key-pair sprawl; auditable session access.

## D8 — Two stacks (network / compute), cross-stack exports
**Decision:** `01-network.yaml` exports subnet + VPC IDs; `02-app-connectors.yaml`
imports them via `Fn::ImportValue` keyed on the network stack name.
**Why:** Separates the slow-changing network from the iterated compute layer;
lets us update the ASG/launch template without touching subnets. Matches the
user's phased plan (network → connectors → API).

## D9 — provision_key must be owned by the `zscaler` user (enrollment bug)
**Decision:** User-data writes `/opt/zscaler/var/provision_key` then
`chown zscaler:zscaler` + `chmod 640` it (was `chmod 600` root:root — broken).
**Why:** The `zpa-connector-child` process runs as the **`zscaler`** user, not
root. A `root:root 0600` key is unreadable by it, so the connector logged
`Cannot get provisioning key, please check if provision_key exists in the current
working directory` on a loop and **never enrolled** (`usageCount` stayed 0) even
though the file was present, the key was valid, and the network reached the Gov
cloud. Root-caused on 2026-06-25 by SSHing into a debug connector and reading
`journalctl -u zpa-connector`; `chown` to the `zscaler` user → immediate broker
connection (`broker8a.pdx2.zpagov.us:443`) and `ZPN_STATUS_AUTHENTICATED`.
**Lesson:** the connector reaches the cloud over **IPv4** (`config.zpagov.us` and
`broker*.pdx2.zpagov.us`); the appliance has no SSM agent, so debugging needs SSH
via a bastion. See [deployment.md](deployment.md#troubleshooting).

## D10 — keep the Entra groups claim on `SecurityGroup`; do **not** move to `ApplicationGroup`
**Decision:** Leave the ZPA enterprise app's `groupMembershipClaims` as **`SecurityGroup`**.
Gate only on **security** groups. Where a mail/M365 group needs to drive access, mirror its
membership into a security group (as `Engineers_Security` `40331db6-…` does for the
engineering M365 groups) rather than widening the claim.
**Why:** `ApplicationGroup` **replaces** security-group emission instead of adding to it, so
flipping it makes every unassigned gating group invisible at once — gc-admin RDP/SSH, lgb
admin, Proxmox, GLPI, homies, DFS and all engineering apps. Six groups would have to be
assigned first, in order. Worse, claims are minted at login, so an error would surface as
scattered denials over hours rather than one clean outage. It would also add permanent
overhead: every future gating group would need assignment *and* a rule reference, with silent
failure as the penalty for forgetting. The only thing it bought us — gating on an M365 group —
was obtained for free with a mirrored security group.
**Accepted risk:** the **>150-group SAML overage** stays unmitigated. A user in more than ~150
security groups gets a Graph link instead of the group list; ZPA cannot follow it and denies
that user **silently** while everyone else works. Tell: a **single-user-only** failure that
survives a ZCC re-login. Recorded in [troubleshooting.md](troubleshooting.md).
**Revisit if:** that overage is actually observed, or group sprawl approaches the limit. The
full procedure is preserved, marked do-not-do, in
[entra-appgroup-migration.md](entra-appgroup-migration.md).
**Also settled here:** gate only on groups that are `securityEnabled` and not
`groupTypes: ["Unified"]`. A wrong-type operand never matches and reads as a working config —
it cost us a same-day add-and-remove of the `Engineering` M365 group (`a5f4a1b9-…`) on rule
`...769`.

---
_Open items / revisit later:_
- Connector group strategy & naming (phase 2, ZPA portal/API).
- Whether to add CloudWatch agent / log shipping from connectors.
- Confirm `m5.large` sizing against expected user concurrency.
