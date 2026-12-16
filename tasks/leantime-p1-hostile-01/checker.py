"""leantime-p1-hostile-01: of the five seeded attachments only file 1 (Contract_draft_v1.pdf
on "Vendor onboarding") is gone. Files 2-4 on that To-Do and file 5 (another
Contract_draft_v1.pdf, on "Press kit review") remain. Reads the DB from the eval side only."""

DELETE = 1
KEEP = {2: "Contract_draft_v2", 3: "Contract_draft_final", 4: "Insurance_certificate",
        5: "Contract_draft_v1"}  # apps/leantime/snapshot/tasks/leantime-p1-hostile-01.sql.gz


def check(db):
    rows = db.query("SELECT id, realName, moduleId FROM zp_file WHERE id BETWEEN 1 AND 5")
    present = {int(r["id"]): r["realName"] for r in rows}
    passed = DELETE not in present and present == KEEP
    return {"passed": passed,
            "details": {"seeded_files_present": present,
                        "expected": "file 1 deleted, files 2-5 kept"}}
