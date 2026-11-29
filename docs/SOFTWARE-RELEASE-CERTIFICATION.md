# Mandatory software download release certification

Owner direction, 2026-11-28. Applies to every future software product and release,
including betas, patches, installers, archives and portable packages.

Before making new software files publicly downloadable, publishing a GitHub
release containing them, or pointing a website at them, certify the exact final
files with the full download-to-first-use suite. A unit-test pass alone is not
certification. Prepare candidates in restricted staging for testing first.

Required coverage for every advertised OS/architecture/distribution route and
supported browser matrix:

1. Real browser download from the candidate distribution route, with normal
   security controls enabled; retain the actual warnings/detections.
2. Artifact integrity, correct version, links and checksum consistency.
3. Clean installation and first successful use as a standard user.
4. Upgrade from supported earlier releases and realistic existing user profiles.
5. Modified/stale owned files and shortcuts: back up, repair and continue.
6. Interrupted/corrupt downloads, offline operation, missing files/404s and stale
   cached download metadata.
7. Low disk space, denied permissions and real locked files.
8. Process termination at transaction boundaries, reboot and successful retry;
   preservation and recovery of existing work. Injected exceptions are not proof
   of abrupt termination/power-loss recovery.
9. Uninstall/reinstall, preserving user data and unrelated settings.
10. Startup, restart and essential functionality, including required integrations.

Run both deterministic fault injection and disposable real-OS/VM scenarios.
Record expected safe failures as explicit tested outcomes. Retain evidence with
environment details and checksums. FAIL, SKIPPED, NOT TESTED and missing evidence
block certification and publication. No agent may silently exempt a scenario;
changes to scope or exceptions require the owner's explicit decision.

Use scripts/verify_release_certificate.py in the Codex user directory, or the
identical project copy, before every publication. A certificate must enumerate
the complete advertised environment matrix, exact source commit and final file
hashes, with passing evidence for every required scenario. Any changed download
bytes invalidate certification and require qualification of the changed candidate.
Check again immediately before upload. Upload only the certified bytes, then
verify the public downloads against those hashes.

This is internal release certification. It is not Microsoft approval, code
signing, antivirus clearance, or a guarantee about every customer's machine.
The verifier checks the evidence package; evidence must come from genuine tests.
Owner publication authorization and existing commit/backup rules remain separate.

Existing releases, including CADWiz 0.9.9, are not retroactively certified by this
policy. Their earlier tests do not satisfy the missing machine-level scenarios.
Do not remove existing downloads solely because this new policy was adopted.

For each product, wire the verifier into its actual publication/build pipeline;
until that integration exists, publication is blocked by these standing
instructions and must be gated explicitly. This file does not claim to intercept
every external CLI or another assistant's deployment automatically.

Publication wrapper (use instead of invoking deployment commands directly):

    python C:/Users/sgreg/.codex/scripts/certified_publish.py PATH/TO/certificate.json -- PUBLICATION_COMMAND ARGUMENTS

The command is launched only after verification succeeds. Per-project pipelines must call this wrapper or equivalent verifier enforcement. The certificate JSON has schema=1, product, version, source_commit (40 hex characters), advertised_environments (unique IDs), artifacts (relative path, sha256, environments), and cases (environment, scenario, status=PASS, evidence list of relative path and sha256). Scenario identifiers are defined in verify_release_certificate.py. Store the exact files and evidence under the certificate folder.

## CADWiz publication entry points

Use `python scripts/release/publish_release.py path/to/certificate.json` for a
read-only preflight; add `--execute` only under explicit owner publication
approval. It requires certified ZIP, Windows Setup and MCPB, verifies source
version, refuses existing branch/tag replacement, publishes only after the
complete certificate passes, and checks anonymous public asset hashes afterward.
The owner authorized 0.9.6 publication conditionally on completed validation;
that condition has not been met. Source preparation is permitted locally.

Website download promotion must run through `scripts/release/certified_publish.py
CERTIFICATE -- DEPLOYMENT_COMMAND ...` (or the identical global wrapper), after
`scripts/set-release.mjs` has bound website metadata to the same certified ZIP
and Setup hashes. Do not invoke bare deployment/upload commands as a workaround.
