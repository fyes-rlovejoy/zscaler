# Runbook — move the ZPA groups claim to `ApplicationGroup`

Switch the Entra groups claim from `SecurityGroup` to `ApplicationGroup` (UI: *"Groups
assigned to the application"*) so that **only groups assigned to the ZPA app** are emitted.

> **Status 2026-08-07: not done, and no longer urgent.** The immediate driver — gating on an
> engineering M365 group — was solved instead with `Engineers_Security`
> (`40331db6-1610-44dc-8d62-7d570d834276`), a security group populated with those M365
> members. That works under the existing `SecurityGroup` claim with no Entra SSO change.
> This runbook remains valid and worth executing for the **overage fix** below, on its own
> merits rather than to accommodate a group type.

**Why bother:**
- **Lets M365 and distribution groups gate.** Under `SecurityGroup` they are never emitted.
  Under `ApplicationGroup`, any *assigned* group is emitted regardless of type — which is the
  only supported way to gate on the `Engineers` M365 group.
- **Eliminates the >150-group overage.** Under `SecurityGroup` every security group a user
  belongs to is emitted; past the SAML limit Entra substitutes a Graph link that ZPA cannot
  follow, and that user is denied **silently** while everyone else works. Restricting the
  claim to ~8 assigned groups removes the risk entirely.

**The one way to get this wrong:** flip the setting before assigning the groups. Under
`ApplicationGroup` an unassigned group is invisible, so every gated rule denies.
**Assign first, flip second.**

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
