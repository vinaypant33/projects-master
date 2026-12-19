"""A small dbt-style model runner for SQLite.

Every .sql file under models/ is one model: a SELECT statement. A model can
point at another with {{ ref('model_name') }}. The runner works out the
dependency order and materializes each model as a table.
"""
import graphlib
import re
import sqlite3
from pathlib import Path

REF = re.compile(r"\{\{\s*ref\(\s*['\"](\w+)['\"]\s*\)\s*\}\}")
MODELS_DIR = Path(__file__).resolve().parent.parent / "models"


def load_models(models_dir: Path = MODELS_DIR) -> dict:
    models = {}
    for path in sorted(models_dir.rglob("*.sql")):
        if path.stem in models:
            raise ValueError(f"duplicate model name: {path.stem}")
        models[path.stem] = path.read_text()
    return models


def dependencies(models: dict) -> dict:
    deps = {name: set(REF.findall(sql)) for name, sql in models.items()}
    unknown = {d for ds in deps.values() for d in ds} - models.keys()
    if unknown:
        raise ValueError(f"ref() to unknown model(s): {sorted(unknown)}")
    return deps


def build_order(models: dict) -> list:
    return list(graphlib.TopologicalSorter(dependencies(models)).static_order())


def lineage_mermaid(models: dict) -> str:
    """Model lineage as a Mermaid flowchart, sources included."""
    lines = ["flowchart LR"]
    for name, deps in sorted(dependencies(models).items()):
        sources = sorted(set(re.findall(r"\b(legacy_\w+)\b", models[name])))
        for parent in sorted(deps) + sources:
            lines.append(f"    {parent} --> {name}")
    return "\n".join(lines)


def compile_sql(sql: str) -> str:
    return REF.sub(lambda m: m.group(1), sql).strip().rstrip(";")


def build(conn: sqlite3.Connection, models_dir: Path = MODELS_DIR) -> list:
    """Build every model; returns [(model, row_count)] in build order."""
    models = load_models(models_dir)
    results = []
    for name in build_order(models):
        conn.execute(f"DROP TABLE IF EXISTS {name}")
        conn.execute(f"CREATE TABLE {name} AS {compile_sql(models[name])}")
        results.append((name, conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]))
    conn.commit()
    return results
