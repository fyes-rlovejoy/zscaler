# aws-lzgc App Connectors (GovCloud landing zone, us-gov-east-1)

A second, separate GovCloud environment ("lzgc") with its own pair of App
Connectors. **Not** managed by this repo's CloudFormation: the instances are
Terraform-managed by the landing-zone owner. This repo only did the ZPA side and
the one-time on-box enrollment.

Enrolled and verified 2026-11-10: both `ZPN_STATUS_AUTHENTICATED`, v26.55.8.

## Environment

| Item | Value |
|---|---|
| Account | `702620510598` (profile `702620510598_jz-gov-platform-admin`) |
| Region | `us-gov-east-1` |
| VPC | `jz-net-zscaler-prod-uge1-vpc-main-01` `vpc-080345f4411f4986e` (`172.24.0.0/23`) |
| Subnets | `subnet-00d3e48ae19e97121` `172.24.0.192/26` (1a), `subnet-033d00ed4ee5e5338` `172.24.1.0/26` (1b) |
| Route table | `rtb-08d3d28441d9bfff5`: `172.24.0.0/16` -> TGW `tgw-0b0c6227d7b328568`, `0.0.0.0/0` -> `nat-01d0f220f105a815a` (egress IP `18.253.100.72`) |
| Connector SG | `sg-02693876abe1dc8a7` (all egress; ingress 22 from VPC, all from `172.16.0.0/12`) |
| AMI | `ami-0e3e8a4a812c7131a` `zpa-connector-el9-2026.07` (Marketplace `by1wc5269g0048ix2nqvr0362`) |
| Key pair | `jz-prod-zscaler-keypair-linux` (private key in Secrets Manager `jz-gov-linux-prod-key-pair-secret`, field `private_key`) |
| Jump host | `gc-acrpjmpp001` `i-00939857e08bb3c09` `172.24.0.217` (Windows, SSM Online) |
| TGW spokes | VPC attachments from accounts `702632938138`, `702623666277` + a TGW peering |

| Connector | Instance | IP | AZ |
|---|---|---|---|
| `gc-azpavpnp001` | `i-0079d690d91bce8d0` | `172.24.0.216` | 1a |
| `gc-azpavpnp002` | `i-083c385c5b605e293` | `172.24.1.17` | 1b |

## ZPA objects

| Object | Name | ID |
|---|---|---|
| Connector group | `aws-lzgc-zpa-app-con-grp` (Virginia, versionProfile Default/0, upgrade Mon 07:00) | `72058199628316825` |
| Provisioning key | `aws-lzgc-zpa-app-con-key` (maxUsage 1000, enrollment cert 2875) | `3489` |

| Server group | `aws-lzgc-zpa-server-grp` (dynamicDiscovery, -> `aws-lzgc-zpa-app-con-grp`) | `72058199628316828` |
| App segment | `lzgc-awg-web`: `awg.jetzero.us` TCP 443, in `jz-all-users-zpa-segment-grp` (`...764`, open rule `...771`) | `72058199628316829` |

## Published apps

### AWG (new) — `awg.jetzero.us` (2026-11-10)

| Item | Value |
|---|---|
| Account / region | `702632938138` / `us-gov-east-1`, VPC `jz-gov-genserv-prod-usge1-workload-vpc` `vpc-00e35e765df6172cc` (`172.24.128.0/23`) |
| DNS | public zone `jetzero.us` lives in the ORIGINAL GovCloud acct `341370882819` (Route 53 `Z06378353SEMDDH8XJ5HR`); `awg.jetzero.us` CNAME -> `jz-gov-prod-uge1-awg-app-nlb-fe1a63dc345529d0.elb.us-gov-east-1.amazonaws.com` (`172.24.128.203`, `172.24.129.233`) |
| NLB | internal, **TCP 443 -> instance TCP 80** (pass-through, no TLS), no NLB SG, `preserve_client_ip=true` |
| Target | ASG `jz-gov-prod-uge1-awg-app-asg`, `i-0be3c3b8b93fbd3b1` `172.24.128.14`, SG `jz-gov-prod-uge1-awg-app-sg` `sg-09bc2922823b44e32` |
| Access | all authenticated users (`jz-all-users`) |

The old AWG (`awg-web` `172.32.8.199` behind public `awg-alb`, acct `341370882819`
us-gov-west-1) is a different server and is not published through ZPA.

**Source IP the target sees** = the connector's private IP (NLB preserves the
client IP, and over ZPA the client is the connector): `172.24.0.216` or
`172.24.1.17`. The SG must therefore allow **TCP 80 from `172.24.0.192/26` and
`172.24.1.0/26`** — the NLB forwards to :80, so 80, not 443.

Blockers (AWG side is IaC, owned elsewhere — no direct AWS edits):
- [ ] Connectors -> AWG :80 blocked by SG. Memo offers IaC team two options, no
      preference (Rob's call): (A) SG ingress TCP 80 from `172.24.0.192/26` +
      `172.24.1.0/26` on `sg-09bc2922823b44e32`, preserve_client_ip stays on; (B) turn
      OFF `preserve_client_ip` on target group `jz-gov-prod-uge1-awg-app-nlb` -> source
      = NLB IPs, already allowed on :80. Verified 2026-11-10: TCP from the connector VPC to NLB:443
      and instance:80 fails today.
- [ ] TLS: NLB is plain TCP pass-through to an HTTP :80 backend, so
      `https://awg.jetzero.us` fails the handshake. Needs an NLB TLS listener with an
      ACM cert for `awg.jetzero.us` (DNS validation record must be added by hand in the
      341370882819 zone; ACM can't do it cross-account), or HTTPS on the instance. Until then test with
      `http://awg.jetzero.us:443/` (current backend is a Python SimpleHTTP test page).

## Why they weren't enrolled

The Terraform user-data only installs the CloudWatch agent; it never writes a
provisioning key. `zpa-connector` crash-looped with
`Cannot get provisioning key` and systemd gave up (`start request repeated too
quickly`). The appliance has no SSM agent, so the instances never appear in SSM
even though the role has `AmazonSSMManagedInstanceCore`.

## How they were enrolled (manual, one-time)

SSH over an SSM port-forward through the jump host (keeps keys out of SSM
command history), login user **`admin`** (passwordless sudo):

```bash
aws ssm start-session --target i-00939857e08bb3c09 \
  --document-name AWS-StartPortForwardingSessionToRemoteHost \
  --parameters '{"host":["172.24.0.216"],"portNumber":["22"],"localPortNumber":["22201"]}'
# then, in another shell:
scp -i conn.pem -P 22201 pk.txt admin@127.0.0.1:/tmp/pk.txt
ssh -i conn.pem -p 22201 admin@127.0.0.1 '
  sudo install -o zscaler -g zscaler -m 640 /tmp/pk.txt /opt/zscaler/var/provision_key
  shred -u /tmp/pk.txt
  sudo systemctl reset-failed zpa-connector && sudo systemctl restart zpa-connector'
```

Enrollment state lives in `/opt/zscaler/var` and survives reboots, but **not**
instance replacement. If Terraform replaces an instance, it comes up unenrolled.

## Terraform owner: user-data to add

So replacements self-enroll. Requires the key in SSM in this account and
`ssm:GetParameter` (+ `kms:Decrypt` for the SecureString's key) on the instance
role.

```bash
# --- ZPA App Connector enrollment ---
PK_PARAM=/zscaler/zpa/provisioning-key
if [ ! -s /opt/zscaler/var/provision_key ]; then
  aws ssm get-parameter --region "${REGION}" --name "${PK_PARAM}" \
    --with-decryption --query Parameter.Value --output text \
    > /opt/zscaler/var/provision_key
  # connector child runs as 'zscaler'; root-only 0600 breaks enrollment (D9)
  chown zscaler:zscaler /opt/zscaler/var/provision_key
  chmod 640 /opt/zscaler/var/provision_key
  systemctl reset-failed zpa-connector || true
  systemctl restart zpa-connector
fi
```

Note: the AMI may not ship the AWS CLI; if not, fetch with `curl` + SigV4 or
install the CLI first (the existing user-data already curls from S3).

## Open items

- [ ] Provisioning key -> Secrets Manager `zscaler/zpa/aws-lzgc-provisioning-key`
      (`702620510598`/`us-gov-east-1`). Org SCP `p-exg3nko3` explicitly denies
      `secretsmanager:CreateSecret` to the platform-admin SSO role, so the IaC team
      must create it (placeholder value + ignore_changes), then Rob sets the value
      with put-secret-value (asked IaC to allow PutSecretValue for jz-gov-platform-admin). Memo to IaC team: https://claude.ai/artifact/GfVsEivDpRWgLyoA6nfpWm
- [ ] Hand the user-data snippet above to the Terraform owner.
- [x] First lzgc app: AWG (`awg.jetzero.us`), see Published apps. Further apps reuse `aws-lzgc-zpa-server-grp`.
