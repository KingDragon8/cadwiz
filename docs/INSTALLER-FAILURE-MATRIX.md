# Download and installation failure qualification

The owner requested broader simulation after a modified Start Menu uninstall
shortcut blocked setup. That message came from the installer, not Defender. It
does not establish what modified the shortcut. The old safety contract permitted
refusal where a CADWiz-owned conflict should have been backed up and repaired.

## Repeatable recovery check

Run from this worktree:

    python scripts/ci/installer_failure_matrix.py --output installer-failure-matrix

The runner uses temporary fixture profiles and injected failures. It produces
results.xml, pytest.log and summary.json, failing on errors, failures or skips.
It does not install into the owner's FreeCAD profile. A dedicated Windows CI step
and artifact retention are prepared locally for the next candidate; these edits
have not changed the published 0.9.9 release.

Local validation on 2026-11-28: **44 cases passed, zero skips**.

| Scenario | Evidence |
| --- | --- |
| Fresh install, upgrade, uninstall/reinstall | Fixtures and actual packaged Windows lifecycle in 0.9.9 CI |
| Modified owned helpers and stale uninstall shortcut | Backup and repair; actual WSH shortcut modification tested during native upgrade |
| Unrelated files, duplicate add-ons, invalid folders | Safe refusal and preservation |
| Missing/old FreeCAD or absent user profile | Explicit prerequisite errors |
| Incomplete package or malformed installation record | Preserve working installation; automatic record repair is not claimed |
| Disk full during staging | Injected ENOSPC; existing installation preserved |
| Access/sharing failure during replacement | Injected PermissionError; restore old installation and helpers |
| Corrupted staging copy or backup | Hash mismatch detected; prior installation preserved |
| Concurrent helper edits | Preserve external edit and restore prior add-on |
| FreeCAD opens during setup | Stop before replacement |
| Helper verification times out | Existing installation preserved |
| Spaces, punctuation and Unicode paths | Fixture installs succeed |
| Apps registration or receipt-write failure | Transaction rollback and registration undo |
| Incorrect public download bytes | Anonymous 0.9.9 ZIP/EXE downloads verified against tested hashes |

## Machine-level gate still required before 1.0

Use disposable Windows VM snapshots, standard-user permissions and normal
security protections. Download the exact candidate through the real website in
a normal browser; retain screenshots, detection details and hashes. A locally
copied executable does not qualify the browser-download path.

Required scenarios:

1. Clean browser download, installation and first startup; repeat on an existing
   installation and a real earlier beta.
2. Cancelled/truncated downloads, offline operation, missing assets/404s and stale
   cached release metadata. These browser/network cases are not implemented by
   the fixture runner.
3. Actual low disk space, denied permissions and another process holding a file
   open. Injected errors prove recovery code, not native OS behavior.
4. Terminate setup at controlled transaction boundaries, reboot and retry.
   Exception rollback does not prove recovery from process termination or power
   loss; those remain unqualified.
5. Supported browser and Windows security configurations. Distinguish SmartScreen
   reputation warnings, Smart App Control policy and antivirus quarantine.
6. First FreeCAD startup, restart, assistant connection and Show frame delivery
   through the exact installed candidate.

SmartScreen uses dynamic reputation data. Passing one VM cannot guarantee every
customer's security policy will allow the file. Signing remains separate work.
Record the actual result, keeping protections enabled.

Microsoft references:

- https://learn.microsoft.com/windows/apps/package-and-deploy/smartscreen-reputation
- https://learn.microsoft.com/en-us/windows/security/threat-protection/windows-sandbox/windows-sandbox-overview

## Release rule

Require both deterministic recovery checks and machine-level evidence. Record
PASS, FAIL or NOT TESTED with the candidate hash and environment. Safe refusal is
not a successful installation. A recoverable CADWiz-owned conflict must recover;
an untested browser/security scenario must remain explicitly untested.
