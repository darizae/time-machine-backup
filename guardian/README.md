# Backup Guardian
Local configuration at ~/Library/Application Support/Backup Guardian/config.json
(volume_uuid, destination_id). Run with /usr/bin/python3 guardian.py --check for
read-only validation. A per-user launchd StartOnMount agent starts the script on
mount; it exits when no configured volume is mounted. Pause before recovery by
creating the file ~/Library/Application Support/Backup Guardian/paused; remove
it to resume. Never force-eject. Do not copy upstream installer.
