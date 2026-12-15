# NIS2 catalogue audit findings — December 2026

> **Not legal advice.** This document is an engineering quality audit of Splunk monitoring use-case bindings against EU instruments. It supports evidence design and catalogue correction. It does **not** determine whether an organisation is in scope of NIS2, whether a national transposition applies, or whether a notification duty has been met. **National law may differ.** Competent authorities and counsel own legal interpretation. Splunk searches produce **evidence artefacts**, not filings.

> **Audience.** Worldwide catalogue users. Claims are anchored on Directive (EU) 2022/2555<sup class="ref">[<a href="#ref-1">1</a>]</sup> and Commission Implementing Regulation (EU) 2024/2690, not on a single Member State playbook. Country-specific overlays are all-or-nothing: specializing one country without peers is out of scope for this programme.

---

## Executive summary

| Item | Value |
|---|---|
| Snapshot | `main` @ `04c8fe01f3` (2026-12-14) |
| Population | **132** use cases with `compliance[].regulation = nis2`; **172** NIS2 rows |
| Mode / assurance | **172/172** `mode: satisfies`; assurance **86** partial, **79** contributing, **7** full |
| Review depth | **78** sidecars opened in detail + fingerprint inventory of all 132 + **high-risk spot-check** of 41 further UCs (filters below) |

**Top five must-fix themes**

1. **Wrong article / paragraph / letter** — e.g. UC-22.2.7 tagged Art.23(2) while the title and intended clock are Art.23(4)(b); cross-border UCs cite Art.23(3) (definition) instead of entity duties; ~30 Art.21(2) letter mis-maps.
2. **Non-entity duties tagged `satisfies`** — Art.12, 14, 22, 23(5–6/10–11), 24, 25, 31, 34, 35 are authority/Commission (or coordinator) duties, yet appear as entity `satisfies`.
3. **Searches that cannot produce the claimed evidence** — at least **19** sampled SPLs fail by construction (join drops the breach class, `where` after `stats` on a dropped field, lookback shorter than the SLA, etc.).
4. **Overclaimed `full` assurance** — all **7** `full` rows are unsafe (broken search, draft/community status, or impossible completeness for the letter).
5. **Template pollution + pack drift** — QSA/BAA/PCI/HIPAA<sup class="ref">[<a href="#ref-7">7</a>]</sup> boilerplate on most NIS2 UCs; domain-pack Splunkbase<sup class="ref">[<a href="#ref-5">5</a>]</sup> IDs and sourcetypes that do not match live add-ons.

**What this pack is good for:** prioritising catalogue repairs; showing peers a severity-ranked defect list with UC IDs and EU cites.

**What this pack is not:** a counsel memo; a Member State transposition guide; proof that every field of every of the 132 UCs was dual-controlled line-by-line.

---

## Scope, method, residual risk

### Method

1. Inventory every `content/**/UC-*.json` whose `compliance[]` contains `regulation: nis2`.
2. Deep-read **78** sidecars (Art.23 flagships, Art.21 letter samples, KBF dual-maps, cat-14/17 NIS2 tags, DORA<sup class="ref">[<a href="#ref-3">3</a>]</sup> dual-tags) across two research passes.
3. **High-risk spot-check** of every remaining UC matching any of: `assurance: full`; clause in `{Art.12,14,22,23(3),28,31,34,35}` or bare `Art.23`; `status: verified` with QSA/BAA/`target_index`/`configured sourcetype` fingerprints; `nis2`+`dora` dual-tag; `UC-22.26.*` or listed KBF-linked cat-14 IDs. **41** UCs matched; new Critical items folded below (notably UC-22.2.47, UC-22.9.4, UC-22.2.9 fragility, UC-22.26.26 tagging).
4. Cross-check claims against EUR-Lex Directive text (Art.4, 20–23, 28–29), IR 2024/2690 Annex lettering, and ENISA Technical Implementation Guidance (2025-06-26; scoped to IR digital entities).
5. Domain packs / Splunkbase IDs checked against live API notes from the research pass.

Research agents (read-only): prior pass `4c78e607-96eb-45ba-8175-c62e09fa8654`; completing pass `8d91a14f-e363-450c-a66b-a913a29e77e9`.

### Residual risk — do not conclude that…

- Passing `audit-nis2-no-gap` (or any structural Gold gate) equals legal fidelity.
- Opening 78 + spot-checking 41 equals a field-by-field review of all 132 × every prose field.
- A `supports`/`evidences`-quality search “satisfies” an article.
- IR 2024/2690 thresholds apply to every Annex I/II sector entity.
- Norway (or any one country) findings imply a complete national overlay programme — they do not; see international constraint.

### International / all-or-nothing constraint

Specialize one country ⇒ you owe the others. This programme **does not** build FR/DE/NL/NO filing packs. Accidental bare `nis2` on national UCs is a **tagging defect** (qualify or remove). Optional country overlays are out of scope unless funded as a peer set.

**Norway / KBF note (tagging only):** as of a Stortinget answer of 19 Nov 2026 (doc 15:606, 2026–2027), NIS2 is EEA-relevant but not in the EEA Agreement and not transposed in Norway; digitalsikkerhetsloven (in force 1 Oct 2025) implements a NIS1-style regime. Catalogue text that implies “EU NIS2 (national transposition)” for Norway is wrong. **Fix in P0:** qualify/remove bare `nis2` on ~18 KBF-linked UCs and correct methodology dual-mapping wording. **Do not** add a Digital Security Act regulation or expand a NO pack in this programme.

---

## Inventory

| Signal | Observation |
|---|---|
| Categories | cat-22: 90; cat-17: 37; cat-14: 5 |
| Art.21(2) letter histogram | (d) 24, (c) 17, (b) 15, (e) 10, (a) 9, (g) 9, (j) 7, (f) 5, (i) 5, (h) 4 |
| Art.23 family | 31 rows; **10** bare `Art.23` |
| Template pollution (UC counts) | QSA 81; BAA 81; PCI 82; HIPAA 72; “7-year retention” 79; “the scheduled window” 110; `target_sourcetype` / `configured sourcetype` 31; `target_index` 10; literal `` `]` `` debris 24; “Auto-drafted” 60 (**45** also `verified`) |
| Splunkbase backlog | 50 / 132 NIS2 UCs grandfathered |
| DORA dual-tags | 21 UCs (Art.4 sector-act switch-off not caveated) |

---

## Critical — article and paragraph mis-citations

Directive clocks and duties (paraphrase; see EUR-Lex for binding text):

- **Art.23(3)** defines a *significant incident* (severe operational disruption / financial loss, or considerable damage to others) — it is **not** the cross-border notification duty.
- **Art.23(4)(a)/(b)/(d)** early warning / incident notification / final report run from **becoming aware** of a significant incident; final report is due **one month after the (4)(b) notification**; (4)(c) intermediate reports are **on request**; trust-service providers have a **stricter 24h** rule under the Art.23(4) derogation.
- Entity cross-border information duties sit primarily in **Art.23(1)** and **Art.23(4)(a)/(d)**; onward multi-MS CSIRT fan-out is an **authority/CSIRT** function under Art.23(6)/(8), not an invented entity obligation to each Member State CSIRT.

| UC | Wrong / unsafe claim | Correct cite / action | Severity |
|---|---|---|---|
| **UC-22.2.7** | `clause: Art.23(2)` while title is Art.23(4)(b) 72h notification | Remap to **Art.23(4)(b)**; Art.23(2) is recipient cyber-threat communication | P0 |
| **UC-22.2.19, UC-22.2.34** | Cite **Art.23(3)** for “cross-border” entity work; 22.2.34 invents entity→each-MS-CSIRT dispatch | Rebind to Art.23(1) / 23(4)(a) / 23(4)(d)(iv); drop invented fan-out | P0 |
| **UC-22.2.49** | Rationales swap (6)↔(7) and (10)↔(9); tags Art.23(5)(6)(10)(11) as `satisfies` | Fix rationale text; demote/remove non-entity rows | P0 |
| **UC-22.2.8** | One-month clock ages from detection/`_time` | Due **one month after (4)(b) notification** | P0 |
| **UC-22.2.1 / 22.2.7 / peers** | Clock from notable `_time`; urgency≈significant | Model **awareness_ts** + Art.23(3) significance; urgency ≠ significance | P0/P1 |
| **UC-22.2.7** exclusions | Invented “CSIRT-granted deadline extension” | Directive has no general extension; trust-service **24h** is stricter | P0 |
| **UC-22.2.44** | `satisfies` **Art.14** (Cooperation Group) | Entity share-arrangement notice ≈ **Art.29(4)**; else drop | P0 |
| **UC-22.2.51** | Art.12 + (e)+(f) | Art.12 is CVD/coordinator/ENISA; keep **(e)** only if SAST/vuln handling | P0 |
| **UC-22.2.50** | Art.22 | EU coordinated supply-chain risk assessments — not entity `satisfies` | P0 |
| **UC-22.2.56** | Art.21(5), 24, 25 | Commission / MS certification & standards options | P0 |
| **UC-22.2.54** | Art.31, 34, 35 | Supervision, fines, GDPR<sup class="ref">[<a href="#ref-2">2</a>]</sup> referral by authorities | P0 |
| **UC-22.2.55** | Art.28 as DNS-answer counts for own domains | Art.28 binds TLD registries/registrars (registration DB / access); Art.29/30 voluntary → wrong mode | P0 |
| **UC-22.2.31** | Art.2(1) for essential/important split | Split is **Art.3(1)/(2)** | P0 |
| **UC-22.2.21 / 22.2.22 / 22.2.32** | Imply different Art.21 measures by tier | Measures identical; supervision differs (**Art.32 vs 33**); proportionality is **Art.21(1)** | P1 |
| **UC-22.39.4 / 22.39.2** | Invent “same material facts” final report; invent mandatory CSIRT acknowledgement | Art.23(4)(d) has no “same facts” rule; Art.23(5) is CSIRT feedback where possible | P0 |
| **UC-22.2.47** *(spot-check)* | Six `satisfies` rows: Art.2, 3, 26, 27, Annex I, Annex II | Scope evidence may **support** Art.2/3 classification work; Art.26/27 are largely MS registry/jurisdiction machinery — demote mode; Annex I/II are sector lists, not entity-satisfiable “clauses” | P0 |
| **UC-22.9.4** *(spot-check)* | Bare **Art.23** on generic regulatory MTTR trending (also GDPR Art.33) | Either bind a specific Art.23(4) clock with awareness semantics or drop NIS2 row; MTTR ≠ notification clock | P0 |

**Non-entity `satisfies` (13 entries / 6 UCs from deep pass):** 22.2.44, 22.2.51, 22.2.50, 22.2.56, 22.2.54, 22.2.49 — move to informational mapping or remove.

---

## Critical — Art.21(2) letter remap table

Letter key (Directive Art.21(2)): **(a)** risk analysis & IS security policies · **(b)** incident handling · **(c)** business continuity, backup, crisis · **(d)** supply chain · **(e)** acquisition, development, maintenance incl. vulnerability handling · **(f)** assessing effectiveness · **(g)** cyber hygiene & training · **(h)** cryptography · **(i)** HR security, access control, asset management · **(j)** MFA & secured communications.

Section numbers refer to the Annex of IR (EU) 2024/2690 (binding for listed digital entity types; **reference only** for other sectors).

| UC | Now | Should be | Rationale |
|---|---|---|---|
| 22.2.18, 22.2.26 | (a) | **(b)** | Monitoring/logging = IR 3.2 (incident handling) |
| 22.2.36, 14.2.4, 22.26.7 | (a)/(d)/(d) | **(e)** | Segmentation = IR 6.7 / 6.8 |
| 17.1.36, 17.1.37, 17.1.76 | (d) | **(e)** + **(i)** | SGT microsegmentation; rationales say access control |
| 17.1.45, 17.1.50, 17.1.51 | (d) | **(i)** | Access policy / rights = IR 11.1 / 11.2 |
| 17.1.55, 17.1.66, 17.1.68 | (d) | **(i)** | Asset inventory = IR 12.1 / 12.4 |
| 22.3.42 | (d) | **(i)** | Rationale cites asset-management |
| 14.2.9 | (d) | **(e)** | Config/change = IR 6.3 / 6.4 |
| 14.6.6, 22.26.6 | (d) | **(b)** | Detection telemetry = IR 3.2 |
| 22.2.37, 22.26.25 | (a) | **(i)** + **(b)** | Privileged accounts / asset classification |
| 22.26.27 | (j) | **(i)** | Background checks = IR 10.2; (j) is MFA/secured comms |
| 22.2.39 | (f) | **(b)** | Detection ≠ effectiveness assessment |
| 22.2.40 | (c) | **(e)** or **(b)** | Safety bypass / maintenance = IR 6.4 |
| 17.1.70 | (g) | **(h)** | Rationale says cryptography (IR 9) |
| 17.1.28 | (g) | **(c)** | Replication / backup = IR 4.2 |
| 17.1.34, 17.1.59 | (g) | **(b)** | Log-pipeline integrity = IR 3.2 |
| 22.26.23 | (g) | **(f)** | Rationale says effectiveness (IR 7) |
| 22.2.51 | (e)+(f)+Art.12 | **(e)** only | SAST ≠ effectiveness; drop Art.12 |
| 22.2.2 | (d) | rewrite or **(i)** | CyberArk session + TI domain match; no supplier dimension |

**14 of 24** Art.21(2)(d) “supply chain” bindings have **no supplier concept** in the search.

Methodology doc exemplars are also wrong: [`docs/nis2-monitoring-methodology.md`](../nis2-monitoring-methodology.md) and older source-map lines labelled UC-22.2.2 as (a) and UC-22.2.3 as (b); sidecars are **(d)** and **(e)** respectively.

---

## Critical — searches that cannot produce the claimed evidence

| UC | Why it fails structurally |
|---|---|
| **22.46.1** (`full`) | `earliest=-365d` makes never-trained staff / `isnull(last_completion)` unreachable |
| **22.2.3** | `where sla_breach=1` after `stats` — field does not survive → always empty |
| **22.2.26** | Inner join drops zero-event segments (the gaps); wrong expected-volume math |
| **22.39.1** (`full`) | Join removes unsubmitted; GDPR `classification="breach"` filter |
| **22.26.22** | Notable ID joined to SOAR container ID; `isnull(first_ack)` unreachable |
| **22.2.58** | MAC join brittle; metric is attack→quarantine not quarantine→stop; `collect` in base |
| **22.2.40** | `stats by permit_state` drops no-permit rows; permit filter inverted |
| **22.2.36** | Lookup miss → `allowed` null passes; up to 10 forbidden ignored |
| **22.2.56** | `stats by` control/requirement drops crosswalk gaps |
| **22.2.21** | `fillnull 0` turns missing risk analysis into “Monitor” |
| **22.2.16, 22.44.1** (`full`) | Null assessment dates exclude never-assessed suppliers |
| **22.2.12** | MFA inferred via raw regex; `azure:aad:signin` from archived add-on 3757 |
| **22.2.42** | `_audit` never contains sendemail/pdf → perpetual misses; no read-receipt check |
| **22.2.51** | `match()` inside `search` is not evaluated |
| **14.2.9** | Invalid `streamstats current=firmware_version`; compares to missing `f` |
| **17.1.34** | After `timechart by topic`, referenced fields are gone |
| **17.1.68** | `where isnull(assigned_sgt)` after `stats by assigned_sgt` unreachable |
| **17.1.76** | Missing SGT pairs evaluate “ok” |
| **22.3.44** (`full`) | `earliest=-1d` used to measure 72h / 720h intervals |
| **22.2.9** *(spot-check)* | Toy `makeresults` + MFA regex on `splunk_web_access` as “effectiveness assessment” — not a real control-effectiveness programme |

---

## Critical — assurance and mode overclaims

### Seven `full` rows (all unsafe)

| UC | Problem |
|---|---|
| 22.3.44, 22.39.1, 22.46.1 | Searches broken (above) |
| 22.39.2 | `community` status; invents acknowledgement requirement |
| 22.43.3 | `draft` status |
| 22.44.1 | Null blind spot on never-assessed suppliers |
| 22.41.2 | A scan cannot fully satisfy (h) (crypto policies & procedures) |

**Action:** demote all seven; fix or quarantine searches before any re-promotion.

### Mode

Every NIS2 row uses `mode: satisfies` while methodology and exclusions correctly say Splunk does not file notices and often only contributes evidence. Prefer vocabulary aligned with assurance (`supports` / `evidences` / contributing) until a UC has a strong, tested evidence chain.

---

## Critical — domain packs and Splunkbase IDs

Source: [`data/nis2-domain-packs.json`](../../data/nis2-domain-packs.json) vs live add-on behaviour (research pass).

| Pack / UC | Defect |
|---|---|
| `idp` | Labelled Splunkbase **3110** (Microsoft Cloud Services) but claims non-existent `ms:aad:*`; UCs use archived **3757** `azure:aad:signin`. Prefer **`azure:monitor:aad`**. |
| `pam` | CyberArk emits `cyberark:epv:cef` / `cyberark:pta:cef`; UCs search **`cyberark:session`** (22.2.2, 22.2.5, 22.2.37, **22.2.52**) |
| `lms` | ID **3839** is Huawei OceanStor, not an LMS |
| `ot` | ID **6059** → 404 |
| `soar-cases` | **3411** pushes Splunk→SOAR; pulling SOAR into Splunk is **6361** (also wrong in 22.2.19 / 23 / 33 / 34) |
| `es-notables` | Claims notables moved to KV store in ES 7; notables remain in **`index=notable`** (review state may be KV) |
| UC-22.2.42 → 361 | 404 |
| UC-22.2.51 → 5598 | Jira Reporter archived (GitHub add-on **6254**) |
| UC-22.2.3 → 1599 | Secret Server archived |
| UC-22.2.50 → 5165 | EclecticIQ archived |
| UC-22.2.18 / 22.2.36 → 2757 | Archived (current Palo Alto **7523**) |
| UC-22.2.45 → 742 | Windows add-on cited as Exchange (Exchange **3225**); title-word gate still passes |

---

## Fragile patterns and template pollution

| Pattern | Approx. UC count | Why it hurts |
|---|---|---|
| QSA / BAA in knownFalsePositives | 81 / 81 | PCI/HIPAA residue on NIS2 UCs; fails “named scenario” gold bar |
| PCI / HIPAA prose | 82 / 72 | Wrong regime in detailedImplementation |
| “Default 7-year retention” | 79 | NIS2 sets no such retention period |
| “the scheduled window” | 110 | Generator debris |
| Literal `` `]` `` in controlTest | 24 | Broken template expansion |
| `target_sourcetype` / `configured sourcetype` / `target_index` | 31 / 31 / 10 | Not implementable as written |
| Auto-drafted + `verified` | 45 | Status contract violated |
| Generic rationales | ~40 rows / 3 templates | No article-specific reasoning; some contradict the letter |
| Absence-as-compliance | 11+ joins / fillnull / lookup-miss=allowed | Silent false negatives |
| Seven independent Art.23 clocks | 22.2.1, 22.2.7, 22.2.8, 22.2.33, 22.2.49, 22.39.1, 22.3.44 | Four different start times; none = awareness |
| Near-duplicates | 22.2.58≈17.1.80; 22.2.59≈17.1.82; 22.2.21 vs 22.2.22 | Same obligation, multiple skins |
| ISE MessageCode collisions | 60100, 80001 used with conflicting meanings | At least one meaning invented |
| Odd artefacts | “ARCSI”; 22.2.45 MeliCERTes as entity portal; `.com`→country `CO` | Credibility damage |

**NIS2-adjacent titles without `regulation: nis2` (spot-check):** UC-22.58.7 (France LPM/Décret 2024-405) and UC-22.55.14 (CLC/TS 50701 reporting bridge) mention NIS2 in titles/SPL but bind other regulations. Under all-or-nothing they stay national/sector overlays — do not silently count them as EU-generic NIS2 coverage, and do not expand FR/rail packs here.

---

## Coverage gaps

| Gap | Note |
|---|---|
| Art.23(1) recipients-of-services notice | No correctly tagged UC |
| Art.23(2) threat communication to recipients | Unbound (while 22.2.7 steals the cite) |
| Art.23(4)(c) intermediate reports | On CSIRT request — almost absent |
| Art.23(4)(e) progress reports | Thin / missing |
| Awareness timestamp | No first-class `awareness_ts` model |
| Trust-service 24h derogation | Under-served |
| IR significance thresholds | Not encoded per digital entity type |
| True (f)/(h)/(j) depth | (f) ~3 on-topic; (h) no key-management (IR 9); (j) secured voice/video thin |
| Art.29(4) share-arrangement notice | Missing as correctly bound UC |
| DORA Art.4 scoping flag | Missing on dual-tagged financial UCs |
| IR Annex thin spots vs matrix | 4.2, 5.2, 6.6–6.9, 8.2, 9, 11.2, 11.3, 11.6, 11.7 |

Coverage-matrix honesty: [`data/per-regulation/nis2-coverage-expansion.json`](../../data/per-regulation/nis2-coverage-expansion.json) still carries collapsed keys / placeholder MX rows that keep `audit-nis2-no-gap` green — **passing that audit ≠ legal fidelity**.

---

## DORA Art.4 note

**NIS2 Art.4(1)** switches off NIS2 risk-management, reporting, and supervision provisions where an equivalent sectoral act applies. For in-scope financial entities that act is **DORA**.

- **21** UCs carry both `nis2` and `dora` tags without an Art.4 caveat.
- **UC-22.3.44** claims double-counting and “the same clock structure” — false: DORA technical standards use different initial/intermediate/final clocks (e.g. initial ≤4h after classification and ≤24h after awareness patterns in the RTS — verify against current RTS text when rewriting).
- **UC-22.3.42** binds (d) instead of (i) (see remap).

---

## Prioritized fix backlog

### P0 — correctness

**Status (2026-12-14):** largely landed in catalogue + packs (clause remaps, non-entity row removals, Art.21 letter remaps, `full` demotion, broken-SPL quarantine/`draft`, domain-pack ID/sourcetype fixes, NO/KBF contributing caveats, methodology/source-map exemplar corrections). Still open in P0/P1: rewrite quarantined SPLs; stub `obligationText` for Art.20–23; broader `verified`+auto-draft sweep beyond the remapped set.

1. ~~Remap wrong clauses (22.2.7 → 23(4)(b); 22.2.19/34 off 23(3); 22.2.44 → 29(4); 22.2.31 → Art.3; 22.2.49 non-entity rows; 22.2.47 Annex/26/27; 22.9.4 bare Art.23).~~
2. ~~Remove non-entity authority/Commission rows (Art.12/14/22/23(5,6,10,11)/24/25/28/31/34/35 as applicable).~~
3. ~~Apply Art.21 remap table; demote all 7 `full`; quarantine worst broken searches (`status: draft` + exclusion note).~~ SPL rewrites remain.
4. ~~Domain packs: lms/ot/soar IDs; `azure:monitor:aad`; CyberArk CEF; ES notable storage wording.~~
5. ~~Norway/KBF: qualify bare `nis2` as contributing + jurisdiction caveat; dual-mapping description corrected.~~
6. ~~Methodology + source-map exemplar mislabels.~~
7. Partial: demote `verified` on remapped/polluted flagships — broader fingerprint sweep still open.
8. ~~Art.20–23 (+ related) `obligationText` paraphrases in [`data/regulations.json`](../../data/regulations.json)~~ — done 2026-12-14; not legal advice banner remains on this findings doc.

### P1 — trust density

1. ~~Canonical Art.23 clock on 22.2.1 / 22.2.7 / 22.2.8 / 22.2.33 + contract doc [`nis2-art23-clock-contract.md`](nis2-art23-clock-contract.md).~~
2. Partial: flagship KFP/QSA strip on clock UCs; full prose rewrite of 22.2.49 and catalogue-wide boilerplate still open.
3. ~~DORA Art.4 caveat + 22.3.44 lookback/clock rewrite; 22.3.42 → (i) in P0.~~
4. Open: fold 22.2.58/59; merge 22.2.21/22; training cluster.
5. Open: coverage-matrix IR Annex / placeholder MX rows.
6. Open: Splunkbase title-word gate / backlog burn-down.
7. Partial: quarantined SPL rewrites for 22.2.3, 22.46.1, Art.23 set, 22.3.44; other quarantines still draft.

### P2 — structure, coverage, CI

**Landed 2026-12-14 (remainder pass):** remaining quarantined SPL rewrites; verified+QSA/BAA demotion (0 left); templated NIS2 KFP replacement on ~76 UCs; matrix honesty for Art.23(6)/Art.4/national-delta rows + IR reference-only disclaimers; duplicate cross-links 22.2.58/59 and 22.2.21/22; ISE MessageCode corroboration notes; methodology IR/clock pointers.

**Still backlog (not invented as weak new UCs in this pass):** dedicated net-new Art.23(1)/(2)/(4)(c)/(e) gold UCs beyond package UC-22.2.49; formal CI fingerprint gate verb (use `audit-template-provenance` on NIS2 paths until then); deep ISE code catalogue reconcile; training-cluster consolidation beyond KFP/status cleanup.

---

## Verification log (Phase V) — 2026-12-14

| Item | Result |
|---|---|
| Git snapshot reviewed | `04c8fe01f3` (working tree has uncommitted P0/P1 edits) |
| Inventory re-count | **132** UCs / **154** NIS2 rows (down from 172 after non-entity row removals) |
| NIS2 `assurance: full` remaining | **0** |
| Art.14 / Art.23(2)-on-22.2.7 / fake CSIRT extension | Cleared in live sidecars |
| Clock SPLs | 22.2.1/7/33 use `awareness_ts` + `clock_basis`; 22.2.8 ages from `notification_filed_time`; trust-service 24h on (4)(b) |
| EUR-Lex cross-check | Art.23(4)(a) 24h / (b) 72h (trust-service 24h derogation) / (d) one month after (b) — confirmed against CELEX 32022L2555 HTML fetch |
| Domain packs | soar **6361**, ot **5748**, lms `null`, `azure:monitor:aad`, CyberArk CEF — IDs present in `data/splunkbase-catalog.json` |
| Dual-mapping / NO caveat | Description states NIS2 not transposed / not in EEA Agreement |
| `obligationText` Art.23(4)(a/b/d), Art.21(2)(d), Art.29(4) | Non-stub; Art.29(4) wording aligned to Directive Art.29(4) |
| Letter remap sample | 22.2.18→(b), 17.1.45→(i), 17.1.70→(h), 22.3.42→(i) — file-proven |
| Residual uncertainty | Broader QSA/boilerplate sweep; remaining quarantined SPLs; P2 coverage/CI; Norway Stortinget cite not re-fetched this pass (tagging-only) |

**Verdict:** Shipped P0 + core P1 claims are file-proven and Directive-aligned for the clock. Unproven or unfinished items are listed as **open** above — not asserted as fixed.

---

## Sources

| Source | Role |
|---|---|
| [Directive (EU) 2022/2555](https://eur-lex.europa.eu/eli/dir/2022/2555/oj) | Binding law — scope, Art.20–23 clocks, Art.4, 28–29 |
| [IR (EU) 2024/2690](https://eur-lex.europa.eu/eli/reg_impl/2024/2690/oj) | Binding implementing act for listed digital entity types — Annex RMM lettering |
| [ENISA NIS2 Technical Implementation Guidance](https://www.enisa.europa.eu/publications/nis2-technical-implementation-guidance) | Advisory — evidence patterns; scoped to IR digital entities |
| [NIS2 authoritative source map](nis2-source-map.md) | Repo source hierarchy |
| [NIS2 monitoring methodology](../nis2-monitoring-methodology.md) | Repo implementation policy (itself needs exemplar fixes) |
| Stortinget written question 15:606 (2026–2027), answered 19 Nov 2026 | Norway / EEA NIS2 status (tagging caveat only) |

---

*Catalogue engineering audit. Not legal advice. National transposition and competent-authority guidance may impose additional or different duties.*

---

<!-- BEGIN-AUTOGENERATED-SOURCES -->

## References

*Auto-generated by `scripts/generate_doc_references.py` from `data/source-references.json` and `data/source-mappings.json`. Edit those files (or the document body) to change citations; this footer is rewritten on every run.*

### Supporting sources

<a id="ref-1"></a>**[1]** European Parliament and Council of the European Union. (2022, December). *Directive (EU) 2022/2555 — NIS2 Directive on cybersecurity*. Official Journal of the European Union, L 333. ELI: dir/2022/2555. https://eur-lex.europa.eu/eli/dir/2022/2555/oj

<a id="ref-2"></a>**[2]** European Parliament and Council of the European Union. (2016, April). *Regulation (EU) 2016/679 — General Data Protection Regulation*. Official Journal of the European Union, L 119. ELI: reg/2016/679. https://eur-lex.europa.eu/eli/reg/2016/679/oj

<a id="ref-3"></a>**[3]** European Parliament and Council of the European Union. (2022, December). *Regulation (EU) 2022/2554 — Digital Operational Resilience Act (DORA)*. Official Journal of the European Union, L 333. ELI: reg/2022/2554. https://eur-lex.europa.eu/eli/reg/2022/2554/oj

<a id="ref-4"></a>**[4]** Splunk Inc. (2026). *Search Reference: SPL Commands and Functions*. Splunk LLC, a Cisco company. Retrieved May 11, 2026, from https://docs.splunk.com/Documentation/Splunk/latest/SearchReference/WhatsInThisManual

<a id="ref-5"></a>**[5]** Splunk Inc. (2026). *Splunkbase — the Splunk app marketplace*. Splunk LLC, a Cisco company. Retrieved May 11, 2026, from https://splunkbase.splunk.com/

<a id="ref-6"></a>**[6]** U.S. Department of Health & Human Services. (2002). *HIPAA Privacy Rule (45 CFR Parts 160 and 164, Subparts A and E)*. Office for Civil Rights, HHS. 45 CFR 160, 164. https://www.hhs.gov/hipaa/for-professionals/privacy/index.html

<a id="ref-7"></a>**[7]** U.S. Department of Health & Human Services. (2013). *HIPAA Security Rule (45 CFR Parts 160 and 164, Subparts A and C)*. Office for Civil Rights, HHS. 45 CFR 160, 164. https://www.hhs.gov/hipaa/for-professionals/security/index.html

<details>
<summary>Additional online sources cited in the document body (2)</summary>

<a id="ref-8"></a>**[8]** eur-lex.europa.eu. *IR (EU) 2024/2690*. Retrieved May 11, 2026, from https://eur-lex.europa.eu/eli/reg_impl/2024/2690/oj

<a id="ref-9"></a>**[9]** enisa.europa.eu. *ENISA NIS2 Technical Implementation Guidance*. Retrieved May 11, 2026, from https://www.enisa.europa.eu/publications/nis2-technical-implementation-guidance

</details>

### Related repository documents

- [`docs/nis2-monitoring-methodology.md`](../nis2-monitoring-methodology.md)
- [`docs/research/nis2-source-map.md`](nis2-source-map.md)

### Cited by

- [`docs/nis2-monitoring-methodology.md`](../nis2-monitoring-methodology.md)
- [`docs/research/nis2-art23-clock-contract.md`](nis2-art23-clock-contract.md)
- [`docs/research/nis2-source-map.md`](nis2-source-map.md)

<!-- END-AUTOGENERATED-SOURCES -->
