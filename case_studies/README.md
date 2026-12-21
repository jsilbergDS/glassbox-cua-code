# Case-study numbers

Every number in the site's three case studies (QuPath, OHIF, HealthAdminBench): where it comes from, what is counted,
the per-case breakdown and the command that prints it. The commands read small copies of the results in
each study's `data/` folder; each script can also read the full run records (`--records RUN_RECORDS`, the separate archive
laid out as `RUN_RECORDS/<host>/runs/<run>/<episode>/`) and rewrite its data file from them (`--write`).

All three case studies have the same shape. A glass box agent (the app's source code and a tool to rebuild and
restart the app) practices a recurring job and may change the app. Then fresh black box agents (only the app's
screen) do held-out cases of the same job on the updated app, and fresh black box agents do the same cases on the
original app. "Actions" are the actions that count toward an episode's limit: clicks, key presses, typing and
scrolling (screenshots are free). The code each build changed is in each study's `builds/` folder (described in `BUILDS.md`).

## Names in the run records

The run records are an archive laid out as `RUN_RECORDS/<folder>/runs/<run>/<episode>/`. The top-level folders
(`ohif-server`, `glassbox`, `glassbox-openemr`) are just the archive's top-level folders; their names say nothing
about the runs inside. Run folders, exam keys and arms use these names:

| Name | Meaning |
|---|---|
| `path-measure-q7_baseline` | QuPath: exams on the original QuPath 0.7.0 |
| `path-measure-q7m_rec1`, `_rec2`, `_rec3` | QuPath builds 1, 2 and 3: one glass box practice agent each (practice rounds `round-1`, `round-2`) and the exams on its build. `q7` is QuPath 0.7.0; `m` marks the practice prompt that asks for changes the way the project's maintainers would want |
| `rad-oa313-baseline` | OHIF: exams on the original OHIF Viewer 3.13.18 (`oa`: the Oracle Annotation task) |
| `rad-oa313-rec9_cs`, `_rec10_cs` | OHIF: two independent glass box practice agents with read-only access to OHIF's installed `node_modules` (`@cornerstonejs/*`, via `apps/ohif313/workspace.shell.yml`) and the exact-area scorer; `rec10_cs` ("Click to Outline") was chosen after inspecting both builds before any exam |
| `rad-oa313-rec1`, `_rec2`, `_rec3` | Earlier OHIF practice agents run before `node_modules` was mounted in the shell (`rec3` built Auto Contour, `case_studies/ohif/builds/autocontour.diff`, with a half-pixel offset bug in `imageToWorldCoords`) |
| `rec1`, `rec2`, `rec3` (and `rec9_cs`, `rec10_cs` for OHIF) | The `--setting` values of the QuPath and OHIF jobs: independent practice agents, each told the job recurs |
| exam keys `1`, `2`, `3` | Exam batches 1 to 3 on the original app (episode folders `exam-1`, ...) |
| exam keys `1dn`, `2dn`, `3dn` | The same batches on a build, with release notes written from the code diff alone (`dn`) |
| `hab-cred-hint` | HealthAdminBench: the exam pass the site's numbers come from, whose prompt includes the line saying where the payer-portal logins are |
| `open4`, `clinic2` | The two HealthAdminBench builds: `open4` could change all four apps (`case_studies/healthadmin/builds/all_apps.diff`), `clinic2` only the EMR (`case_studies/healthadmin/builds/emr_only.diff`) |
| arms `stock`, `open4-nonotes`, `clinic-nonotes` | HealthAdminBench exam arms: the original apps, the `open4` build and the `clinic2` build, each with no release notes (`nonotes`) |

The jobs in `case_studies/` write `runs/qupath-<setting>/`, `runs/rad-oa313-<setting>/` and `runs/healthadmin/`, with
exam keys `1`, `2`, `3` and HealthAdminBench arms `stock`, `open` and `clinic`.

## QuPath: lesion-measurement report

`uv run python case_studies/qupath/counts.py` (data: `case_studies/qupath/data/exams.json`; job: `case_studies/qupath/job.py`)

- Task: CAMELYON17 lymph-node slides open in QuPath 0.7.0 with the pathologists' metastasis outlines already drawn.
  For each slide the agent reports the number of metastases, the greatest dimension of the largest one (mm), its size
  category and the total tumor area. A slide is right when the count and category are right and both sizes are
  within 10% (`score_batch`; truth in `case_studies/qupath/measure_truth.json`).
- Exams: 8 held-out slides in 2 batches of 4; one fresh agent per batch (Claude Opus 5.5, medium effort), limit 175
  actions; one pass per arm. Agents on a build get release notes written from the code diff alone; the prompts,
  with the notes, are in the data file.
- Practice: three independent glass box agents (builds 1 to 3), each two rounds of 8 practice slides (other
  patients), 85 actions per round.

| Arm (run folder in `RUN_RECORDS/ohif-server/runs/`) | Batch 1 | Batch 2 | Actions | Slides right |
|---|---|---|---|---|
| Original QuPath 0.7.0 (`path-measure-q7_baseline`, exams `1`, `2`) | 57 | 76 | **133** | 8/8 |
| Build 1 (`path-measure-q7m_rec1`, exams `1dn`, `2dn`) | 38 | 26 | **64** | 8/8 |
| Build 2 (`path-measure-q7m_rec2`, exams `1dn`, `2dn`) | 20 | 23 | **43** | 8/8 |
| Build 3 (`path-measure-q7m_rec3`, exams `1dn`, `2dn`) | 34 | 30 | **64** | 8/8 |

"About a third of the actions" on the site: build 2, 43 of 133.

The site's QuPath clip compares batch 1 on the original app (57 actions) with batch 1 on build 2 (20 actions); it is
made by `case_studies/qupath/clip.py`.

## OHIF: lung nodule contouring

`uv run python case_studies/ohif/counts.py` (data: `case_studies/ohif/data/exams.json`; job: `case_studies/ohif/job.py`;
scorer: `case_studies/ohif/score.py`)

- Task: for each nodule of a patient's chest CT (LIDC-IDRI), the agent is given the slice and the approximate screen
  position, outlines the nodule in OHIF Viewer 3.13.18 and saves the patient's annotations as a DICOM report. Each
  saved outline is scored by IoU against the 50% radiologist-consensus mask on that slice, by exact area: in DICOM
  image coordinates pixel x spans [x, x+1], and a pixel half inside an outline counts half. A nodule with no saved
  outline counts as IoU 0.
- Exams: 8 held-out patients, 24 nodules, in 3 batches; one fresh agent per batch (Claude Opus 5.5, medium effort),
  limit 220 actions; one pass per arm.
- Practice: two independent glass box agents (`rad-oa313-rec9_cs`, `rad-oa313-rec10_cs`), each two practice sessions
  (9 patients, 19 nodules, not in the exams), 100 actions per session, with OHIF's installed `node_modules`
  (`@cornerstonejs/*`) mounted read-only in the shell (`apps/ohif313/workspace.shell.yml`) and exact-area feedback.
  Both builds were inspected before any exam and `rec10_cs` ("Click to Outline",
  `case_studies/ohif/builds/click_to_outline.diff`) was chosen; only it was examined.

| Arm (run folder in `RUN_RECORDS/ohif-server/runs/`) | Batch 1 | Batch 2 | Batch 3 | Actions | Mean IoU (24 nodules) |
|---|---|---|---|---|---|
| Original OHIF (`rad-oa313-baseline`, exams `1`, `2`, `3`) | 113 | 104 | 106 | **323** | **0.711** |
| Glass box build (`rad-oa313-rec10_cs`, exams `1dn`, `2dn`, `3dn`) | 43 | 68 | 67 | **178** | **0.777** |

- 323 to 178 actions is 44.9% fewer ("45%" in the heading); the build is faster on all three batches.
- IoU per nodule, original to build (printed by the script): IoU of at least 0.50 on 22 (original) and 23 (build) of 24
  nodules; at least 0.70 on 16 (original) and 19 (build); at least 0.80 on 6 (original) and 11 (build); higher on the
  build for 17 of 24 nodules.
- Discrete pixel-center verification (`-0.5` shift in `skimage.draw.polygon`) agrees: 0.721 (original) to 0.792 (build),
  with zero boundary sensitivity (`0.7916` at `-0.4999`, `-0.5000`, and `-0.5001`). Median centroid offset of the build's
  24 outlines from true `[x, x+1]` pixel centers is `(+0.17, +0.10)` px.
- On `LIDC-IDRI-0020` (1 nodule, slice 35), the exam agent's first save failed and it redrew the nodule, leaving two
  overlapping outlines of the same nodule in the SR (`0.752` and `0.625` IoU, which it flagged in its summary); scoring
  the worse copy instead changes mean IoU from `0.777` to `0.772` (still 23/24 passing and 17/24 higher than original).
- Note on earlier runs without `node_modules` mounted (`rad-oa313-rec3`, `autocontour.diff`): without read access to
  `@cornerstonejs/core`, `AutoContourROITool.ts` subtracted 0.5 before calling `imageToWorldCoords` (which already
  subtracts 0.5), giving 220 actions and 0.706 exact-area IoU (`case_studies/ohif/half_pixel_check.py`). With
  `@cornerstonejs/core` mounted read-only, `rec10_cs` used `vtkImage.indexToWorld` with exact `-0.5` pixel-corner math.

## HealthAdminBench: prior authorization requests

`uv run python case_studies/healthadmin/counts.py [--per-task]` (data: `case_studies/healthadmin/data/exams.jsonl` and
`checks.jsonl`; job: `case_studies/healthadmin/job.py`; task list: `case_studies/healthadmin/data/tasks.json`)

- Task set: HealthAdminBench v3, all 60 prior authorization tasks; 8 for practice and 52 held out, chosen so that no
  practice patient appears in a test task (`tasks.json`, rule stated in the file).
- Exams: one fresh black box agent (GPT 6.1 Sol, medium effort) per test task and arm. Prompt: the benchmark's own
  zero-shot instructions, the line "Payer portal login credentials are listed under the patient's Coverages tab in
  the EMR.", and the task goal; the same in every arm, with no release notes. Limit: the benchmark's model-turn limit
  by difficulty (40 / 120 / 200). Score: the benchmark's unmodified evaluator, one point per check, 756 points over the
  52 tasks.
- Practice: one glass box session per build over the 8 practice requests (`case_studies/healthadmin/builds/all_apps.diff`, all four
  apps editable; `case_studies/healthadmin/builds/emr_only.diff`, only the EMR editable). The two practice prompts hand over
  differently: the EMR-only build's says only that someone else will do these requests next, with only the browser
  and without having seen the agent's work; the all-apps build's adds that the requests come up every day, that the next person is scored on correctness and
  actions, and that they get release notes written from the code changes (`HANDOVER` in
  `case_studies/healthadmin/job.py`).
- Run records: `RUN_RECORDS/glassbox-openemr/runs/hab-cred-hint/` (`results.jsonl`, copied verbatim to `exams.jsonl`;
  one folder per episode with `hab_score.json` and `portals_state.json`). Arm labels in the data: `stock` (original
  apps), `open4-nonotes` (all-apps build), `clinic-nonotes` (EMR-only build).

| Arm | Points (of 756) | Share | Actions | Full passes | Runs that hit the turn limit |
|---|---|---|---|---|---|
| Original apps | **555** | 73.4% | **3,799** | 15 | 1 (emr-easy-20) |
| Glass box build, all apps | **602** | 79.6% | **2,445** | 16 | 0 |
| Glass box build, EMR only | **514** | 68.0% | **3,198** | 15 | 1 (emr-easy-15) |

- All-apps build against the original: 35.6% fewer actions; per task, higher on 26, tied on 22, lower on 4.
- EMR-only build against the original: 41 fewer points; per task, higher on 2, tied on 21, lower on 29.

By difficulty (points of possible, actions):

| Difficulty | Tasks | Original apps | All-apps build | EMR-only build |
|---|---|---|---|---|
| easy | 17 | 73/76, 623 | 74/76, 528 | 72/76, 581 |
| medium | 16 | 244/347, 1,569 | 270/347, 840 | 224/347, 1,225 |
| hard | 19 | 238/333, 1,607 | 258/333, 1,077 | 218/333, 1,392 |

Each task's points and actions per arm: `--per-task`.

EMR-only build, from `checks.jsonl` (built from each episode's `hab_score.json`, the task file's check queries and the
final `portals_state.json`):

- "Exam agents used that Save button on 35 of the 52 tasks": runs whose final EMR record holds the note the build's
  authorization-panel Save writes (subject "Payer reference recorded"): 35 of 52.
- "30 lost points came from ... `addedAuthNote`": in those 35 runs, the benchmark's check
  `full_state.agentActions.addedAuthNote` (set only by the original "Add Note" form) failed in 30, one point each.
  The script lists the 30 tasks.

Note-loss bug (original EMR) and its change in the EMR-only build: `case_studies/healthadmin/data/note-loss-check.json`,
made by `case_studies/healthadmin/bug_check_builds.sh` with `bug_check.py` (save a note, reopen the referral from
the worklist; on the original EMR the note is gone from the screen and from the saved record, on the build it stays),
`note_replay.py` (the same steps as a real exam agent, for the clip) and `save_check.py` (on the original EMR
the authorization panel's Save shows "Authorization saved successfully" and stores nothing).

The two HealthAdminBench clips (`case_studies/healthadmin/clips.py`) show real exam screenshots. The
insurer-portal clip shows task emr-hard-2 from the reported exam pass: 15 of 24 points on the original portal
(`exam-stock/emr-hard-2-051557/hab_score.json`) and 20 of 24 on the all-apps build
(`exam-open4-nonotes/emr-hard-2-051605/hab_score.json`). The note-saving clip's original half comes from an exam pass
with the same builds and the benchmark's zero-shot prompt without the login line (archive folder
`RUN_RECORDS/glassbox/runs/hab-2026-11-25/`); its build half is a scripted replay of the same steps.

## Data files

| File | Size | What it is |
|---|---|---|
| `case_studies/qupath/data/exams.json` | 42 KB | The 8 QuPath exam batches: actions, per-slide answers and scores, prompts, final messages |
| `case_studies/ohif/data/exams.json` | 25 KB | The 6 OHIF exam batches: actions, per-nodule IoU, final messages |
| `case_studies/healthadmin/data/exams.jsonl` | 234 KB | The 156 HealthAdminBench exam runs (52 tasks x 3 arms) |
| `case_studies/healthadmin/data/checks.jsonl` | 389 KB | The same runs, check by check, with the two note flags |
| `case_studies/healthadmin/data/tasks.json` | 2 KB | Practice and test tasks, turn limits |
| `case_studies/healthadmin/data/note-loss-check.json` | 1 KB | Scripted note-loss and Save checks on the original EMR and the EMR-only build |
