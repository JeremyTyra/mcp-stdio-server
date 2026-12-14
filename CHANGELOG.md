## 0.2.0
- Fix: README rendered a stray character instead of closing backticks.
- Fix: non-object requests, or a missing or non-string method, crashed or returned a misleading error; they now return -32600.
- Fix: non-object params/arguments now return -32602 instead of raising.
- Fix: generated schemas for list[str], Optional[T] and T | None fell back to string.
- Add: JSON-RPC batch support on the stdio loop.
- Add: ruff lint in CI.

## 0.1.0
- Initial release.
