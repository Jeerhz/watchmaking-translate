"""Where nautism sources live: ``data/nautic/<source>/`` (same files as ``data/interim/``)."""

from pathlib import Path

from trad_gmt.io import DATA, SourceOutput, read_jsonl, write_jsonl
from trad_gmt.schemas import ParallelSegment, SourceInfo, TermEntry

NAUTIC = DATA / "nautic"


def save(out: SourceOutput) -> Path:
    path = NAUTIC / out.info.name
    out.info.n_terms = write_jsonl(path / "terms.jsonl", out.terms)
    out.info.n_segments = write_jsonl(path / "segments.jsonl", out.segments)
    (path / "source.json").write_text(out.info.model_dump_json(indent=2), encoding="utf-8")
    return path


def load(name: str) -> SourceOutput:
    path = NAUTIC / name
    info = SourceInfo.model_validate_json((path / "source.json").read_text(encoding="utf-8"))
    return SourceOutput(
        info=info,
        terms=read_jsonl(path / "terms.jsonl", TermEntry),
        segments=read_jsonl(path / "segments.jsonl", ParallelSegment),
    )


def available() -> list[str]:
    return sorted(p.parent.name for p in NAUTIC.glob("*/source.json"))
