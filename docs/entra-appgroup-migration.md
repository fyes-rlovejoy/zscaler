# DO NOT DO — rejected: moving the ZPA groups claim to `ApplicationGroup`

> **Decision 2026-08-07: do not execute this.** Kept as a reference, not a plan. See
> [decisions.md](decisions.md) **D10**.
>
> The procedure below is *correct* — it would work if followed exactly. It is rejected on
> **risk versus benefit**, not on accuracy. Do not run it because someone finds this file and
> assumes it is pending work.

**Why rejected:**

- **Its driver is gone.** The reason to do it was gating on an engineering M365 group. That
  was solved with `Engineers_Security` (`40331db6-1610-44dc-8d62-7d570d834276`) — a security
  group holding those M365 members — which works under the existing `SecurityGroup` claim
  with no Entra SSO change at all.
- **The blast radius is the whole estate.** `ApplicationGroup` **replaces** security-group
  emission rather than adding to it, so the instant it is flipped every gating group that is
  not assigned goes dark: gc-admin RDP/SSH, lgb admin, Proxmox, GLPI, homies, DFS and all
  engineering apps. Six groups must be assigned first, in the right order.
- **It fails gradually, which is worse.** Claims are minted at login, so a mistake would not
  show up as one clean outage — it would surface as scattered, confusing denials over hours
  as people re-authenticate.
- **It adds permanent overhead.** Every future gating group would then need *two* steps
  (assign to the app **and** reference in the rule) instead of one, forever, with silent
  failure as the penalty for forgetting.

**What is accepted by not doing it:** the **>150-group overage** stays unmitigated. Under
`SecurityGroup` every security group a user belongs to is emitted, so a user past the SAML
limit receives a Graph link ZPA cannot follow and is denied **silently** while everyone else
works. This is a live, accepted risk — recorded in
[troubleshooting.md](troubleshooting.md) as the thing to suspect for a **single-user-only**
failure that survives a re-login. Revisit only if that actually happens, or if group sprawl
starts approaching the limit.

**What is still worth reading here:** the *"What assignment does and does not do"* section
below. It is the authoritative note on how Entra app assignment, `groupMembershipClaims` and
ZPA access rules relate — three things that were each assumed wrong at least once during the
work of 2026-08-07. That part is reference material regardless of this decision.

---

## The app

| | |
|---|---|
| Enterprise app | **`Zscaler Private Access (ZPA)`** |
| appId | `2a045b1b-5f31-40c6-96b2-a9708fc27552` |
| Object id (app registration) | `bc81b640-a7e0-4dba-b731-973a4d4fa735` |
| Identifier URI | `https://samlsp.zpagov.us/auth/metadata/72058199628316717` |

The identifier embeds ZPA USER IdP `72058199628316717` — that is how you know it is the right
app. **Not** `ZScaler ZIA SSO` (`zscalergov.net`), which is a different product and whose
groups claim emits `cloud_displayname`.

## What assignment does and does not do

Three mechanisms get conflated here. They are independent:

| Mechanism | Controlled by | Governs |
|---|---|---|
| **Can the user log into ZPA at all?** | Entra **app assignment** (when *User assignment required* = Yes) | Authentication to the app |
| **Which groups ride in the assertion?** | **`groupMembershipClaims`** | What rules can match on |
| **What can they reach?** | **ZPA access rules** | Services |

Consequences worth stating plainly, because each has been assumed wrong at least once:

- **Assigning a group does NOT put it in the claim** while the scope is `SecurityGroup`.
  Assignment only feeds the claim under `ApplicationGroup`. Assigning the `Engineers` M365
  group and changing nothing else achieves nothing for gating.
- **`groupMembershipClaims` is a single value, not a union.** It is one of `None` /
  `SecurityGroup` / `DirectoryRole` / `ApplicationGroup` / `All`. `ApplicationGroup`
  **replaces** security-group emission — you do *not* get "all security groups plus the
  assigned ones". This is the entire reason Step 1 below must assign every group already used
  by a rule: unassigned security groups stop being emitted the moment you flip.
- **`"All"` is the only superset** (security + M365 + distribution). It needs no assignments,
  but emits every group a user belongs to, which makes the >150-group overage *worse*. It is
  the opposite trade from this runbook.
- **Assignment does grant login.** If *User assignment required* = Yes, assigning a group lets
  all its members authenticate to ZPA. The design of `Grp-ZPA-Access-ExternalUsers` — assigned
  but deliberately referenced by no rule — only makes sense under that setting, so assume it
  is Yes until the `appRoleAssignmentRequired` pre-check says otherwise.
- Therefore assigning a group while leaving the claim at `SecurityGroup` produces the
  `ExternalUsers` outcome by accident: its members can log into ZPA and reach **nothing**.

> **Cheaper alternative to this whole runbook.** If the only goal is to gate on a group that
> happens to be M365, a **security group mirroring it** (dynamic, if membership should not be
> maintained twice) referenced by the rule achieves the same thing with no claim change, no
> login-scope side effect, and no assignment sequence. Do the `ApplicationGroup` migration when
> you want the **overage fix** on its own merits — not merely to accommodate one group type.

---

# Everything below is the REJECTED procedure — DO NOT EXECUTE

Retained only so the decision can be reversed on evidence rather than re-derived from
scratch. If you are reading this as a task list, stop and read D10 in
[decisions.md](decisions.md) first.

## Pre-checks

1. **Entra ID P1** — group-based app assignment requires it. Without P1 you can only assign
   individual users, and this plan does not work.
2. **Is assignment already required?** This decides whether assigning groups changes who can
   use ZPA at all:
   ```
   GET https://graph.microsoft.com/v1.0/servicePrincipals?$filter=appId eq '2a045b1b-5f31-40c6-96b2-a9708fc27552'&$select=id,displayName,appRoleAssignmentRequired
   ```
   - `appRoleAssignmentRequired: true` → assignment already gates app access; the groups
     below are probably mostly assigned already.
   - `false` → anyone in the tenant can use ZPA today. Assigning groups will **not** restrict
     that by itself, but after the switch assignment additionally controls the claim.
3. **What is assigned right now** (`{spId}` from step 2):
   ```
   GET https://graph.microsoft.com/v1.0/servicePrincipals/{spId}/appRoleAssignedTo?$select=principalId,principalDisplayName,principalType
   ```
   Save this output — it is your rollback reference.
4. **Confirm the `Engineers` group's type and id:**
   ```
   GET https://graph.microsoft.com/v1.0/groups/{id}?$select=id,displayName,groupTypes,securityEnabled,mailEnabled
   ```
   `groupTypes: ["Unified"]` = M365 group.

## Step 1 — assign every group the rules depend on

Generated from live ZPA rules. **If any of these is unassigned when you flip the setting, the
listed rules deny.**

| Group | Object ID | Rules that break if unassigned |
|---|---|---|
| `Grp-ZPA-Access-JZUsers` | `7d5ac633-053d-4eb9-b95d-c8843a370a42` | `...796` lgb-dfs groups (order 9); `...801` lgb-jzusers (order 10) |
| `NX_TC_Security` | `043c783a-9c23-4aac-8ddb-daf1a16a7d9b` | `...769` gc-engineers (order 6) |
| `Engineers_Security` | `40331db6-1610-44dc-8d62-7d570d834276` | `...769` gc-engineers (order 6) |
| `zpa-gc-admin` | `a1fac989-d432-41b2-a5a1-155e18b3ad1f` | `...768` gc-admin (order 5) |
| `zpa-lgb-admin` | `96e38cc3-e263-4edc-b99f-d26245bd9577` | `...759` lgb-admin (order 4); `...801` lgb-jzusers (order 10) |
| `Grp-ZPA-LGB-DFSAccess` | `1dc0148f-4ee3-4443-b2c2-1a084c000c4d` | `...796` lgb-dfs groups (order 9) |

Regenerate this list any time with:

```bash
./scripts/zpa-access-matrix.py     # docs/access-matrix.md, "Identity groups referenced by rules"
```

**Also keep assigned** (they gate nothing, but they control *app access* — a separate
concern that survives this change):

| Group | Object ID | Why |
|---|---|---|
| `Grp-ZPA-Access-ExternalUsers` | `90378717-d607-4f2c-b0a6-d66c0004ed82` | Exists specifically to let non-JZ users onto ZPA via app assignment |
| `Grp-ZPA-Access-IT` | `e3fe58f8-6e11-4b38-aad0-5a32571c0838` | Currently maps to no rule; keep whatever access it grants today |

Plus the general user population, however it is currently assigned.

> ⚠️ **Do not remove any existing assignment.** This step is purely additive. Removing an
> assignment now would cut app access, which is a different and larger blast radius.

**Where:** Entra admin center → **Enterprise applications** → `Zscaler Private Access (ZPA)`
→ **Users and groups** → **Add user/group** → pick the group → assign the **User** role.

## Step 2 — verify the assignments before touching the claim

Re-run the `appRoleAssignedTo` query from pre-check 3 and confirm all six Step-1 Object IDs
appear. Do not proceed until they do.

## Step 3 — flip the claim

**Entra admin center → Enterprise applications → `Zscaler Private Access (ZPA)` →
Single sign-on → Attributes & Claims → edit the `groups` claim →
select "Groups assigned to the application".**

Use this UI path rather than editing the manifest directly — it keeps the claim name and
source consistent. If you do edit the manifest, the equivalent is:

```json
"groupMembershipClaims": "ApplicationGroup"
```

**While you are in that blade, confirm Source attribute = `Group ID`.** Every ZPA rule
matches Object-ID GUIDs. If this is ever set to *Cloud display name* or sAMAccountName, all
gating breaks at once — the `ZScaler ZIA SSO` app is a live example of that misconfiguration
(`optionalClaims.saml2Token` → `cloud_displayname`).

## Step 4 — test

Claims are minted at login, so **nothing changes for existing sessions.** The new behaviour
appears only as people re-authenticate — a gradual rollout, which means a bad state would
also surface gradually rather than as one obvious outage. Test deliberately:

1. One admin account: ZCC **Logout → Login**, then reach an admin app (`utility-win0` RDP).
2. One engineer: Logout → Login, then `prd.gc.jetzero.aero:3000` and `fsxtank0` SMB.
3. One JZ user: Logout → Login, then `help.corp.jetzero.aero` (GLPI).
4. John (Engineers M365 group): Logout → Login, then an engineering app. **This is the case
   the whole change is for** — it should work now and could not have before.

Read the ZPA **Access Log** for each. `BRK_MT_SETUP_FAIL_NO_POLICY_FOUND` means that group is
not reaching the claim — almost certainly a missed assignment from Step 1.

## Rollback

Set the claim back to **Security groups** (`groupMembershipClaims: "SecurityGroup"`). Takes
effect at next login; users with live sessions are unaffected throughout. The Step-1
assignments are harmless to leave in place, so rollback is a single setting change and does
not require undoing anything else.

## After the change — what stays true

- **Nesting still does not work.** The claim carries **direct** memberships only, whatever the
  scope. A group nested inside an assigned group is not emitted. This is why admins are OR'd
  into user rules explicitly (see `app-segments.md`, "Admins do not inherit user access").
- **Directory roles are not included** by `ApplicationGroup`.
- **Every new gating group now needs two steps:** assign it to the app *and* reference it in
  the rule. Under `SecurityGroup` only the rule was needed. This is the ongoing cost of the
  change, and the most likely future foot-gun — if a new rule denies unexpectedly, check the
  assignment first.
