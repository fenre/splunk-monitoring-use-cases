# My Inventory — User Guide

**My Inventory** and the **Equipment filter** tell the catalogue what
hardware and vendors you have, and it filters to use cases that
*actually apply to your stack*.

For the developer-facing equipment registry (`equipment[]` field, slug
conventions, API endpoints), see [Equipment Table](equipment-table.md).
For Splunkbase add-on mappings per equipment slug, see
[Equipment App Map](equipment-app-map.md).

## My Inventory

### What it is

A persistent shortlist of equipment slugs (vendors, products, OS
families, network gear, OT controllers) attached to your browser. The
catalogue uses it as an **opt-in narrowing filter**: when active, only
UCs whose `equipment[]` overlaps your inventory are shown.

### Opening the inventory modal

Click **My Inventory** in the header. The modal shows:

- **Selected** count + clear button.
- A **search input** that filters the equipment list.
- **Categories** (Networking / Security / Compute / OS / OT / SaaS / …)
  with collapsible groups.
- For each equipment slug: a checkbox, the human name, the vendor, and
  a count of UCs in the catalogue tagged for that equipment.
- Bottom action bar: **Clear**, **Import**, **Export**, **Apply Filter**.

### Selecting equipment

Tick the checkboxes for everything you actually have or plan to deploy.
The catalogue stores the selection in `localStorage` so it survives
across visits. Clicking **Apply Filter** dismisses the modal and
applies the inventory as a catalogue filter — UCs without an
intersection with your inventory are hidden.

The **Equipment** dropdown in the header is a quick-pick variant of the
same filter — choose any single slug to filter without opening the
modal.

When an equipment vendor has multiple **models** (e.g. Cisco Catalyst
9300 vs 9500), a secondary **Model** dropdown appears once you pick the
vendor.

### Import / export

The modal's **Import JSON** and **Export JSON** buttons round-trip the
selection through a small file. Useful for:

- Sharing your inventory with a colleague to compare relevant UCs.
- Versioning your inventory in git alongside other site assets.
- Bootstrapping the same inventory across multiple browsers.

The shape is a simple list:

```json
{
  "version": 1,
  "selected": ["cisco-catalyst", "cisco-ise", "vmware-vsphere", "fortinet-fortigate"]
}
```

## Equipment filter on the catalogue

Once an inventory is active, the catalogue:

- Adds a **My Inventory** badge with the count of selected items in the header.
- Filters every tab (Categories, Subcategories, Use Cases, Quick wins,
  Recently added, Quality) to UCs that match.
- Surfaces an **inventory-specific roadmap band** in the implementation
  roadmap collapsible — crawl/walk/run sequenced for *your* stack.
- Marks each UC card with the matching equipment chips so you can see
  which vendor triggered the inclusion.

Inventory is opt-in — until you apply it, the catalogue shows
everything.

## Where the data comes from

| Surface | Source of truth |
|---|---|
| Equipment slugs and models | `data/equipment.json` + the loader in `splunk_uc.equipment` |
| Per-UC equipment tagging | `equipment[]` and `equipmentModels[]` in `content/cat-NN-*/UC-X.Y.Z.json` |
| Catalogue-side counts and filtering | Build-time enrichment in `tools/build/enrichment.py` (writes `EQUIPMENT` block of `catalog.json`) |
| Per-equipment API | `api/v1/equipment/index.json` and `api/v1/equipment/<slug>.json` |

## Privacy

All inventory selections live in your browser's `localStorage`. Nothing
is sent to a server. The catalogue is fully static — there is no
backend to track what you selected.

## Where to go next

- [Equipment Table](equipment-table.md) — developer-facing reference for
  the equipment registry.
- [Site User Guide](site-user-guide.md) — for the rest of the
  catalogue's UX.
- [Recommender App](recommender-app.md) — the same idea pushed
  *inside* Splunk: the recommender app scans your indexes and CIM
  models, and recommends UCs based on what's actually flowing in.
- [Build Artefacts Reference](build-artefacts-reference.md) — for what
  the build emits.
