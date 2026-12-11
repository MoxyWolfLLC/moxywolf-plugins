"""FF-001.13: run the copied upstream suites under skills/tests/ through unittest discovery.

Two of the four upstream files (test_terms.py, test_dataroom.py) have no `unittest.main()`, so running
them directly, as run_all_tests.py does, defines their tests and runs none. They stay byte for byte, so
this runs them all and fails when nothing ran."""
import os
import sys
import unittest

TESTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skills", "tests")

if __name__ == "__main__":
    sys.path.insert(0, TESTS)   # the upstream files import their own _load.py
    suite = unittest.defaultTestLoader.discover(TESTS, pattern="test_*.py", top_level_dir=TESTS)
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    print(f"upstream seed suites: {result.testsRun} test(s) ran from {TESTS}")
    sys.exit(0 if result.testsRun > 0 and result.wasSuccessful() else 1)
