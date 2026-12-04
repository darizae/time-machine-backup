# Static review (2026-12-04)
Upstream commit d27e869531e74af8b9e4289c6278b870cd720b28.
Repomix 1.19.0 XML parsable export: 16 text files, secret scan clear.
Unmixer dry run and reconstruction: 16 files, zero skipped.
Upstream terminal installer downloads executable shell code in README, matches a
volume by name/grep, unmounts despite backup command failure, uses predictable
/tmp/agent.plist, and has no independent new-snapshot check. GUI installer
generates similar shell code; it is not installed. No upstream scripts, binary,
hooks, Xcode project or dependencies executed. Binary assets not audited.
Replacement: absolute system commands, local UUID configuration, dedicated USB
APFS Backup volume and physical layout checks, successful blocking backup or
observation of active backup, new destination snapshot, idle status recheck,
non-force eject, pause flag, notification. No sudo, network calls or persistent
polling while disconnected. Still not a security boundary against a privileged
attacker. Snapshot existence is not a full restore test. macOS API behavior may
change; fail closed. No personal device identifiers committed.
