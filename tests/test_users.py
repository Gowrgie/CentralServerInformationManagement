import unittest
from uuid import uuid4

from server.database import open_database
from server.users import create_user, deactivate_user, find_user_by_identifier


class UserManagementTest(unittest.TestCase):
    def setUp(self):
        self.database = open_database()
        self.addCleanup(self.database.close)
        self.identifier = str(uuid4())

    def assert_permissions(self, permissions):
        user = create_user(self.database, self.identifier, permissions=permissions)
        self.assertEqual(user["identifier"], self.identifier)
        self.assertEqual(user["role"], "USER")
        self.assertTrue(user["is_active"])
        self.assertEqual(user["permissions"], permissions)
        self.assertEqual(find_user_by_identifier(self.database, self.identifier), user)

    def test_no_permissions(self):
        self.assert_permissions([])

    def test_exterior_only(self):
        self.assert_permissions(["EXTERIOR"])

    def test_interior_only(self):
        self.assert_permissions(["INTERIOR"])

    def test_both_doors(self):
        self.assert_permissions(["EXTERIOR", "INTERIOR"])

    def test_deactivation_preserves_permissions(self):
        user = create_user(self.database, self.identifier, permissions=["INTERIOR"])
        self.assertTrue(deactivate_user(self.database, self.identifier))
        self.assertFalse(deactivate_user(self.database, self.identifier))
        self.assertEqual(
            find_user_by_identifier(self.database, self.identifier),
            {**user, "is_active": False},
        )

    def test_invalid_door_permissions_leave_no_user(self):
        with self.assertRaises(ValueError):
            create_user(self.database, self.identifier, permissions=["INVALID"])
        self.assertIsNone(find_user_by_identifier(self.database, self.identifier))
