"""Command line entry point: ``uv run trad-gmt --help``."""

import json
import logging
import sys
from collections.abc import Callable
from pathlib import Path

import typer

from trad_gmt.build import BuildConfig
from trad_gmt.build import build as build_dataset
from trad_gmt.hub import DEFAULT_REPO, PushConfig
from trad_gmt.hub import push as push_dataset
from trad_gmt.io import SourceOutput
from trad_gmt.sources import (
    berner,
    brands,
    epo,
    fhh,
    gmt_magazine,
    patek,
    rolex,
    wikidata,
    worldtempus,
)

app = typer.Typer(no_args_is_help=True, help="GMT watchmaking FR→EN/DE translation toolkit.")

COLLECTORS: dict[str, Callable[[], SourceOutput]] = {
    berner.NAME: berner.collect,
    fhh.NAME: fhh.collect,
    epo.NAME: epo.collect,
    brands.NAME: brands.collect,
    patek.NAME: patek.collect,
    wikidata.NAME: wikidata.collect,
    worldtempus.NAME: worldtempus.collect,
    rolex.NAME: rolex.collect,
    gmt_magazine.NAME: gmt_magazine.collect,
}


@app.callback()
def _setup(verbose: bool = False) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    for noisy in ("httpx", "httpx2", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


@app.command()
def collect(
    sources: list[str] = typer.Argument(None, help="Sources to collect (default: all)"),
) -> None:
    """Crawl/parse sources into data/interim/<source>/."""
    for name in sources or list(COLLECTORS):
        if name not in COLLECTORS:
            raise typer.BadParameter(f"unknown source {name!r}; choose from {list(COLLECTORS)}")
        out = COLLECTORS[name]()
        path = out.save()
        typer.echo(f"{name}: {out.info.n_terms} terms, {out.info.n_segments} segments → {path}")


@app.command()
def build(
    sources: list[str] = typer.Argument(None, help="Sources to include (default: all)"),
) -> None:
    """Merge collected sources into data/processed/ (Parquet configs + report.json)."""
    report = build_dataset(BuildConfig(sources=sources or None))
    typer.echo(report.model_dump_json(indent=2, exclude={"sources"}))


@app.command()
def push(
    repo_id: str = DEFAULT_REPO,
    public: bool = typer.Option(False, help="Make the dataset public (default private)"),
) -> None:
    """Upload data/processed/ to the Hugging Face Hub (needs `hf auth login`)."""
    url = push_dataset(PushConfig(repo_id=repo_id, private=not public))
    typer.echo(f"pushed → {url}")


@app.command()
def index(rebuild: bool = typer.Option(True, help="Rebuild even if data/index exists")) -> None:
    """Build the glossary + translation-memory indexes (data/index/resources.pkl)."""
    from trad_gmt.mt.resources import load_resources

    res = load_resources(rebuild=rebuild)
    sizes = {
        f"{lang}/{name}": len(pool.examples)
        for lang, mem in res.memories.items()
        for name, pool in mem.pools.items()
    }
    typer.echo(f"glossary keys: {len(res.glossary)}; memory: {sizes}")


@app.command()
def translate(
    source: Path = typer.Argument(None, help="French text file (default: stdin)"),
    to: str = typer.Option("en", "--to", help="Target language: en or de"),
    effort: str = typer.Option("xhigh", help="Claude effort: low|medium|high|xhigh|max"),
    model: str = typer.Option("claude-opus-5-5", help="Claude model id"),
    review: bool = typer.Option(True, help="Run the editor review pass"),
    swiss: bool = typer.Option(
        True, help="German: Swiss orthography as GMT prints it (ss, «»); --no-swiss for Germany"
    ),
    details: Path = typer.Option(None, help="Write glossary/examples/changes JSON here"),
) -> None:
    """Translate French watchmaking copy into English or German in GMT house style."""
    from trad_gmt.mt.translator import TranslateConfig, Translator

    text = source.read_text(encoding="utf-8") if source else sys.stdin.read()
    cfg = TranslateConfig(model=model, effort=effort, review=review, swiss_german=swiss)
    translator = Translator(config=cfg)
    result = translator.translate(
        text, to, on_chunk=lambda i, n, r: typer.echo(f"chunk {i + 1}/{n} done", err=True)
    )
    if details:
        details.write_text(result.model_dump_json(indent=2), encoding="utf-8")
    typer.echo(result.translation)


@app.command()
def evaluate(
    to: str = typer.Option("en", "--to"),
    n_docs: int = typer.Option(10, help="Held-out documents to translate"),
    effort: str = typer.Option("xhigh"),
    out: Path = typer.Option(Path("data/eval/report.json")),
) -> None:
    """Translate held-out test documents; report chrF (draft vs reviewed) and term adherence."""
    from trad_gmt.mt.evaluate import EvalConfig
    from trad_gmt.mt.evaluate import evaluate as run_eval
    from trad_gmt.mt.translator import TranslateConfig, Translator

    translator = Translator(config=TranslateConfig(effort=effort))
    summary = run_eval(translator, EvalConfig(target=to, n_docs=n_docs, out=out))
    typer.echo(summary)


@app.command("retrieval-eval")
def retrieval_eval_cmd(
    model: str = typer.Option("intfloat/multilingual-e5-small", help="Sentence embedder"),
    n_queries: int = typer.Option(600, help="Held-out sentences per pool"),
) -> None:
    """Compare BM25, dense and hybrid example retrieval on held-out sentences (no API call)."""
    from trad_gmt.mt.retrieval_eval import RetrievalEvalConfig, run

    for report in run(RetrievalEvalConfig(model_name=model, n_queries=n_queries)):
        typer.echo(f"\n{report['pool']} (memory {report['memory_size']:,}, k={report['k']})")
        for row in report["results"]:
            typer.echo(
                f"  {row['method']:>11}: tgt_uni {row['tgt_uni']:.3f}  tgt_bi {row['tgt_bi']:.3f}"
                f"  terms {row['terms']:.3f}  src_bi {row['src_bi']:.3f}"
            )


@app.command("export-web")
def export_web_cmd(
    app_bundle: bool = typer.Option(
        False, "--app", help="Write webapp/data/bundle.json.gz for the Vercel app instead"
    ),
    push_bundle: bool = typer.Option(
        False, "--push", help="With --app: upload the bundle to the private Hub dataset"
    ),
) -> None:
    """Write the glossary, memory sample and prompts for the browser demo or the Vercel app."""
    from trad_gmt.mt.export import APP_EXPORT, export_web
    from trad_gmt.mt.resources import load_resources

    out = export_web(load_resources(), APP_EXPORT if app_bundle else None)
    typer.echo(out)
    if push_bundle:
        if not app_bundle:
            raise typer.BadParameter("--push needs --app")
        from trad_gmt.hub import push_web_bundle

        typer.echo(push_web_bundle(out))


@app.command("style-stats")
def style_stats_cmd() -> None:
    """Re-measure the English house-style conventions on GMT's own translations."""
    from trad_gmt.mt.resources import ResourceConfig, is_house_style, load_segments
    from trad_gmt.mt.style import style_stats

    seg = load_segments(ResourceConfig())
    gmt = seg[(seg.source == "worldtempus") & seg.tags.map(lambda t: is_house_style(list(t)))]
    for label, n in style_stats(gmt.en.dropna()).items():
        typer.echo(f"{label:>22}: {n}")


nautic_app = typer.Typer(no_args_is_help=True, help="Nautism (Skippers magazine) data and bundle.")
app.add_typer(nautic_app, name="nautic")


def _nautic_collectors() -> dict[str, Callable[[], SourceOutput]]:
    from trad_gmt.nautic import builders, casebook, eulaw, fedlex, skippers, web, wikidata

    return {m.NAME: m.collect for m in (skippers, wikidata, fedlex, eulaw, casebook, builders, web)}


@nautic_app.command("collect")
def nautic_collect(
    sources: list[str] = typer.Argument(None, help="Sources to collect (default: all)"),
) -> None:
    """Extract / crawl nautism sources into data/nautic/<source>/."""
    from trad_gmt.nautic.store import save

    collectors = _nautic_collectors()
    for name in sources or list(collectors):
        if name not in collectors:
            raise typer.BadParameter(f"unknown source {name!r}; choose from {list(collectors)}")
        out = collectors[name]()
        path = save(out)
        typer.echo(f"{name}: {out.info.n_terms} terms, {out.info.n_segments} segments → {path}")


@nautic_app.command("web")
def nautic_web(
    action: str = typer.Argument(
        ..., help="crawl (fetch the skippers.ch archive) or pair (pair the posts on disk again)"
    ),
) -> None:
    """skippers.ch: every post in French, German and English, paired (then: collect skippersweb)."""
    from trad_gmt.nautic import web

    if action not in ("crawl", "pair"):
        raise typer.BadParameter("crawl or pair")
    typer.echo(web.crawl(refetch=action == "crawl"))


@nautic_app.command("terms")
def nautic_terms(
    action: str = typer.Argument(
        ..., help="submit (send the batch) or collect (wait, attest, save)"
    ),
) -> None:
    """Skippers usage: French → German terms from the magazine's own pairs (Claude batch)."""
    from trad_gmt.nautic import terms

    if action == "submit":
        typer.echo(terms.submit())
    elif action == "collect":
        typer.echo(terms.collect())
    else:
        raise typer.BadParameter("submit or collect")


@nautic_app.command("senses")
def nautic_senses(
    action: str = typer.Argument(..., help="submit (send the batch) or collect (wait, save)"),
) -> None:
    """Termbase audit: is an outside German equivalent unused, or was the French another sense?"""
    from trad_gmt.nautic import senses

    if action == "submit":
        typer.echo(senses.submit())
    elif action == "collect":
        typer.echo(senses.collect())
    else:
        raise typer.BadParameter("submit or collect")


@nautic_app.command("reference-terms")
def nautic_reference_terms(
    action: str = typer.Argument(
        ..., help="submit (send the batch) or collect (wait, attest, save)"
    ),
) -> None:
    """Reference usage: French → English / German terms from the reference sources' pairs."""
    from trad_gmt.nautic import reference_terms

    if action == "submit":
        typer.echo(reference_terms.submit())
    elif action == "collect":
        typer.echo(reference_terms.collect())
    else:
        raise typer.BadParameter("submit or collect")


@nautic_app.command("review")
def nautic_review(
    action: str = typer.Argument(..., help="bundle | translate | score | analyse | report"),
    name: str = typer.Option("review", help="Run name (files in data/nautic/review/)"),
    issues: list[str] = typer.Option(None, "--issue", help="Skippers issues (default: 99, 100)"),
    n: int = typer.Option(60, help="Passages"),
    url: str = typer.Option("http://localhost:3457", help="The local desk"),
    full: bool = typer.Option(False, help="Full desk systems (draft + editor), not raw drafts"),
    effort: str = typer.Option("high", help="Claude effort for the desk calls"),
) -> None:
    """Compare the desk's German with Skippers' own and list the systematic differences."""
    from trad_gmt.nautic import review

    cfg = review.ReviewConfig(
        name=name, n=n, url=url, full=full, effort=effort, **({"issues": issues} if issues else {})
    )
    if action == "bundle":
        typer.echo(review.bundle())
    elif action == "translate":
        typer.echo(review.translate(cfg))
    elif action == "score":
        typer.echo(json.dumps(review.score(cfg)))
    elif action == "analyse":
        typer.echo(review.analyse(cfg))
    elif action == "report":
        typer.echo(review.report(cfg))
    else:
        raise typer.BadParameter("bundle, translate, score, analyse or report")


@nautic_app.command("dataset")
def nautic_dataset(
    push_hub: bool = typer.Option(
        False, "--push", help="Upload to the private Hub dataset (AdleBenSalem/nautism-fr-en-de)"
    ),
) -> None:
    """Build data/nautic/processed/ like the watchmaking dataset; --push uploads it."""
    from trad_gmt.nautic.dataset import build_dataset, push_dataset

    report = build_dataset()
    typer.echo(report.model_dump_json(indent=2, exclude={"sources"}))
    if push_hub:
        typer.echo(f"pushed → {push_dataset()}")


@nautic_app.command("export")
def nautic_export(
    push_bundle: bool = typer.Option(
        False, "--push", help="Upload the bundle to the private Hub dataset"
    ),
) -> None:
    """Write webapp/data/bundle-nautic.json.gz from data/nautic/."""
    from trad_gmt.nautic.export import export

    out = export()
    typer.echo(out)
    if push_bundle:
        from trad_gmt.hub import push_web_bundle

        typer.echo(push_web_bundle(out))


if __name__ == "__main__":
    app()
