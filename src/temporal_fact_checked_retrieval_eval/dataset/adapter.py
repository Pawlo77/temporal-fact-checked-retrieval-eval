"""Dataset-agnostic view of a dated fact-check retrieval corpus.

Every loader (synthetic, MultiClaim v1/v2, SemEval, a second dated dataset)
produces one :class:`DatedCorpus`; the protocol module reads only this shape, so
a new corpus is added by writing a loader, never by changing the protocols.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from .domain import FactCheck, GoldPair, Post


@dataclass(frozen=True, slots=True)
class DatedCorpus:
    """Posts, fact-checks and gold pairs, keyed by id."""

    posts: Mapping[str, Post]
    fact_checks: Mapping[str, FactCheck]
    pairs: tuple[GoldPair, ...]

    def language_slice(self, language: str) -> "DatedCorpus":
        """Keep the items of ``language`` and the pairs between them."""
        posts = {k: p for k, p in self.posts.items() if p.language == language}
        fcs = {k: f for k, f in self.fact_checks.items() if f.language == language}
        pairs = tuple(
            p for p in self.pairs if p.post_id in posts and p.fact_check_id in fcs
        )
        return DatedCorpus(posts=posts, fact_checks=fcs, pairs=pairs)
