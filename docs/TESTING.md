# Testing Guide

Run the complete automated backend unit, integration, and end-to-end API test suite:
```bash
PYTHONPATH=backend python3 -m unittest discover -s tests/backend -v
```

Run the frontend structure and page verification suite:
```bash
node tests/frontend/test_frontend_structure.mjs
```
