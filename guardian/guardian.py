#!/usr/bin/python3
"""Event-driven Time Machine backup and fail-closed physical disk ejection."""
import json, os, pathlib, plistlib, re, subprocess, sys, time

BASE = pathlib.Path.home() / "Library/Application Support/Backup Guardian"
DISK = "/usr/sbin/diskutil"
TM = "/usr/bin/tmutil"
PATTERN = re.compile(r"com\.apple\.TimeMachine\.\d{4}-\d{2}-\d{2}-\d{6}\.backup")

def run(*args, timeout=30):
    return subprocess.check_output(args, stderr=subprocess.PIPE, timeout=timeout)

def plist(*args):
    return plistlib.loads(run(*args))

def status():
    s = run(TM, "status").decode()
    m = re.search(r"(?m)^\s*Running\s*=\s*([01]);", s)
    if not m:
        raise RuntimeError("Unknown Time Machine status")
    d = re.search(r"(?m)^\s*DestinationID\s*=\s*\"?([A-Fa-f0-9-]+)\"?;", s)
    return m.group(1) == "1", d.group(1).upper() if d else None

def volume(cfg):
    try:
        v = plist(DISK, "info", "-plist", cfg["volume_uuid"])
    except subprocess.CalledProcessError:
        return None
    if (v.get("VolumeUUID", "").upper() != cfg["volume_uuid"] or
        v.get("Internal") is not False or v.get("FilesystemType") != "apfs" or
        v.get("BusProtocol") != "USB" or not v.get("MountPoint")):
        return None
    return v

def destination(cfg, v):
    ds = plist(TM, "destinationinfo", "-X")["Destinations"]
    return any(d.get("ID","").upper() == cfg["destination_id"] and
               d.get("Kind") == "Local" and d.get("MountPoint") == v["MountPoint"]
               for d in ds)

def snapshots(v):
    data = plist(DISK, "apfs", "listSnapshots", "-plist", v["DeviceIdentifier"])
    return completed_snapshot_names(data)

def completed_snapshot_names(data):
    names = set()
    for entry in data["Snapshots"]:
        name = entry.get("SnapshotName") or entry.get("Name")
        if not isinstance(name, str):
            raise RuntimeError("Unknown APFS snapshot metadata schema")
        if PATTERN.fullmatch(name):
            names.add(name)
    return names

def physical(cfg, v):
    containers = plist(DISK, "apfs", "list", "-plist", v["APFSContainerReference"])["Containers"]
    if len(containers) != 1:
        raise RuntimeError("Ambiguous APFS container")
    c = containers[0]
    volumes, stores = c["Volumes"], c["PhysicalStores"]
    if (len(volumes) != 1 or len(stores) != 1 or
        volumes[0].get("APFSVolumeUUID","").upper() != cfg["volume_uuid"] or
        "Backup" not in volumes[0].get("Roles", [])):
        raise RuntimeError("Disk no longer dedicated to Time Machine")
    if volumes[0].get("CryptoMigrationOn") is not False:
        raise RuntimeError("APFS encryption/decryption running or status unknown; disk left mounted")
    p = plist(DISK, "info", "-plist", stores[0]["DeviceIdentifier"])
    whole = p["ParentWholeDisk"]
    w = plist(DISK, "info", "-plist", whole)
    if w.get("Internal") is not False or w.get("BusProtocol") != "USB":
        raise RuntimeError("Not an external USB disk")
    entries = plist(DISK, "list", "-plist", whole)["AllDisksAndPartitions"]
    if len(entries) != 1 or entries[0]["DeviceIdentifier"] != whole:
        raise RuntimeError("Unexpected physical disk layout")
    partitions = entries[0]["Partitions"]
    if sorted(x["Content"] for x in partitions) != ["Apple_APFS", "EFI"]:
        raise RuntimeError("Additional partitions detected")
    if not any(x["DeviceIdentifier"] == stores[0]["DeviceIdentifier"] and
               x["Content"] == "Apple_APFS" for x in partitions):
        raise RuntimeError("Physical store mismatch")
    return whole

def notify(message):
    # Pass constant text as argv, not interpolated AppleScript.
    try:
        subprocess.run(["/usr/bin/osascript", "-e",
          'on run argv\n display notification (item 1 of argv) with title "Backup Guardian"\nend run',
          message], timeout=15, check=True, stdout=subprocess.DEVNULL)
    except Exception as e:
        print("Notification failed:", e, flush=True)

def log(message):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), message, flush=True)

def main():
    if (BASE / "paused").exists() and "--check" not in sys.argv:
        return
    cfg = json.loads((BASE / "config.json").read_text())
    v = volume(cfg)
    if not v:
        return
    if not destination(cfg, v):
        raise RuntimeError("Configured Time Machine destination mismatch")
    physical(cfg, v)
    before = snapshots(v)
    if "--check" in sys.argv:
        log("Read-only check passed: destination, USB disk, APFS role and snapshot listing.")
        log("Existing completed snapshots: " + str(len(before)))
        return
    running, dest = status()
    if running and dest != cfg["destination_id"]:
        raise RuntimeError("Another or unknown backup is running")
    if not running:
        log("Starting backup for configured destination")
        run(TM, "startbackup", "-b", "-d", cfg["destination_id"], timeout=86400)
    else:
        log("Watching already active backup")
    deadline = time.monotonic() + 86400
    while time.monotonic() < deadline:
        if (BASE / "paused").exists():
            log("Paused; leaving disk mounted")
            return
        v = volume(cfg)
        if not v:
            raise RuntimeError("Disk disconnected or locked")
        running, dest = status()
        if running:
            if dest != cfg["destination_id"]:
                raise RuntimeError("Unexpected backup destination")
            time.sleep(20)
            continue
        time.sleep(5)
        if status()[0]:
            continue
        v = volume(cfg)
        if not v or not destination(cfg, v):
            raise RuntimeError("Destination disappeared or changed")
        after = snapshots(v)
        if not (after - before):
            raise RuntimeError("No new completed backup snapshot; disk left mounted")
        whole = physical(cfg, v)
        if (BASE / "paused").exists() or status()[0]:
            raise RuntimeError("Paused or backup active; disk left mounted")
        # Normal eject only; never force and never stop a backup.
        run(DISK, "eject", whole, timeout=60)
        log("New completed snapshot: " + max(after - before) + "; disk ejected.")
        notify("Backup completed. You can safely unplug your Toshiba.")
        return
    raise RuntimeError("Backup watch timed out; disk left mounted")

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log("SAFE STOP: " + str(e))
        if "--check" not in sys.argv:
            notify("Backup or ejection could not be verified. Check Time Machine before unplugging.")
        sys.exit(1)

