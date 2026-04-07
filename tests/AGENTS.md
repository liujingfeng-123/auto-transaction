# TESTS DIRECTORY KNOWLEDGE BASE

**Generated:** 2026-04-07
**Total Files:** 27 (21 pytest test files + 4 verify scripts + conftest.py + __init__.py)

## OVERVIEW

Comprehensive pytest suite with fixtures, mocking, E2E workflows, and standalone verification scripts for manual sanity checks.

## STRUCTURE

```
tests/
├── conftest.py                # 347 lines: fixtures (temp DB, mock AkShare, configs)
├── test_e2e.py                # End-to-end integration tests (5 workflows)
├── test_smoke.py              # Quick sanity tests for CI pipeline
├── test_*.py                  # 21 pytest test files (strategies, risk, trading, data)
├── verify_*.py                # 4 standalone verification scripts (NOT pytest)
└── __init__.py                # Empty marker file
```

## WHERE TO LOOK

| Need | File | Details |
|------|------|---------|
| Add fixture | `conftest.py:33-347` | Database fixtures (lines 33-86), Mock AkShare (92-163), Config fixtures (169-252) |
| Mock AkShare data | `conftest.py:92-163` | `mock_akshare_data`, `mock_akshare_stock_zh_a_hist` fixtures |
| Temp database | `conftest.py:33-56` | `temp_database`, `temp_database_with_data` fixtures |
| Sample configs | `conftest.py:169-222` | `sample_config` dict with complete trading system config |
| E2E workflow testing | `test_e2e.py:30-100` | `TestDataPipeline`, `TestScreeningPipeline`, `TestBacktest` classes |
| Manual verification | `verify_database.py`, `verify_config.py`, `verify_downloader.py`, `verify_base_strategy.py` | Run directly: `python verify_database.py` |

## CONVENTIONS

### Test Naming (Mandatory)
- Files: `test_*.py` (pytest auto-discovery)
- Classes: `TestFeature` or `TestEdgeCases` pattern
- Methods: `test_<scenario>_<expected_result>`
- Example: `test_fixed_stop_loss_triggers_correctly`

### Fixtures Usage
- Request fixtures by parameter name: `def test_xxx(mock_akshare_data, temp_database)`
- Autouse fixtures: `reset_environment` (conftest.py:284) auto-runs for every test
- Utility fixtures: `assert_dataframe_equal`, `assert_series_equal` for DataFrame/Series comparison

### Mocking Pattern
- Use `@patch('src.data.downloader.ak.stock_zh_a_hist')` decorator
- Prefer `mock_akshare_data` fixture over ad-hoc mocks
- Mock at module level: `@patch('src.data.downloader.ak')` not `@patch('ak')`

### pytest Markers
- `@pytest.mark.unit` - Fast unit tests, no external dependencies
- `@pytest.mark.integration` - Database, file I/O, multi-module tests
- `@pytest.mark.slow` - Backtests, E2E tests (>1s runtime)
- `@pytest.mark.smoke` - Quick sanity checks for CI pipeline

### Edge Case Testing Pattern
Every test file must include `TestEdgeCases` class:
```python
class TestEdgeCases:
    def test_zero_price_handling(self): ...
    def test_negative_values(self): ...
    def test_missing_data(self): ...
```

### Verify Scripts (NOT pytest)
- Purpose: Manual sanity checks, debugging, one-off verification
- Execution: `python verify_database.py` (standalone, not pytest)
- Pattern: Define `main()` function, print results, return exit code
- Difference: Use `print()` + manual test functions, not pytest's `assert` + fixtures

## ANTI-PATTERNS

### DO NOT
- **Bare `except:`** in test code - catch specific exceptions: `except ValueError:`, `except SQLAlchemyError:`
- **Mix verify scripts with pytest** - verify_*.py are standalone, not pytest tests
- **Skip fixtures** - Always use `mock_akshare_data` instead of calling real AkShare API
- **Hardcode paths** - Use `temp_database` fixture for isolated testing
- **Share database state** - Each test gets fresh temp DB via `temp_database` fixture
- **Ignore autouse fixtures** - `reset_environment` auto-runs, don't duplicate env cleanup

### AVOID
- **Real API calls in tests** - Rate limiting, flakiness, network dependency
- **Global state in fixtures** - Fixtures should be isolated per test
- **pytest assertions in verify scripts** - Verify scripts use manual check logic + print
- **Skipping edge case tests** - Every test file needs `TestEdgeCases` class