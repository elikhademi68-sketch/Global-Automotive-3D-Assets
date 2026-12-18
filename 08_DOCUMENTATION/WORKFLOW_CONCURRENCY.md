# Concurrent workflows

Every workflow in `.github/workflows/` shares one repository-wide concurrency
group so writers queue instead of committing on top of a stale checkout:

```yaml
concurrency:
  group: repo-writer
  cancel-in-progress: false
```

The workflows that write to `main` are:

| Workflow | What it writes |
| --- | --- |
| `validate.yml` | index, catalog, vehicles, metadata, intelligence data, reports, tests |
| `acquire.yml` | new component assets from the approved acquisition sources |
| `collect_vehicles.yml` | vehicle photographs and complete-vehicle GLBs, `data/collection/*` |
| `acquire_release_assets.yml` | release-asset verification records, `data/acquisition/*` |
| `discovery_review.yml` | `source_probe.json`, the discovery review issue |
| `oem_discovery.yml` | `data/compatibility/vehicle_reference_evidence.json` (NHTSA vPIC) |
| `probe.yml` | `source_probe.json` |
| `reliability.yml` | `data/reliability/results.json`, `reports/phase5_7/WORKFLOW_RELIABILITY_REPORT.md` |

Each committer retries `git push` up to four times and, when `origin/main` moved
meanwhile, keeps the other workflow's tree and re-applies only its own paths
(the acquisition workflow rebuilds the whole regenerated tree first, because it
supersedes the regenerated files).

`07_TOOLS_AND_CONVERSION/Intelligence/workflow_reliability.py` checks the
concurrency group and the push retry loop in every workflow and runs the
builders twice to confirm their output is idempotent.


## Safe development isolation

With the shared `repo-writer` group, workflows queue, but two agents editing the
same working tree can still absorb each other's files, because a commit without
explicit paths stages the whole tree. The rules are:

1. One working tree per agent: give each independent agent its own
   `git worktree add ../<agent> -b <agent>` checkout, never two agents in the
   same folder. Without a worktree, commit with explicit paths only
   (`git_commit paths=[...]` / `git add <paths>`), never `git add -A`.
2. Before a merge, review `git diff origin/main...HEAD --stat` and confirm every
   changed path belongs to the work being merged.
3. Merge only against the current `origin/main`: fetch first, and never force-push
   or reset over a newer commit (the committers keep the other workflow's tree
   and re-apply only their own paths).
4. Never revert legitimate work from another agent: if `origin/main` moved,
   re-apply your own paths on top of it.
5. The validator runs against the final committed HEAD; a workflow that records
   its output (the garage validation output, the phase reports) does so even when
   the validation fails, so a failure cannot hide its own errors.
6. Run `workflow_reliability.py` (builders twice, hashes compared) to confirm
   that a re-run changes nothing.


## Observed on 2026-12-18

Validate run #79 on `050460e` passed (`.../runs/50280987920`). Run #80 on
`0adc0b7` was cancelled one second after it was created, because a newer push
arrived while it was pending: GitHub keeps only the newest pending run of a
concurrency group. After a cancelled run, push a new commit (or dispatch the
workflow) and read the checks of the commit that actually ran.
