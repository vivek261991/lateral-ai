import os
import shutil
import unittest
from lateral_engine import LateralEngine

class TestLateralEngine(unittest.TestCase):
    TEST_DIR = "test_lateral_memory"

    @classmethod
    def setUpClass(cls):
        # clean up before starting
        if os.path.exists(cls.TEST_DIR):
            shutil.rmtree(cls.TEST_DIR)

    def setUp(self):
        self.engine = LateralEngine(persistence_dir=self.TEST_DIR)

    def tearDown(self):
        pass

    @classmethod
    def tearDownClass(cls):
        # Cleanup
        if os.path.exists(cls.TEST_DIR):
            try:
                shutil.rmtree(cls.TEST_DIR)
            except Exception as e:
                print(f"Could not delete test dir: {e}")

    def test_save_and_retrieve(self):
        print("\nTesting Save and Retrieve...")
        thought1 = "The quick brown fox jumps over the lazy dog."
        thought2 = "I need to buy milk and eggs."
        thought3 = "Foxes are wild animals."

        id1 = self.engine.save_thought(thought1)
        self.engine.save_thought(thought2)
        self.engine.save_thought(thought3)

        print(f"Saved thought ID: {id1}")

        # Test retrieval
        print("Query: 'animal'")
        results = self.engine.retrieve_related("animal", n_results=3)

        self.assertTrue(len(results) > 0)
        print("Results:")
        for r in results:
            print(f" - {r['text']} (Score: {r['score']})")

        scores = {r['text']: r['score'] for r in results}
        if thought3 in scores and thought2 in scores:
             self.assertLess(scores[thought3], scores[thought2], "Fox thought should be closer to 'animal' than milk thought")

    def test_exclude_id(self):
        print("\nTesting ID Exclusion...")
        thought = "Unique thought for exclusion test"
        tid = self.engine.save_thought(thought)

        # Query with same text, should return itself if not excluded
        results = self.engine.retrieve_related(thought, n_results=1)
        self.assertEqual(results[0]['id'], tid)

        # Query with exclusion
        results_excluded = self.engine.retrieve_related(thought, n_results=1, exclude_id=tid)
        if len(results_excluded) > 0:
            self.assertNotEqual(results_excluded[0]['id'], tid)
            print(f"Excluded result: {results_excluded[0]['text']}")
        else:
            print("No other results found (expected if only one doc exists)")

if __name__ == '__main__':
    unittest.main()
