"""Small, deterministic search fixtures. No Flask server or network needed."""
import csv
import tempfile
import unittest
from pathlib import Path

from src.simple_recipe_engine import SimpleRecipeEngine


def recipe(identifier, parts, quantities='c("1")', instructions='c("Mix thoroughly.")'):
    return {
        "RecipeId": identifier,
        "Name": f"Example {identifier}",
        "RecipeIngredientParts": parts,
        "RecipeIngredientQuantities": quantities,
        "RecipeInstructions": instructions,
    }


class SearchTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        file = Path(folder.name) / "fixture.csv"
        rows = [
            recipe("b", 'c("tomato", "basil", "oil")', 'c("2", "", "1 tsp")'),
            recipe("a", 'c("tomato", "onion")'),
            recipe("c", 'c("basil")'),
            recipe("b", 'c("nutmeg")'),
            recipe("bad", "", instructions=""),
        ]
        with file.open("w", encoding="utf8", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        self.engine = SimpleRecipeEngine(str(file), background_load=False)
        self.assertTrue(self.engine.load_recipes())

    def test_empty_and_no_match(self):
        for query in ([], [""], ["cups of"], ["pepper"]):
            with self.subTest(query=query):
                self.assertEqual(self.engine.search_recipes(query), [])

    def test_equal_scores_keep_input_order(self):
        for query in (["tomato"], ["TOMATO!"]):
            hits = self.engine.search_recipes(query)
            self.assertEqual([hit["id"] for hit in hits], ["b", "a"])
            self.assertEqual(self.engine.search_recipes(query, top_n=1), hits[:1])

    def test_two_term_overlap(self):
        hits = self.engine.search_recipes(["basil tomato"])
        self.assertEqual([(h["id"], h["similarityScore"]) for h in hits],
                         [("b", 1.0), ("a", 0.5), ("c", 0.5)])
        self.assertEqual(hits, self.engine.search_recipes(["tomato basil"]))
        self.assertNotIn("similarityScore", self.engine.get_recipe_by_id("b"))

    def test_quantities_stay_aligned(self):
        self.assertEqual(self.engine.get_recipe_by_id("b")["ingredients"],
                         ["2 tomato", "basil", "1 tsp oil"])
        self.assertEqual(self.engine.get_recipe_by_id("a")["ingredients"],
                         ["1 tomato", "onion"])

    def test_duplicate_ids_and_missing_data(self):
        self.assertTrue(self.engine.fully_loaded)
        self.assertEqual(len(self.engine.recipes), 3)
        self.assertIsNone(self.engine.get_recipe_by_id("bad"))
        self.assertEqual(self.engine.search_recipes(["nutmeg"]), [])
        self.assertIsNone(self.engine.process_recipe_row(recipe("x", 'c("rice")', instructions=""), 0))

    def test_limits(self):
        for limit in (-1, 0):
            self.assertEqual(self.engine.search_recipes(["tomato"], top_n=limit), [])


if __name__ == "__main__":
    unittest.main()
