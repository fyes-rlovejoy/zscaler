#!/usr/bin/env python3
"""Generate docs/access-matrix.md from live ZPA state.

Every service (app segment), what it targets, which connectors serve it, and
which identity groups can actually reach it -- derived from the ZPA API, not
from hand-maintained notes.

Access is resolved the way ZPA evaluates it: for a given app segment, the
candidate rules are those whose APP_GROUP operand names the segment's segment
group, ordered by ruleOrder. **The first match wins**; later ones are shadowed
and reported as such (this is what makes the staged lgb-dfs rule inert).

Usage:
    scripts/zpa-access-matrix.py [-o docs/access-matrix.md]

Auth is delegated to scripts/zpa-api.sh (creds from SSM, token never printed).
"""

import argparse
import json
import os
import subprocess
import sys
from collections import OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
API = os.path.join(HERE, "zpa-api.sh")
REPO = os.path.dirname(HERE)

# The user IdP whose SCIM groups we use to resolve Entra Object IDs -> names.
USER_IDP_ID = "72058199628316717"

# Names confirmed against Entra itself. These WIN over ZPA's SCIM record.
#
# A SCIM group's name in ZPA reflects what the group was called when it was
# provisioned and does NOT necessarily follow a later rename in Entra.
# 7d5ac633 is exactly that case: Entra says `Grp-ZPA-Access-JZUsers` (confirmed
# by the user 2026-08-07) while ZPA's SCIM record still says
# `Grp-JZ-ZScalerUsers`. So SCIM is authoritative for *which* groups sync, but
# not for their current names -- only Entra is.
# All confirmed from the Entra group list 2026-08-07 (screenshot + user).
ENTRA_VERIFIED_NAMES = {
    "7d5ac633-053d-4eb9-b95d-c8843a370a42": "Grp-ZPA-Access-JZUsers",
    "e3fe58f8-6e11-4b38-aad0-5a32571c0838": "Grp-ZPA-Access-IT",
    "90378717-d607-4f2c-b0a6-d66c0004ed82": "Grp-ZPA-Access-ExternalUsers",
    "1dc0148f-4ee3-4443-b2c2-1a084c000c4d": "Grp-ZPA-LGB-DFSAccess",
    "a1fac989-d432-41b2-a5a1-155e18b3ad1f": "zpa-gc-admin",
    "96e38cc3-e263-4edc-b99f-d26245bd9577": "zpa-lgb-admin",
    "043c783a-9c23-4aac-8ddb-daf1a16a7d9b": "NX_TC_Security",
    "40331db6-1610-44dc-8d62-7d570d834276": "Engineers_Security",
    "04147f89-3338-4853-ad8b-7e31bef94447": "Grp-ZPA-External-GLPI",
    # Superseded 2026-08-07 by Engineers_Security. Kept only so the ID is greppable:
    # it is no longer referenced by any rule. M365/Unified groups are not emitted under
    # groupMembershipClaims=SecurityGroup, so gating on it could never have matched.
    "a5f4a1b9-484d-4224-a734-e402e2a716fe": "Engineering (M365 - superseded, unused)",
    # Not referenced by any rule, so it will not appear in the generated table.
    # Listed here so an operator grepping this file finds it: it is the mail
    # DISTRIBUTION group with the same members as NX_TC_Security. Do NOT gate on
    # it -- a distribution group is not a security group, so it is absent from a
    # "Security groups" SAML claim. NX_TC_Security (043c783a) is the one to use.
    "3bc59318-ad5a-473a-8fa0-e6e4fb81ab9e": "NX/TC Users (distribution - do not gate on)",
}

# Object IDs not confirmed against Entra and not in SCIM scope. Empty as of
# 2026-08-07 -- every group referenced by a rule is now Entra-confirmed above.
# Kept so future additions have an obvious home before someone verifies them.
FALLBACK_GROUP_NAMES = {}

# SAML attribute IDs on the Microsoft user IdP (72058199628316717) that identify an
# INDIVIDUAL user rather than a group. A rule operand with objectType=SAML whose lhs is
# one of these is a *single-user grant* -- its rhs is that user's Entra attribute value,
# not a group Object ID. The groups claim (below) is the only one whose rhs is a group.
GROUPS_SAML_ATTR = "72058199628316728"   # http://schemas.microsoft.com/ws/2008/06/identity/claims/groups
USER_SAML_ATTRS = {
    "72058199628316720": "objectId",     # .../identity/claims/objectidentifier -> Entra user objectId
    "72058199628316725": "email",        # .../ws/2005/05/identity/claims/emailaddress
    "72058199628316724": "upn",          # .../ws/2005/05/identity/claims/name
}

# Individual users named by single-user rules: Entra objectId (or email/UPN) -> label.
USER_VERIFIED_NAMES = {
    "9bab39e6-0274-43df-8fcf-7bd3c190d3fb": "Chris Henderson (Chris.Henderson@jetzero.aero)",
}

IDENTITY_TYPES = ("SAML", "SCIM_GROUP", "SCIM", "POSTURE", "TRUSTED_NETWORK",
                  "COUNTRY_CODE", "PLATFORM", "CLIENT_TYPE", "IDP")


def api(path):
    """GET a ZPA path via zpa-api.sh, return parsed JSON (or None on error)."""
    try:
        out = subprocess.run([API, "GET", path], capture_output=True, text=True,
                             timeout=120, check=True).stdout
    except subprocess.CalledProcessError as e:
        print("ERROR calling %s: %s" % (path, e.stderr.strip()[:200]), file=sys.stderr)
        return None
    try:
        d = json.loads(out)
    except ValueError:
        print("ERROR: non-JSON from %s: %r" % (path, out[:200]), file=sys.stderr)
        return None
    if isinstance(d, dict) and "exception" in d:
        print("ERROR from %s: %s" % (path, d), file=sys.stderr)
        return None
    return d


def listing(path):
    """GET a paged collection, return the full list."""
    d = api(path)
    if d is None:
        return []
    if isinstance(d, list):
        return d
    return d.get("list", []) or []


def ports(obj):
    """Render tcp/udp port ranges compactly: '80, 443, 3000-3010'."""
    def collapse(ranges):
        out = []
        for r in ranges or []:
            lo, hi = str(r.get("from")), str(r.get("to"))
            out.append(lo if lo == hi else "%s-%s" % (lo, hi))
        return out

    parts = []
    tcp = collapse(obj.get("tcpPortRange"))
    udp = collapse(obj.get("udpPortRange"))
    if tcp:
        parts.append("TCP " + ", ".join(tcp))
    if udp:
        parts.append("UDP " + ", ".join(udp))
    return "; ".join(parts) or "-"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--out", default=os.path.join(REPO, "docs", "access-matrix.md"))
    ap.add_argument("--date", default=None,
                    help="Date stamp for the header (default: today, UTC)")
    args = ap.parse_args()

    stamp = args.date
    if stamp is None:
        import datetime
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")

    print("querying ZPA...", file=sys.stderr)
    apps = listing("/mgmtconfig/v1/admin/customers/{cid}/application?pagesize=500")
    seggrps = listing("/mgmtconfig/v1/admin/customers/{cid}/segmentGroup?pagesize=200")
    rules = listing("/mgmtconfig/v1/admin/customers/{cid}/policySet/rules/policyType/ACCESS_POLICY")
    srvgrps = listing("/mgmtconfig/v1/admin/customers/{cid}/serverGroup?pagesize=200")
    scim = listing("/userconfig/v1/customers/{cid}/scimgroup/idpId/%s?pagesize=500" % USER_IDP_ID)

    if not apps or not rules:
        print("FATAL: could not read app segments or access rules", file=sys.stderr)
        return 1

    # Entra Object ID -> group name.
    # Precedence: Entra-confirmed > ZPA SCIM record > docs fallback.
    gname = dict(FALLBACK_GROUP_NAMES)
    scim_name = {}
    synced = set()
    for g in scim:
        oid = g.get("idpGroupId")
        if oid:
            scim_name[oid] = g.get("name")
            gname[oid] = g.get("name")
            synced.add(oid)
    gname.update(ENTRA_VERIFIED_NAMES)

    # server group id -> connector group names (which site serves the app)
    srv_conn = {}
    for s in srvgrps:
        srv_conn[str(s.get("id"))] = [c.get("name") for c in (s.get("appConnectorGroups") or [])]

    seggrp_name = {str(g.get("id")): g.get("name") for g in seggrps}

    def order(r):
        try:
            return int(r.get("ruleOrder") or 0)
        except (TypeError, ValueError):
            return 0

    rules = sorted(rules, key=order)

    def app_group_ids(rule):
        out = set()
        for c in rule.get("conditions", []) or []:
            for o in c.get("operands", []) or []:
                if o.get("objectType") == "APP_GROUP":
                    out.add(str(o.get("rhs")))
        return out

    def identity_desc(rule):
        """Human description of a rule's identity conditions."""
        conds = []
        for c in rule.get("conditions", []) or []:
            ops = [o for o in (c.get("operands") or [])
                   if o.get("objectType") in IDENTITY_TYPES]
            if not ops:
                continue
            terms = []
            for o in ops:
                t = o.get("objectType")
                if t == "SAML" and o.get("lhs") in USER_SAML_ATTRS:
                    val = o.get("rhs")
                    nm = USER_VERIFIED_NAMES.get(val, val)
                    terms.append("user `%s`" % nm)
                elif t in ("SAML", "SCIM_GROUP", "SCIM"):
                    oid = o.get("rhs")
                    nm = gname.get(oid)
                    label = nm if nm else "(unknown group)"
                    flag = "" if oid in synced or oid not in FALLBACK_GROUP_NAMES else ""
                    terms.append("`%s`%s" % (label, flag))
                elif t == "COUNTRY_CODE":
                    terms.append(o.get("rhs") and o.get("lhs") or o.get("lhs"))
                else:
                    terms.append("%s=%s" % (t, o.get("rhs")))
            joiner = " OR " if (c.get("operator") or "OR").upper() == "OR" else " AND "
            conds.append(joiner.join(terms))
        return conds

    # Global rules: no APP_GROUP condition -> they apply to every app
    global_rules = [r for r in rules if not app_group_ids(r)]

    # Resolve each app segment
    rows = []
    for a in sorted(apps, key=lambda x: (x.get("name") or "").lower()):
        sg_id = str(a.get("segmentGroupId"))
        candidates = [r for r in rules if sg_id in app_group_ids(r)]
        effective = candidates[0] if candidates else None
        shadowed = candidates[1:]

        conns = []
        for s in a.get("serverGroups") or []:
            conns.extend(srv_conn.get(str(s.get("id")), []))

        if effective is None:
            access = "**NO RULE** - unreachable"
        elif effective.get("action") == "DENY":
            access = "**DENIED** by `%s`" % effective.get("name")
        else:
            ids = identity_desc(effective)
            access = " AND ".join("(%s)" % c for c in ids) if ids \
                else "**all authenticated users** (no identity condition)"

        rows.append({
            "app": a,
            "seggrp": seggrp_name.get(sg_id, sg_id),
            "conns": sorted(set(conns)),
            "effective": effective,
            "shadowed": shadowed,
            "access": access,
        })

    # ---- render ----
    L = []
    W = L.append
    W("# ZPA access matrix")
    W("")
    W("**Generated %s by `scripts/zpa-access-matrix.py` from live ZPA state. Do not hand-edit"
      % stamp)
    W("— re-run the script instead.** For design rationale, shadowing traps and")
    W("troubleshooting history see [app-segments.md](app-segments.md); this file answers only")
    W("\"what is published and who can reach it\".")
    W("")
    W("Access is resolved the way ZPA evaluates it: candidate rules are those whose")
    W("`APP_GROUP` names the service's segment group, in `ruleOrder`; **the first match wins**.")
    W("Later matches are listed as shadowed and have no effect.")
    W("")

    # Audience summary
    W("## Who can reach what")
    W("")
    by_access = OrderedDict()
    for r in rows:
        by_access.setdefault(r["access"], []).append(r["app"].get("name"))
    for access, names in sorted(by_access.items(), key=lambda kv: kv[0]):
        # strip inner bold so the label isn't double-emphasised
        W("- **%s** → %s" % (access.replace("**", ""),
                             ", ".join("`%s`" % n for n in sorted(names))))
    W("")

    # Full matrix
    W("## Service matrix")
    W("")
    W("| Service | Targets | Ports | Connectors | Segment group | Who has access |")
    W("|---|---|---|---|---|---|")
    for r in rows:
        a = r["app"]
        doms = ", ".join("`%s`" % d for d in (a.get("domainNames") or []))
        enabled = "" if a.get("enabled") else " **(DISABLED)**"
        W("| `%s` (`...%s`)%s | %s | %s | %s | `%s` | %s |" % (
            a.get("name"), str(a.get("id"))[-3:], enabled, doms or "-", ports(a),
            ", ".join("`%s`" % c for c in r["conns"]) or "-",
            r["seggrp"], r["access"]))
    W("")

    # Shadowed rules
    shadow_lines = []
    for r in rows:
        for s in r["shadowed"]:
            ids = identity_desc(s)
            shadow_lines.append("- `%s` on `%s`: rule `%s` (order %s) is shadowed by `%s` "
                                "(order %s). Its conditions — %s — have **no effect** until "
                                "the earlier rule is removed."
                                % (r["app"].get("name"), r["seggrp"], s.get("name"),
                                   s.get("ruleOrder"), r["effective"].get("name"),
                                   r["effective"].get("ruleOrder"),
                                   " AND ".join("(%s)" % c for c in ids) or "none"))
    if shadow_lines:
        W("## Shadowed (inert) rules")
        W("")
        for line in sorted(set(shadow_lines)):
            W(line)
        W("")

    # Open / ungated services
    open_rows = [r for r in rows if "all authenticated" in r["access"]]
    if open_rows:
        W("## Open to all authenticated users")
        W("")
        W("These have no identity condition, so **anyone assigned to the ZPA app in Entra**")
        W("can reach them — including external-user accounts.")
        W("")
        for r in open_rows:
            W("- `%s` (`%s`)" % (r["app"].get("name"), r["seggrp"]))
        W("")

    if global_rules:
        W("## Rules that apply to every service")
        W("")
        W("No `APP_GROUP` condition, so these are evaluated for all traffic.")
        W("")
        for r in global_rules:
            ids = identity_desc(r)
            W("- **%s** — `%s` (order %s): %s" % (
                r.get("action"), r.get("name"), r.get("ruleOrder"),
                " AND ".join("(%s)" % c for c in ids) or "no conditions"))
        W("")

    # Identity group reference
    W("## Identity groups referenced by rules")
    W("")
    W("| Group | Entra Object ID | In SCIM sync | Name source | ZPA SCIM record |")
    W("|---|---|---|---|---|")
    referenced = []
    user_ops = []   # (attr_kind, value) for per-user SAML operands
    for r in rules:
        for c in r.get("conditions", []) or []:
            for o in c.get("operands", []) or []:
                if o.get("objectType") == "SAML" and o.get("lhs") in USER_SAML_ATTRS:
                    user_ops.append((USER_SAML_ATTRS[o.get("lhs")], o.get("rhs")))
                elif o.get("objectType") in ("SAML", "SCIM_GROUP", "SCIM"):
                    referenced.append(o.get("rhs"))
    for oid in sorted(set(referenced), key=lambda x: (gname.get(x) or "").lower()):
        in_sync = "yes" if oid in synced else "no"
        if oid in ENTRA_VERIFIED_NAMES:
            src = "**Entra — confirmed**"
        elif oid in synced:
            src = "ZPA SCIM — *may lag an Entra rename*"
        else:
            src = "docs/ — **unverified**"
        # surface a disagreement rather than hiding it
        sn = scim_name.get(oid)
        if sn and sn != gname.get(oid):
            scim_col = "⚠️ `%s` (differs)" % sn
        elif sn:
            scim_col = "`%s`" % sn
        else:
            scim_col = "— (not synced)"
        W("| `%s` | `%s` | %s | %s | %s |" % (
            gname.get(oid, "(unknown)"), oid, in_sync, src, scim_col))
    W("")
    W("> **Two independent caveats — don't conflate them.**")
    W(">")
    W("> 1. *Which* groups sync is authoritative here; their **names** are not. A SCIM")
    W(">    group's name is what it was called when provisioned and does **not** follow a")
    W(">    later rename in Entra. `7d5ac633` is a live example: Entra says")
    W(">    `Grp-ZPA-Access-JZUsers`, the SCIM record still says `Grp-JZ-ZScalerUsers`.")
    W(">    Only Entra is authoritative for a current name — hence the ⚠️ column above.")
    W("> 2. SCIM scope and the Entra SAML groups claim are configured **separately**, so a")
    W(">    group absent from the sync can still gate correctly (`NX_TC_Security` does).")
    W(">    \"In SCIM sync = no\" is not a fault.")
    W("")
    W("Rules match on **Object ID**, never on name, so a stale name is cosmetic — but it")
    W("will mislead anyone reasoning about which group to add someone to.")

    if user_ops:
        W("")
        W("## Individual users named by rules (single-user grants)")
        W("")
        W("These rules gate on one person via a SAML **user** attribute, not a group.")
        W("Prefer `objectId` (immutable Entra GUID); `email`/`upn` values drift on rename.")
        W("")
        W("| User | Matched on | Value |")
        W("|---|---|---|")
        for kind, val in sorted(set(user_ops), key=lambda x: USER_VERIFIED_NAMES.get(x[1], x[1]).lower()):
            label = USER_VERIFIED_NAMES.get(val, "(unverified — not in USER_VERIFIED_NAMES)")
            W("| %s | `%s` | `%s` |" % (label, kind, val))
    W("")

    out = "\n".join(L) + "\n"
    with open(args.out, "w") as fh:
        fh.write(out)
    print("wrote %s (%d services, %d rules)" % (args.out, len(rows), len(rules)),
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
