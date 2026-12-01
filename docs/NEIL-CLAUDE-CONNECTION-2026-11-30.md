# Claude extension startup and assistant identity — release blocker

The supplied screenshots show an enabled CADWiz desktop extension with
"Unable to connect to extension server", a green "Connected to Claude" header,
and a red Connection section. The supplied Codex transcript reports working
CADWiz document access. These are distinct facts, not evidence of user error.

Confirmed local reproductions:
- The old header used the aggregate bridge.connected flag with a hard-coded
  Claude label. A Codex heartbeat could therefore claim Claude was connected.
- app_of accepted "Codex CLI", but classified codex_cli and codex-cli as desktop
  Codex. The identity parser now normalizes those separators.

The revised header checks the selected assistant's authenticated heartbeat,
names the actual detected assistants, keeps Connect available for a missing
selected assistant, and separates connector presence from model access.
An unidentified older bridge signal is amber, never proof of Claude access.
This is a local source correction, not a shipped fix on Neil's Mac.

The extension startup root cause is NOT established by these screenshots.
An empty manual mcpServers object is compatible with an installed desktop
extension; do not add a competing FreeCAD MCP server or overwrite settings.
The packaged launcher already checks runtime paths and extension/add-on version
agreement and emits CW-SETUP-RUNTIME or CW-SETUP-LAUNCH errors to extension logs.
Possible path/version/runtime failures must be resolved from the actual log,
not chosen speculatively. Preserve the working Codex connection and models.

Next diagnostic on Neil's Mac:
1. Keep the working FreeCAD session and Codex connection intact.
2. In Claude Settings → Desktop app → Extensions → CADWiz, open the extension
   logs and capture the startup error (especially any CW-SETUP code). Share
   only that error after removing credentials, not an entire settings file.
3. Match that error to the actual installed runtime/add-on/extension version.
   Use CADWiz's existing Add to Claude repair flow for a confirmed stale
   extension; preserve backups and unrelated connectors. Fully quit/reopen
   Claude after installing the matching extension, then start a new chat.
4. In that chat verify CADWiz tools are present and call connection_status and
   inspect_document on the actual open file. Merely enabling the extension or
   seeing a heartbeat is insufficient.

Reference: Anthropic's desktop extension installation/troubleshooting guide:
https://support.claude.com/en/articles/10949351-getting-started-with-local-mcp-servers-on-claude-desktop

Qualification: regressions must fail on the preceding implementation; run the
full source suite and exact-package native UI/launcher checks before 1.0.
Actual Claude-on-Neil's-Mac success remains unverified. Do not publish.

Follow-up screenshots report a green signal disappearing after about 30 seconds,
despite repeated reboots and reversed application startup order. The current
source retains heartbeats for 90 seconds; the screenshots do not establish the
exact installed timeout/version or which client produced that signal. Do not
inflate the timeout to conceal failure. A fake-clock regression now expires
Claude's signal while preserving a newer Codex CLI signal and verifies that the
selected Claude stays red. Generic guidance no longer assumes a Windows tray
or promises that merely opening an app connects it within 30 seconds.
The reported M1/8GB configuration alone does not identify the startup cause.

## Handshake-stall follow-up

The owner's pasted log interpretation reports initialize sent without a reply
or tools/list, followed by disconnect. The raw log files were named in the
message but were not attached as readable local files. Do not treat that
interpretation as a completed forensic review of the actual logs.

"Era probe verdict" is absent from the reviewed CADWiz launcher/server code.
Reports in Anthropic's issue tracker describe this as Claude's sibling-server
capability probing; it is not evidence of a FreeCAD bridge version generation.
https://github.com/anthropics/claude-ai-mcp/issues/898

A separate project's report describes the same initialize stall with a Node
wrapper spawning a child with inherited stdio in Claude's embedded host:
https://github.com/bee-computer/bee-cli/issues/34
That report is corroborating user evidence, not an official resolution.

CADWiz also used inherited stdio. A new isolated VM-host regression supplies
JavaScript streams independent of OS descriptors and starts a real Python child.
The previous launcher fails to return initialize; explicit pipes pass. The
launcher now forwards host stdin/stdout/stderr, handles a closed child input,
and detaches/pauses input after child close. No protocol payload is logged and
no models, accounts or assistant settings are changed. The private MCPB was
rebuilt from source; this does not publish an update to Neil.

The actual macOS runtime record normally lives at
~/Library/Application Support/CADWiz/runtime.json (unless CADWIZ_SETUP_DIR is
explicitly set), not inside the FreeCAD bundle. The stalled-handshake hypothesis
must be confirmed with the real Claude built-in host and Neil's log pair.
Ordinary Node/native-Python tests and the simulated embedded streams are
separate evidence; neither is proof that Neil's Mac is repaired.

Actual logs subsequently supplied: all six files were read locally and hashed.
The extension log has16 initialize requests and no server response or tools/list.
main.log reveals8 earlier version-mismatch errors on November22–23 and2 missing
runtime-path errors at22:41 on November30. Later launches emit Python startup
warnings under Claude UtilityProcess but still do not complete initialization.
The older assertion that nothing in the logs is an error was incorrect.
The detailed private report is Downloads/Neil-Claude-Diagnosis-20261130.txt;
parsed evidence is work/neil-claude-log-evidence-20261130.json in the owner repo.
Original logs are not part of this public source checkout or any release bundle.

Stronger simulation added after the owner's hardware question: the embedded-host
stream harness now also starts the actual CADWiz server through native FreeCAD
Python, with an isolated runtime record in a path containing spaces. It requires
a valid initialize response identifying CADWiz, sends initialized and tools/list,
and checks inspect_document and connection_status are present. Both stream tests
passed locally in13.82seconds. No owner bridge or model was used. This is an
actual server inside a simulated host on Windows, not Claude Desktop on macOS.
The native matrix is wired to run this test on Apple Silicon and Intel macOS and
Linux; those changed-source remote runs have not yet been executed. The matrix
macOS version is not a claim to duplicate Neil's exact Tahoe26.6.2 installation.
