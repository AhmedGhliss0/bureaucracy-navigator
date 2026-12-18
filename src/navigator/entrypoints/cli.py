"""Command line: crawl, index, ask, eval, init-db, serve. Thin wrappers over use cases."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer
import yaml

from navigator.adapters.postgres.store import PostgresIndex
from navigator.application.evaluate import EvalCase, evaluate_retrieval
from navigator.domain.checklist import FactValue, build_checklist, coerce_fact
from navigator.domain.gate import recommend_threshold
from navigator.domain.models import Language, Refusal
from navigator.entrypoints.container import Services, build
from navigator.entrypoints.settings import Settings

app = typer.Typer(
    no_args_is_help=True,
    help="Bureaucracy Navigator: grounded answers from official German sources.",
)


def _services() -> Services:
    return build(Settings())


@app.command()
def init_db(
    recreate: Annotated[
        bool,
        typer.Option(
            "--recreate", help="drop and recreate the tables (embedding dimension changed)"
        ),
    ] = False,
) -> None:
    """Create tables and indexes (Postgres store only). Idempotent unless --recreate."""
    svc = _services()
    if not isinstance(svc.index, PostgresIndex):
        typer.echo("store is 'memory'; nothing to initialise")
        return
    if recreate:
        svc.index.reset_schema()
        typer.echo(f"schema recreated for {svc.embedder.dimension}-dimensional embeddings")
        return
    svc.index.initialise_schema()
    typer.echo("schema ready")


@app.command()
def crawl(
    snapshot: Annotated[
        bool, typer.Option(help="Write extracted sections as JSON under data/snapshots")
    ] = True,
) -> None:
    """Fetch every page in sources/allowlist.yaml, extract sections, index them."""
    svc = _services()
    report = svc.crawler.crawl(svc.page_urls)
    for failure in report.failures:
        typer.echo(f"FAIL {failure.url}: {failure.reason}", err=True)
    if snapshot:
        svc.settings.snapshot_dir.mkdir(parents=True, exist_ok=True)
        for doc in report.documents:
            path = svc.settings.snapshot_dir / (doc.content_hash[:12] + ".json")
            path.write_text(
                json.dumps(
                    {
                        "url": doc.url,
                        "title": doc.title,
                        "language": doc.language.value,
                        "fetched_at": doc.fetched_at.isoformat(),
                        "sections": [
                            {"heading_path": s.heading_path, "text": s.text} for s in doc.sections
                        ],
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
    indexed = svc.indexer.index_many(report.documents)
    typer.echo(
        f"pages ok: {len(report.documents)}, failed: {len(report.failures)}, "
        f"chunks indexed: {indexed}"
    )


@app.command()
def ask(question: str) -> None:
    """Ask one question and print the grounded answer or the refusal."""
    svc = _services()
    result = svc.pipeline.ask(question)
    if isinstance(result, Refusal):
        typer.echo(f"REFUSED ({result.reason}, top score {result.top_score:.2f}). Where to ask:")
        for place in result.where_to_ask:
            typer.echo(f"  - {place}")
        return
    for sentence in result.sentences:
        marks = "".join(f"[{c}]" for c in sentence.citations)
        typer.echo(f"{sentence.text} {marks}")
    typer.echo("")
    for number, chunk in enumerate(result.sources, start=1):
        typer.echo(f"[{number}] {chunk.document_url}  ({' > '.join(chunk.heading_path)})")


@app.command()
def evaluate(
    cases_path: Annotated[Path, typer.Option("--cases")] = Path("evals/cases.yaml"),
    k: int = 5,
) -> None:
    """Run the retrieval evaluation and print a Markdown row for docs/experiments.md."""
    svc = _services()
    data = yaml.safe_load(cases_path.read_text(encoding="utf-8")) or []
    cases = [
        EvalCase(
            case_id=str(c["id"]),
            category=str(c["category"]),
            question=str(c["question"]),
            gold_url=c.get("gold_url"),
            expected=str(c.get("expected", "")),
        )
        for c in data
    ]
    report = evaluate_retrieval(svc.pipeline, cases, k=k)
    label = f"{svc.settings.embedder}+{svc.settings.reranker}"
    typer.echo("| run | answerable | lexical R@k / MRR | vector | fused | reranked | refusal acc |")
    typer.echo(report.as_markdown_row(label))
    if report.misses:
        typer.echo("")
        typer.echo("misses (case, stage):")
        for case_id, stage in report.misses:
            typer.echo(f"  {case_id}: {stage}")
    typer.echo("")
    typer.echo("refusal threshold sweep over the top reranked score (ADR-0007):")
    typer.echo(report.as_markdown_sweep())
    best = recommend_threshold(report.sweep())
    if best is not None:
        typer.echo(
            f"recommended threshold: {best.threshold:.2f} "
            f"(keeps {best.kept_answerable:.2f} of answerable, "
            f"refuses {best.refused_unanswerable:.2f} of unanswerable; "
            f"configured: {svc.settings.refusal_threshold:.2f})"
        )


@app.command()
def checklist(
    language: Language = Language.EN,
    fact: Annotated[
        list[str] | None, typer.Option("--fact", help="key=value, dates as YYYY-MM-DD")
    ] = None,
) -> None:
    """Build a personal checklist, e.g. --fact citizenship=non_eu --fact move_in_date=2027-03-01."""
    svc = _services()
    facts: dict[str, FactValue] = {}
    for item in fact or []:
        key, _, raw = item.partition("=")
        facts[key] = coerce_fact(raw)
    for step in build_checklist(svc.rules, facts, language):
        due = step.due.isoformat() if step.due else "no deadline"
        typer.echo(f"{due:12}  {step.title}  <{step.source_url}>")


@app.command()
def serve(host: str = "127.0.0.1", port: int = 8000) -> None:
    """Run the API and the demo page."""
    import uvicorn  # noqa: PLC0415 - server only needed here

    uvicorn.run("navigator.entrypoints.api:app", host=host, port=port, reload=False)
