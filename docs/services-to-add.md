Status as of 2026-07-29 — all four published in ZPA. See app-segments.md for IDs.
2026-08-01: homies added (below).
2026-08-06: portal + ctb-dev added (below).
2026-08-19: cadenas added (below).
2026-08-19: capital-essentials added (below, EXPERIMENTAL RPC).

[x] internal-ctb-dev-frontend-private-1131377327.us-gov-west-1.elb.amazonaws.com 80
    - CTB dev frontend, asked for as /parts-management - any JZ user
    -> gc-ctb-dev-web (...803), jz-all-users-zpa-segment-grp, aws-gc connectors. Live.
    Internal ALB ctb-dev-frontend-private in general-vpc (172.32.10.165/.90), single
    HTTP :80 listener, no 443. Verified 2026-08-06 from ctb-dev: / and
    /parts-management both HTTP 200, 815B, <title>Jetzero</title> (SPA - the path is
    a client-side route).
    NOTE: ZPA segments are host+port - there is no path scoping, so the WHOLE dev
    frontend is published, not just /parts-management.
    No SG change needed: ALB sg-0c5952760814a55ab already allows 80 from
    172.32.0.0/16 + 172.30.0.0/16, and both connector /28s are inside the former.
    Published by ALB name only (IPs rotate; an exact-IP segment would shadow
    gc-admin-rdp-ssh ...765 on 22/3389). TODO: give it a friendly CNAME such as
    ctb-dev.gc.jetzero.aero and republish on that.

[x] portal.gc.jetzero.aero 5000 5001 5050 8080 - dashboards - any JZ user
    -> gc-portal-web (...802), jz-all-users-zpa-segment-grp, aws-gc connectors. Live.
    Host is linux0 172.30.1.183 (TC VPC, tc_test_sg). Scanned 2026-08-06 from
    utility-win0: 5000 open (HTTP 200 "Dashboard - License Poll"), 5050 open
    (Werkzeug/Flask, 302 -> /login), 8080 open (HTTP 200 "Dashboard").
    8000 CLOSED - nothing listening, so not published. 80/443/3000/8443 closed too.
    All plain HTTP, no TLS on any of the three - so no 443 published.
    2026-08-20: added TCP 5001 by request (all JZ users). Not in the 2026-08-06
    scan above; presumed a newly-stood-up dashboard/service on linux0.
    No SG change needed: tc_test_sg already allows all protocols from 172.30.0.0/16
    and 172.32.0.0/20 (both connector /28s are inside the latter).
    Published by FQDN only - adding the IP would shadow gc-admin-rdp-ssh (...765)
    for this host and kill admin RDP/SSH-by-IP to linux0.
    NOTE: the jz-all-users rule (...771) is still open to ALL authenticated users,
    not gated to Grp-JZ-ZScalerUsers (7d5ac633) - see below.

[x] homies.jetzero.aero + *.homies.jetzero.aero / 10.1.130.60 80 443
    - any JZ user (Grp-ZPA-Access-JZUsers)
    -> lgb-homies-web (...800) in the new lgb-jzusers-zpa-segment-grp (...799),
    lgb-pve connectors. Rule ...801 gated to Grp-ZPA-Access-JZUsers. Live.
    Apex + wildcard + IP all on the one segment, all pointing at 10.1.130.60.
    Not a corp. name: the lgb DNS servers hold the records, so by-name works now.
    2026-08-11: CONFIRMED working end-to-end from a ZCC client. The host does allow the
    lgb connectors on 80/443 - that open question is closed.

[x] help.corp.jetzero.aero 80 443 - GLPI Service desk ticketing - any JZ user
    -> lgb-help-web (...790), lgb-pve connectors. Live.
    2026-08-01: moved from lgb-zpa-segment-grp into lgb-jzusers-zpa-segment-grp
    (...799), so it is now gated to Grp-ZPA-Access-JZUsers instead of open to all
    authenticated users. Non-members lose access - see app-segments.md.
    2026-08-11: moved again into its OWN lgb-glpi-zpa-segment-grp (...807) with rule
    ...808, gated to Grp-ZPA-Access-JZUsers OR zpa-lgb-admin OR Grp-ZPA-External-GLPI
    (04147f89-3338-4853-ad8b-7e31bef94447). Split because adding the external group to
    the shared jzusers rule would also have granted lgb-homies-web. Ports unchanged.
    2026-08-11: CONFIRMED working from a ZCC client AFTER the move, so rule ...808
    preserved existing JZ-user/admin access - the segment-group move did not drop it.
    STILL UNVERIFIED: whether Grp-ZPA-External-GLPI itself resolves in the claim. That
    needs a test by a member of that group who is NOT in JZUsers or zpa-lgb-admin -
    a success by anyone else proves nothing about the new operand.

[x] map.gc.jetzero.aero 80 443 - MAP application - any JZ user
    -> gc-map-web (...791), jz-all-users-zpa-segment-grp, aws-gc connectors.
    resolves to map-web 172.32.8.67; port 80 only (no 443 listener).
    BLOCKED: MAP-web-server-sg (sg-065bd1a89fe5e0e79) must allow the connector /28s on 80.

[x] ctb.gc.jetzero.aero 80 443 - CTB application - any JZ user
    -> gc-ctb-web (...792), jz-all-users-zpa-segment-grp, aws-gc connectors.
    resolves to internal ALB ctb-frontend-private; HTTP :80 listener only.
    No SG change needed (ctb-private-alb-sg already allows 172.32.0.0/16 on 80).

[x] teamworkcloud.jetzero.aero 3579 8111 8443 10002 - Teamwork Cloud - engineering users only
    -> gc-teamworkcloud (...793), gc-engineers-zpa-segment-grp (gated to NX_TC_Security).
    Published as teamworkcloud.jetzero.aero AND 172.30.1.228 (IP works now, name needs DNS).
    All four ports confirmed listening on the host.
    BLOCKED: twc-sg (sg-02d7a6ab4683e7c96) must allow the connector /28s on 3579/8111/8443/10002.
    BLOCKED: teamworkcloud.jetzero.aero resolves to 3.30.120.80 = licproxy (public reverse
    proxy), not the TWC server. Needs a Route 53 private hosted zone in general-vpc
    -> A 172.30.1.228, otherwise by-name traffic hairpins out the NAT gateway.
    (Cert only covers the .aero name, so the name has to work — the IP is a stopgap.)

[x] cadenas.gc.jetzero.aero / 172.30.1.98 80 443 445 2004 9020-9023 - CADENAS
    PARTsolutions - engineering users only
    -> gc-cadenas (...809), gc-engineers-zpa-segment-grp, aws-gc connectors. Live.
    Inherits rule ...769 (NX_TC_Security OR Engineers_Security) - no new rule needed.
    Host is the instance tagged CADENAS (i-08824a28abf3a0b36, Windows + SQL Server
    Standard, TC VPC, tc_prod_sg). 80/443 IIS (http.sys), 445 SMB CADENAS_DATA share,
    2004 cnsmaster license server, 9020-9023 pappserver PARTapplicationServer.
    All eight ports verified listening from utility-win0 2026-08-19; DNS resolves
    cadenas.gc.jetzero.aero -> 172.30.1.98 (no split-horizon issue).
    SG APPLIED 2026-08-19 via the reusable SG, not by widening a shared one:
    CADENAS is the first consumer of zpa-connector-access-tc (sg-0e5f07e276529a6b6,
    stack zpa-target-access-tc, deployed 2026-08-19) - attached to eni-05975176a5afe1442
    alongside tc_prod_sg. Four temp rules were briefly added to tc_prod_sg (2004,
    9020-9023) then revoked, so tc_prod_sg is back to its 2026-06-30 state.
    Published by FQDN only - an exact-IP entry would shadow gc-admin-rdp-ssh (...765)
    and kill admin RDP-by-IP. Admin RDP/SSH BY NAME is preserved by a second exact
    segment on the same FQDN: gc-cadenas-admin-rdp (...810, TCP 22+3389) in
    gc-admin-zpa-segment-grp, gated to zpa-gc-admin. Disjoint ports, so both segments
    coexist (the lgb-dfs1 pattern).
    UNVERIFIED: no end-to-end test from a ZCC client yet.

[~] capital-essentials.gc.jetzero.aero / 172.30.1.45 135 + 49152-65535 - Siemens
    Capital Essentials - engineering users only - EXPERIMENTAL (RPC/DCOM)
    -> gc-capital-essentials (...811), gc-engineers-zpa-segment-grp, aws-gc connectors.
    Inherits rule ...769 (NX_TC_Security OR Engineers_Security).
    Host runs CapitalManagerEssentials, which binds ONLY dynamic RPC ports (observed
    49901/49907) brokered by the endpoint mapper on 135 - no fixed FlexLM/web/DB port
    listens (enumerated live 2026-08-19). Published as 135 + full ephemeral range on
    BOTH the FQDN and the IP so the mapper redirect matches either way.
    SG via reusable zpa-connector-access-tc (sg-0e5f07e276529a6b6) attached to
    eni-0de5a5c285fcc342b. Exact-IP entry shadows admin RDP-by-IP to .45 (unused).
    STATUS: awaiting an end-to-end test by an engineer running the Capital thick
    client over ZCC. May half-work if Capital uses DCOM callbacks (ZPA can't carry
    server->client). Clean fallback: pin Capital RPC to a fixed port, republish that.
