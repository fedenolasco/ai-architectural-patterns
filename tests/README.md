# Tests

Add lightweight validation here as the repository gains executable examples or shared utilities.

The workspace dependency baseline includes `pytest`, but the smoke tests are
also written so they can run with Python's built-in `unittest` module.

Examples:

```bash
python -m pytest tests/test_vector_rag_baseline_smoke.py -q
python -m unittest tests.test_vector_rag_baseline_smoke
```
