"""Regression checks for owner isolation, listing order and delete semantics."""

from service import InventoryService
from test_support import DatabaseCase


class IsolationRegressionTests(DatabaseCase):
    def test_list_returns_only_own_items_sorted_by_sku(self):
        self.post(user="u", sku="B-2")
        self.post(user="u", sku="A-1")
        self.post(user="u", sku="C-3")
        self.post(user="other", sku="A-0")

        response = self.service.handle("GET", "/items", "u")

        self.assertEqual(response.status, 200)
        self.assertEqual(
            [item["sku"] for item in response.body], ["A-1", "B-2", "C-3"]
        )
        self.assertTrue(all(item["owner"] == "u" for item in response.body))

    def test_list_is_empty_when_user_owns_nothing(self):
        self.post(user="u", sku="A-1")

        response = self.service.handle("GET", "/items", "nobody")

        self.assertEqual(response.status, 200)
        self.assertEqual(response.body, [])

    def test_foreign_get_matches_missing_get_and_changes_nothing(self):
        path = self.seed(user="u")
        before = self.collection.find_one({})

        foreign = self.service.handle("GET", path, "other")
        missing = self.service.handle(
            "GET", "/items/" + "0" * 24, "other"
        )

        self.assertEqual(foreign, self.error(404, "item_not_found"))
        self.assertEqual(foreign, missing)
        self.assertEqual(self.collection.find_one({}), before)

    def test_foreign_delete_returns_404_and_keeps_document(self):
        path = self.seed(user="u")
        before = self.collection.find_one({})

        response = self.service.handle("DELETE", path, "other")

        self.assertEqual(response, self.error(404, "item_not_found"))
        self.assertEqual(self.collection.find_one({}), before)

    def test_repeated_delete_returns_404(self):
        path = self.seed(user="u")

        first = self.service.handle("DELETE", path, "u")
        second = self.service.handle("DELETE", path, "u")

        self.assertEqual(first.status, 204)
        self.assertIsNone(first.body)
        self.assertEqual(second, self.error(404, "item_not_found"))


class PatchLockingRegressionTests(DatabaseCase):
    def patch(self, service, path, user="u", **values):
        return service.handle("PATCH", path, user, values)

    def test_unchanged_values_still_increment_version(self):
        path = self.seed(user="u")

        response = self.patch(self.service, path, name="Seed", quantity=3, version=1)

        self.assertEqual(response.status, 200)
        self.assertEqual(response.body["name"], "Seed")
        self.assertEqual(response.body["quantity"], 3)
        self.assertEqual(response.body["version"], 2)
        stored = self.collection.find_one({})
        self.assertEqual(stored["version"], 2)
        self.assertEqual(stored["name"], "Seed")
        self.assertEqual(stored["quantity"], 3)

    def test_second_patch_on_same_version_is_409_and_mutates_nothing(self):
        path = self.seed(user="u")
        first = self.patch(self.service, path, quantity=9, version=1)
        self.assertEqual(first.status, 200)
        before = self.collection.find_one({})

        second = self.patch(self.service, path, quantity=7, version=1)

        self.assertEqual(second, self.error(409, "version_conflict"))
        self.assertEqual(self.collection.find_one({}), before)

    def test_missing_item_patch_is_404_and_creates_nothing(self):
        before = self.collection.count_documents({})

        response = self.patch(self.service, "/items/" + "0" * 24, quantity=7, version=1)

        self.assertEqual(response, self.error(404, "item_not_found"))
        self.assertEqual(self.collection.count_documents({}), before)

    def test_one_success_across_service_instances(self):
        path = self.seed(user="u")
        other_service = InventoryService(self.collection)

        first = self.patch(self.service, path, quantity=5, version=1)
        second = self.patch(other_service, path, quantity=6, version=1)

        self.assertEqual(first.status, 200)
        self.assertEqual(first.body["version"], 2)
        self.assertEqual(second, self.error(409, "version_conflict"))
        stored = self.collection.find_one({})
        self.assertEqual(stored["quantity"], 5)
        self.assertEqual(stored["version"], 2)
