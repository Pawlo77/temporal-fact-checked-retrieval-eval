"""Dataset-agnostic view of a dated fact-check retrieval corpus.

Every loader (synthetic, MultiClaim v1/v2, SemEval, a second dated dataset)
produces one :class:`DatedCorpus`; the protocol module reads only this shape, so
a new corpus is added by writing a loader, never by changing the protocols.
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass

from .domain import FactCheck, GoldPair, Post


@dataclass(frozen=True, slots=True)
class DatedCorpus:
    """Posts, fact-checks and gold pairs, keyed by id."""

    posts: Mapping[str, Post]
    fact_checks: Mapping[str, FactCheck]
    pairs: tuple[GoldPair, ...]

    def language_slice(
        self, language: str, fact_check_languages: Collection[str] | None = None
    ) -> "DatedCorpus":
        """Keep the posts of ``language``, its fact-checks and the pairs between them.

        ``fact_check_languages`` widens the fact-checks kept, as in the cross-lingual
        causal pool (Polish posts, Polish and English fact-checks).
        """
        fc_languages = (
            {language} if fact_check_languages is None else fact_check_languages
        )
        posts = {k: p for k, p in self.posts.items() if p.language == language}
        fcs = {k: f for k, f in self.fact_checks.items() if f.language in fc_languages}
        pairs = tuple(
            p for p in self.pairs if p.post_id in posts and p.fact_check_id in fcs
        )
        return DatedCorpus(posts=posts, fact_checks=fcs, pairs=pairs)
