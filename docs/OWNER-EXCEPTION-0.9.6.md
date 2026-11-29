# Owner-authorized uncertified test release: 0.9.6 only

On 2026-11-28 (owner timezone America/New_York), after being explicitly asked
whether publication before the required full certification was authorized, the
owner replied:

> Yes, I authorize publishing 0.9.6 as an uncertified test build. Get the Windows installer built and upload all the changes so I can test the whole download process on my laptop.

The owner also authorized replacing the current public download selection and
then required equivalent Windows/Mac/Linux fixes and native validation.

This is a specific exception allowing publication of this test build before
laptop/manual full download certification. It is not a certificate or a claim
that unexecuted tests passed. Do not disable the ordinary certificate verifier,
forge PASS evidence, exempt subsequent releases, or overwrite historical assets.
Run the standard verifier and retain its incomplete result. Bind the exception
to the exact final commit and artifact hashes in the publication evidence.
Label the website and GitHub release UNCERTIFIED TEST BUILD. Keep security
protections enabled and the unsigned-publisher limitation disclosed. Execute
hosted native checks on Windows, Linux and both Mac architectures; report limits.
