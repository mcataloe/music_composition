# Repository Doctor tooling

The semantic Doctor and Dream protocols, approval boundaries and QA outcomes are owned by [Project Directions](project-directions.md). This optional, read-only Python 3.10+ standard-library tool checks deterministic structural facts; it never writes to either repository or performs listening, creative or legal QA.

Run from a framework checkout:

```sh
python3 -m unittest discover -s tests -v
python3 tools/doctor.py framework --root .
```

For a campaign, check out the exact approved framework commit (not a branch that silently tracks updates). Run the pinned tool:

```sh
python3 /path/to/pinned-framework/tools/doctor.py campaign --root /path/to/campaign --framework-root /path/to/pinned-framework
```

A verified exported snapshot may supply `--snapshot-commit <exact SHA>` instead of Git checkout metadata; only use it if the source commit and file hashes have been verified. CI must use an actual pinned checkout and no override.

Checks:

- active relative Markdown links and common heading anchors; the exact archived legacy snapshot is intentionally skipped;
- recognizable campaign-owned paths in the public framework's current tree (not full content/DLP, history or licensing clearance);
- one immutable campaign dependency pin matching the framework checkout and governing framework links; preserve historical references with a same-line **Historical reference:** label;
- optional structured catalog membership/stage consistency and declared generation package section presence when the campaign opts in via `--catalog docs/potential-songs.md`.

## Optional structured catalog interface

A campaign may opt into the checker with a table containing columns `Status`, `Current stage` and `Dossier`. The supported stages are Concept backlog, Discovery, Brief approved, Lyrics / composition drafted, Execution package ready, Rendered / recorded, Listening and revision, Approved for release, Published. They are descriptive, revisitable and skippable; instrumental or manual work does not need lyrics or a generator. For an unpublished completed work, use Approved for release until publication, or choose not to opt into this particular status mapping. Use Backlog for Concept backlog; In development for other unpublished stages; Completed for Published. Link active/completed rows to their dossiers; use an em dash for a backlog concept without a dossier. Each primary dossier under `docs/songs/` declares one `**Catalog membership:** Catalog` or `Out-of-catalog`, and one `**Lifecycle stage:** <stage>`. Supplemental files declare `**Catalog membership:** Supplemental` and do not contribute a song or require a package record.

For opted-in dossiers, add exactly one machine-readable package record as a Markdown HTML comment (no creative content copied into the metadata):

```html
<!-- doctor-package: {"state":"recorded","tool":"suno","lyrics":"#lyrics","style":"#style","configuration":"#controls","caption":"#caption"} -->
```

Use actual local section anchors, or an array of anchors for a revision assembled from multiple sections. `recorded` checks that the sections exist, not that they are musically good, approved or exactly the right version. Use `tool:"manual"` without generator configuration and `caption_required:true` if the applicable brief requires one. For non-Suno generators, configuration is required; additional adapter-specific validation may still be manual. Instrumental-only projects and private work without an applicable lyric package may use `state:"not-applicable"` with a concrete reason. Use `state:"pending"` and a reason for open work with missing or unreconciled components; the script prohibits declaring it execution-ready, release-approved or published. For a pre-gate published work, use `state:"historical"` with a reason; this does not exempt new revisions from current applicable rules. Pending, historical and not-applicable cases are reported, not silently treated as package certifications. Apply the [initial package gate](music-song-framework.md#initial-package-completeness--hard-gate) and actual adapter QA separately; the manifest is not an alternative to them.

No opt-in catalog schema is mandated for other campaigns. The checker does not certify external URLs, exact platform field limits, legal clearance, audio quality, publication, full instruction semantics, or historical privacy. Run scoped manual synchronization and QA in addition.
