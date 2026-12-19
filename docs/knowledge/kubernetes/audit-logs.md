# Kubernetes — API audit logs

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** Container security UCs on `kube:audit`, `kubernetes:audit`, API server actions, and cloud-managed clusters (EKS/GKE/AKS audit integration).

## What it is

The **kube-apiserver** generates an audit record for each API request (subject to **audit policy**). Records document who called the API, which resource, verb, request/response bodies (per level), and stage (`RequestReceived`, `ResponseComplete`, `Panic`, etc.). Logs are written to a **file backend** or **webhook** on the control plane.

## Versions that matter

| Surface | Why it matters |
|---------|----------------|
| Kubernetes 1.29+ | `audit.k8s.io/v1` Policy API stable |
| Managed control planes (EKS/GKE/AKS) | Cloud vendor enables/ships audit to Cloud Logging/CloudTrail — parallel ingest path |
| Splunk apps | `splunk_app_for_kubernetes` (8560), `monitoringkubernetes` (3743) — **assumption** from Splunkbase; many estates use HEC + generic JSON |

**Not verified in this environment:** cluster audit policy in live cluster.

## Where the logs land

| Backend | Path / target | Notes |
|---------|---------------|-------|
| Log file | `--audit-log-path` (often `/var/log/kubernetes/audit/audit.log`) | JSON Lines on control plane node |
| Webhook | `--audit-webhook-config-file` | POST to SIEM receiver |
| Cloud integration | AWS EKS → CloudWatch; GKE → Cloud Logging | Splunk TA aws/gcp picks up downstream |

Splunk sourcetype examples: `kube:audit`, `kubernetes:audit`, or `json` if unparsed — catalogue searches vary.

## Important events (audit fields)

Audit JSON uses `user`, `verb`, `objectRef`, `requestURI`, `responseStatus`, `stage`, `auditID`. Representative **verbs/resources**:

| Pattern | user / groups | Meaning | Common causes | What to do | Normal? |
|---------|---------------|---------|---------------|------------|---------|
| `verb=create` `pods` | `system:serviceaccount:*` | Pod scheduled | Deployments | Unapproved namespace | Context-dependent |
| `verb=delete` `secrets` | human `user` via `oidc` | Secret removed | Rotation or attacker | High severity | Context-dependent |
| `verb=update` `clusterroles` | `system:anonymous` denied | RBAC tamper attempt | Attack | Alert on `responseStatus.code=403` | No |
| `verb=get` `secrets` Level Metadata | controller SA | Secret read metadata | Operators | Enable Metadata cautiously | Yes |
| `verb=patch` `configmaps` `kube-system` | CI/CD SA | Config change | Cluster admin | Change control | Context-dependent |
| `stage=ResponseComplete` `verb=create` `roles` | admin user | Role binding | Onboarding | Privilege review | Context-dependent |
| `userGroups` contains `system:masters` | break-glass admin | Superuser action | Emergency | Audit rarely used accounts | Rare |
| `annotation` exec / attach | `pods/exec` subresource | `kubectl exec` | Debug shell | Container forensics UCs | Context-dependent |

Policy level **None** drops matching rules entirely — silent blind spots.

## Getting it into Splunk

- **Collection:** UF **monitor** on audit log path on control plane (self-managed), or cloud log export → existing AWS/GCP inputs.
- **Add-ons:** Splunk **App for Kubernetes** / monitoring apps per Splunkbase **8560** or **3743** — configure under each app’s `local/` inputs (**no copy** here).
- **Indexes:** `index=kubernetes`, `index=kube-audit`.
- **CIM:** Change datamodel for RBAC/policy mutations when fields extracted.

## Pitfalls

1. **Policy `level: None`:** Popular for high-churn reads — removes visibility catalogue expects.
2. **Webhook backpressure:** `batch` mode drops events if buffer overflows.
3. **Managed clusters:** No file path access — must use cloud audit export.
4. **`RequestReceived` noise:** `omitStages` recommended in Kubernetes docs.
5. **Patch bodies:** JSON patch arrays, not full objects — SPL must parse `requestObject` carefully.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/ | Auditing | Current | 2026-12-19 | Vendor documentation |
| https://kubernetes.io/docs/reference/config-api/apiserver-audit.v1/ | Audit policy API | audit.k8s.io/v1 | 2026-12-19 | Vendor documentation |
| https://splunkbase.splunk.com/app/8560 | Splunk App for Kubernetes | Splunkbase listing | 2026-12-19 | Vendor documentation |