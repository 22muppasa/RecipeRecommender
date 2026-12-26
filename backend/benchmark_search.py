"""Warm search benchmark on the bundled data. Run from backend/."""
import logging
import math
import time
from pathlib import Path
from src.simple_recipe_engine import SimpleRecipeEngine

QUERIES = ["salmon", "chocolate", "tomato basil", "rice beans", "chicken garlic",
           "lemon", "onion potato", "apple cinnamon", "cheese", "pasta tomato"]


def main():
    logging.disable(logging.INFO)
    path = Path(__file__).parent / "src/data/recipes_deploy_10k.csv"
    engine = SimpleRecipeEngine(str(path), background_load=False)
    if not engine.recipes:
        assert engine.load_recipes()
    times = []
    for lap in range(21):
        for query in QUERIES:
            start = time.perf_counter_ns()
            hits = engine.search_recipes(query.split(), top_n=6)
            elapsed = (time.perf_counter_ns() - start) / 1e6
            assert 0 < len(hits) <= 6, query
            if lap:
                times.append(elapsed)
    times.sort()
    print(f"{len(engine.recipes)} indexed | {len(times)} searches | "
          f"p50 {times[math.ceil(.50 * len(times))-1]:.3f} ms | "
          f"p95 {times[math.ceil(.95 * len(times))-1]:.3f} ms")


if __name__ == "__main__":
    main()
