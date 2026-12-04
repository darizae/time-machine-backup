import unittest
from unittest.mock import patch
import guardian

class SnapshotTests(unittest.TestCase):
    def test_tahoe_snapshot_metadata(self):
        names = guardian.completed_snapshot_names({"Snapshots":[
            {"SnapshotName":"com.apple.TimeMachine.2026-12-04-130039.backup"},
            {"SnapshotName":"com.apple.TimeMachine.2026-12-04-132227.backup"},
            {"SnapshotName":"unrelated-snapshot"}]})
        self.assertEqual(len(names),2)
    def test_older_schema(self):
        self.assertEqual(guardian.completed_snapshot_names({"Snapshots":[
            {"Name":"com.apple.TimeMachine.2026-12-04-130039.backup"}]}),
            {"com.apple.TimeMachine.2026-12-04-130039.backup"})
    def test_unknown_schema_fails_closed(self):
        with self.assertRaises(RuntimeError):
            guardian.completed_snapshot_names({"Snapshots":[{"Unexpected":"x"}]})
    def test_crypto_migration_refuses_ejection(self):
        cfg={"volume_uuid":"TEST"}
        v={"APFSContainerReference":"disk5"}
        for migrating in (True,None):
            c={"Containers":[{"Volumes":[{"APFSVolumeUUID":"TEST","Roles":["Backup"],
                 "CryptoMigrationOn":migrating}],"PhysicalStores":[{"DeviceIdentifier":"disk4s2"}]}]}
            with patch.object(guardian,"plist",return_value=c):
                with self.assertRaisesRegex(RuntimeError,"encryption/decryption"):
                    guardian.physical(cfg,v)

if __name__=="__main__":
    unittest.main()
