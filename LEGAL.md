# LEGAL — Licence, attribution, and disclaimers

This document accompanies the **Splunk Monitoring Use Cases** catalogue and its machine-readable compliance artefacts (under `data/`, `api/v1/`, `docs/` and `schemas/`). It is version-controlled and updated in lockstep with the regulatory content.

## 1. Not legal advice

**Nothing in this repository constitutes legal advice.** The catalogue and its compliance mappings are an engineering artefact — a machine-readable index that relates Splunk detections to clauses in published regulations, standards, and frameworks. They are **not** a substitute for:

- A qualified lawyer, solicitor, or licensed legal counsel for legal interpretation of any regulation.
- A credentialed assessor (QSA for PCI DSS; CPA / CIA for SOC 2 and SOX; NERC CIP compliance auditor; certified ISO 27001 Lead Auditor; ENISA-registered auditor for NIS2/DORA; etc.) for formal assessment or certification.
- Regulator-issued guidance. Where this repository cites a regulator URL, the regulator's own text always takes precedence over any interpretation here.

Organisations adopting this catalogue remain solely responsible for their own regulatory posture, including the correctness of any clause mapping claimed by a use case (UC).

## 2. Project licence

The catalogue source code, schemas, and content in this repository are licensed under the terms of [`LICENSE`](LICENSE) at the root of the repository.

## 3. Third-party content attributions

### 3.1 NIST (public domain, 17 U.S.C. § 105)

The following NIST materials are in the US public domain. Where this project ingests them, the retrieved files are stored under `data/crosswalks/` with a SHA-256 and a retrieval manifest.

- **NIST Online Informative References (OLIR)** — crosswalks such as NIST CSF ↔ NIST SP 800-53 Rev. 5.
  Source: <https://csrc.nist.gov/projects/olir>
- **NIST SP 800-53 Rev. 5 in OSCAL** — control catalogue, baselines, and profiles.
  Source: <https://github.com/usnistgov/oscal-content>
- **NIST Cybersecurity Framework 2.0** — discussion-text and subcategories.
  Source: <https://www.nist.gov/cyberframework>
- **NIST Cybersecurity and Privacy Reference Tool (CPRT)** — machine-readable reference data and mappings for NIST frameworks (including CSF subcategory and 800-53 control exports).
  Source: <https://csrc.nist.gov/Projects/cprt>

### 3.2 MITRE (LICENSE.txt, permissive)

- **MITRE ATT&CK** — techniques, tactics, and subtechnique IDs.
  Licence: MITRE ATT&CK Terms of Use, <https://attack.mitre.org/resources/terms-of-use/>.
  Source: <https://github.com/mitre/cti>
- **MITRE D3FEND** — countermeasure graph.
  Licence: CC BY 4.0 + trademark notice, <https://d3fend.mitre.org/about/>.

### 3.3 Atomic Red Team (Apache License 2.0)

- **Atomic Red Team** test definitions used for UC control-test simulation in the Phase 4.5 quality gate.
  Licence: Apache 2.0, <https://github.com/redcanaryco/atomic-red-team/blob/master/LICENSE.txt>.

### 3.4 Center for Threat-Informed Defense Mappings Explorer (Apache License 2.0)

- **CTID Mappings Explorer** cross-framework OLIR-style mappings, used under Apache 2.0.
  Source: <https://github.com/center-for-threat-informed-defense/mappings-explorer>
  This repository ingests the NIST SP 800-53 rev5 ↔ ATT&CK, CRI Profile ↔ ATT&CK, and CSA CCM ↔ ATT&CK JSON files. Only capability identifiers (e.g. `AC-2`, `STA-16`) and CTID's own rationale prose are retained; no upstream prose from CSA CCM, NIST, or CRI is redistributed.

### 3.5 Regulations cited by URL only (not redistributed)

The following sources are cited by URL in `data/regulations.json` and in individual UC references. Their text is **not** reproduced in this repository because the relevant licences prohibit redistribution or require paid access:

- **PCI DSS** (PCI SSC — published under a restricted licence; cited but not reproduced).
- **ISO/IEC 27001:2022** (ISO — commercial standard; cited by clause reference only).
- **IEC 62443 series** (IEC — commercial standard; cited by clause reference only).
- **SOC 2 Trust Services Criteria** (AICPA-CIMA — cited by criteria code only).
- **API RP 1164** (API — cited by section only).
- **SWIFT CSP CSCF** (SWIFT — cited by control number only).
- **EU regulations** (Eur-Lex — reproduction terms vary; clause citations only).

If you need the full text of any of these, retrieve it from the authoritative source under the licence the publisher provides.

### 3.6 Excluded sources

The following otherwise-useful sources are **deliberately not ingested** in this repository because their licences prohibit redistribution or derivative works:

- **Secure Controls Framework (SCF)** — CC BY-ND prevents derivative redistribution.
- **CIS Controls and CIS Benchmarks** — CC BY-NC-ND.
- **Cloud Security Alliance CCM full prose** — CC BY-NC-ND prevents prose redistribution. We ingest only CCM *identifiers* via the CTID Mappings Explorer (§ 3.4) which releases that index under Apache 2.0; the authoritative CCM prose itself is not reproduced.

We link to these projects where a catalogue user would benefit, but we do not redistribute their content.

### 3.7 Splunk Security Content (Apache License 2.0)

- **Splunk Security Content** (ESCU detections, macros and drill-down searches) — copyright 2026 Splunk Inc. Licence: Apache 2.0, <https://github.com/splunk/security_content/blob/develop/LICENSE>. Full licence text and attribution: [`third-party/splunk-security-content/`](third-party/splunk-security-content/NOTICE.md).
- [`data/escu-attribution.json`](data/escu-attribution.json) lists the use cases attributed to this material, with the evidence for each, at the upstream commit it records. A use case is attributed when its `spl` matches a detection's search exactly, copies an ESCU drill-down search, or is at least 90 % similar to the search of the detection with the same title. By maintainer decision, 100 use cases that use ESCU macros or link research.splunk.com, without a matching search, are attributed too. Title-only matches below 90 % similarity and matches to deprecated detections are listed as not attributed.
- For the listed use cases, the SPL text is Splunk's Apache 2.0 material. The repository's `LICENSE` (MIT) does not apply to that text.
- A `research.splunk.com` reference is added only for use cases whose SPL matched a detection exactly and whose link was checked: the page resolved and its title matched the upstream detection name (2026-12-19).

## 4. Mapping methodology limits

- Every `compliance[]` entry in a UC JSON sidecar records a **regulation + version + clause + mode (satisfies | detects-violation-of) + assurance level + rationale**. The assurance level is bounded by the authoring evidence available at the time of the mapping; it is not a legal determination.
- Where NIST OLIR contradicts a mapping, it is the maintainer's responsibility to resolve it. `python -m splunk_uc audit-compliance-mappings` checks each mapping against `data/regulations.json` and the golden tuples; it does not compare against OLIR.
- The three coverage metrics (clause %, priority-weighted %, assurance-adjusted %) are engineering metrics; they are useful for prioritisation and trend analysis but they are **not** a certification score.

## 5. Review and change-watch

Mappings are reviewed by the maintainer. There is no formal peer, legal or
subject-matter-expert sign-off, and no mapping should be read as one. A
`compliance[]` entry may carry a `legalCaveat` or `smeCaveat` field
(grammar in `schemas/uc.schema.json`); it is informational and is shown in
the clause navigator.

`data/regulations-watch.json` records, per watched regulation, how its
publisher is checked (SHA-256 drift on an OSCAL catalog, `http-head` on a
publication URL, manual review for paywalled standards) and when it was
last checked. The `regulatory-watch` job of `.github/workflows/weekly.yml`
runs `python -m splunk_uc audit-regulatory-change-watch` and lists open
findings in the weekly tracking issue labelled `weekly-maintenance`. See
[`docs/regulatory-change-watch.md`](docs/regulatory-change-watch.md).

## 6. Generated artefacts

Generated artefacts under `api/v1/`, `data/crosswalks/` and `dist/` are
SHA-256-hashed at build time (`dist/integrity.json`).

## 7. Contact

Security issues: see [`SECURITY.md`](SECURITY.md).
Legal concerns about the licence, attribution, or redistribution of any content in this repository: file an issue tagged `legal`.
