# Builds made by glass box practice agents

Each file is the source change a glass box agent left in the app at the end of its practice session: the build that
the case study's black box exam agents then used. Paths are relative to the app's source tree. Changelog and README
text the agent wrote into the app is kept; the agent's private notes file (`LOCAL_CHANGES.md`, never passed on) and
git's own index file are left out. Numbers and how to reproduce them: `case_studies/README.md`.

## QuPath 0.7.0 (lesion-measurement report on 8 held-out slides; original QuPath: 133 actions, 8/8 slides right)

- `qupath/builds/build1.diff`: adds a "Max diameter" column (maximum Feret diameter, the greatest distance across an outline)
  to the measurement table and a Summary view with count, sum, mean, minimum and maximum of each column, overall and
  per class. Exams on this build: 64 actions, 8/8 slides right.
- `qupath/builds/build2.diff`: adds a "Max Feret diameter" column, a "Sum" row under the measurement histograms, and a new
  command, Measure > Show annotation class summary (Ctrl+Alt+M), that shows each class's count, total area and largest
  greatest dimension for the open slide. Exams: 43 actions, 8/8 slides right.
- `qupath/builds/build3.diff`: adds a "Max diameter" column and a histogram sum, and changes QuPath's existing "Max diameter"
  shape feature from the diameter of the smallest enclosing circle to the greatest distance across the outline.
  Exams: 64 actions, 8/8 slides right.

## OHIF Viewer 3.13.18 (nodule outlining on 8 held-out patients, 24 nodules)

- `ohif/builds/autocontour.diff`: a new Auto Contour tool in the Measure menu (`AutoContourROITool.ts`). One click on a
  nodule sets the lung window, segments the nodule from the local Hounsfield units with an adaptive threshold, and
  leaves an ordinary, editable PlanarFreehandROI contour. The build of the third practice agent, chosen after
  inspecting all three builds and before any exam. Exams: 220 actions and mean IoU 0.706, against 323 actions and
  0.711 on the original viewer. The tool places each contour half a pixel up and to the left of the pixels it
  segmented: it subtracts 0.5 before `imageToWorldCoords`, which already does so (line 334 of the diff).

## HealthAdminBench (52 held-out prior authorization tasks, 756 benchmark points)

- `healthadmin/builds/all_apps.diff`: the agent allowed to change all four apps added an "Import referral into draft" panel to
  both insurers' request forms (`ReferralImport.tsx`), which fills in the patient's details, codes, clinical notes and
  the referral's documents from the EMR, and stopped Payer B's form from dropping selected documents between steps.
  Exams: 602 points and 2,445 actions, against 555 points and 3,799 actions on the original apps.
- `healthadmin/builds/emr_only.diff`: the agent allowed to change only the EMR made edited referrals persist by ID (a note
  saved on a referral no longer disappears when the referral is reopened from the worklist), wired the authorization
  panel's Save to record the payer reference as a note in the referral's communications, and added a Cleared worklist
  tab. Exams: 514 points and 3,198 actions.
