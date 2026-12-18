"""Publish the built dataset to the Hugging Face Hub."""

from pathlib import Path

from huggingface_hub import HfApi
from pydantic import BaseModel

from trad_gmt.build import BuildReport
from trad_gmt.io import PROCESSED

DEFAULT_REPO = "AdleBenSalem/watchmaking-fr-en-de"

CONFIGS: dict[str, str] = {
    "terms": "Concept-aligned terminology (fr/en/de) with definitions",
    "segments": "Multiparallel fr/en/de segments (en or de may be null)",
    "fr-en": "French → English pairs derived from segments",
    "fr-de": "French → German pairs derived from segments",
}


class Card(BaseModel):
    """What differs between the subjects' dataset cards."""

    pretty_name: str
    tags: list[str]
    intro: str
    about: str
    commit: str


WATCH_CARD = Card(
    pretty_name="Watchmaking FR/EN/DE multiparallel corpus",
    tags=["watchmaking", "horology", "terminology", "multiparallel"],
    intro="""Domain data for a French → English / German machine-translation system specialised
in watchmaking (haute horlogerie), built with the `trad-gmt` toolkit
(`uv run trad-gmt collect && uv run trad-gmt build && uv run trad-gmt push`).""",
    about="""\
`segments` rows carry `granularity` (`sentence`, `paragraph`, `document`) and `alignment`
(`native` = aligned unit in the source, `count` = sentence-aligned inside aligned blocks
because all languages had the same number of sentences, `embedding` = LaBSE aligner, with
`score_en` / `score_de` similarities). `tags` carry source metadata: for `worldtempus`
(GMT Publishing's own site, the reference style) `type:maison-*` = editorial articles,
`type:CP-*` = press releases, plus `category:`, `folder:` (e.g. `folder:GMT Magazine`),
`brands:`, `editor:`, `date:`; for `rolex` the site `section:`. Splits are made by document
(`doc_id`) so no entry leaks between train / validation / test.""",
    commit="Update watchmaking multiparallel dataset",
)


class PushConfig(BaseModel):
    repo_id: str = DEFAULT_REPO
    private: bool = True
    data_dir: Path = PROCESSED
    card: Card = WATCH_CARD


def dataset_card(report: BuildReport, data_dir: Path, card: Card = WATCH_CARD) -> str:
    yaml_configs: list[str] = []
    for name in CONFIGS:
        files = sorted((data_dir / name).glob("*.parquet"))
        if not files:
            continue
        yaml_configs.append(f"- config_name: {name}\n  data_files:")
        yaml_configs.extend(f"  - split: {f.stem}\n    path: {name}/{f.name}" for f in files)
    sources = "\n".join(
        f"| `{s.name}` | {f'[{s.title}]({s.url})' if s.url else s.title} "
        f"| {report.by_source.get(s.name, {}).get('terms', 0)} "
        f"| {report.by_source.get(s.name, {}).get('segments', 0)} | {s.license} |"
        for s in report.sources
    )
    sizes = "\n".join(f"| {k} | {v} |" for k, v in {**report.n_segments, **report.n_pairs}.items())
    configs = "\n".join(f"- **{k}** — {v}" for k, v in CONFIGS.items())
    tags = "\n".join(f"- {t}" for t in card.tags)
    heading = card.pretty_name.replace("FR/EN/DE", "FR / EN / DE")
    return f"""---
language:
- fr
- en
- de
task_categories:
- translation
tags:
{tags}
pretty_name: {card.pretty_name}
configs:
{chr(10).join(yaml_configs)}
---

# {heading}

{card.intro}

## Configs

{configs}

{card.about}

## Sources

| id | source | terms | segments | licence / terms |
|---|---|---|---|---|
{sources}

**Terms {report.n_terms}**

| split | rows |
|---|---|
{sizes}

Dropped by filters: `{report.dropped}`

## Licence

The texts belong to their respective owners (see table). This dataset is kept private and
is intended for research / internal model development only; do not redistribute.
"""


def push(cfg: PushConfig) -> str:
    report = BuildReport.model_validate_json((cfg.data_dir / "report.json").read_text())
    (cfg.data_dir / "README.md").write_text(
        dataset_card(report, cfg.data_dir, cfg.card), encoding="utf-8"
    )
    api = HfApi()
    api.create_repo(cfg.repo_id, repo_type="dataset", private=cfg.private, exist_ok=True)
    api.upload_folder(
        repo_id=cfg.repo_id,
        repo_type="dataset",
        folder_path=str(cfg.data_dir),
        commit_message=cfg.card.commit,
        delete_patterns=["*.parquet"],
    )
    return f"https://huggingface.co/datasets/{cfg.repo_id}"


WEB_BUNDLE_PATH = "webapp/bundle.json.gz"


def push_web_bundle(bundle: Path, repo_id: str = DEFAULT_REPO) -> str:
    """Upload a web-desk bundle next to the dataset; Vercel builds download it with HF_TOKEN.
    The watchmaking bundle goes to ``webapp/bundle.json.gz``, others under their own name."""
    path = WEB_BUNDLE_PATH if bundle.name == "bundle.json.gz" else f"webapp/{bundle.name}"
    HfApi().upload_file(
        path_or_fileobj=str(bundle),
        path_in_repo=path,
        repo_id=repo_id,
        repo_type="dataset",
        commit_message="Update web desk bundle",
    )
    return f"https://huggingface.co/datasets/{repo_id}/blob/main/{path}"
