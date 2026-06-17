# sample-repo

A tiny, intentionally-simple Python service used as **repo context** for PRSense.

It is not meant to be run. PRSense indexes these files, chunks them, and
retrieves the chunks most relevant to an incoming diff (by filename, imports,
symbols, and keyword overlap) so the reviewer has surrounding context.

```
app/
  __init__.py
  config.py     # environment-driven configuration
  db.py         # thin DB helper with parameterized queries
  users.py      # user lookup/creation service
tests/
  test_users.py # existing tests for users.py
```


