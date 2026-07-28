"""Optional neural recommender — learned embeddings over borrowing history.

Install with ``pip install -e ".[ml]"``. Without torch this module still
imports: ``TORCH_AVAILABLE`` is False, the class refuses to construct, and the
engine keeps using the heuristic strategies. A missing optional dependency is
a feature flag, never a crash.

The class inherits from **both** ``RecommendationStrategy`` (our ABC) and
``nn.Module`` (PyTorch's base). That is the canonical real-world example of
cooperative ``super().__init__()``: ``nn.Module.__init__`` must run or the
module has no parameter registry, and one ``super().__init__()`` call reaches
it through the MRO.

Honest scope: on a catalogue of tens of books and a handful of loans, learned
embeddings are noise, not magic — this exists to demonstrate the PyTorch
lecture (embeddings, forward pass, loss, ``backward()``, ``zero_grad()``,
``optimizer.step()``, device handling) on the project's own data. The
heuristic strategies remain the default.
"""

from __future__ import annotations

import logging
import random
from pathlib import Path
from typing import Any

from smartlms.domain.book import Book
from smartlms.domain.user import Member
from smartlms.services.recommendations.base import RecommendationStrategy

logger = logging.getLogger(__name__)

try:  # pragma: no cover - exercised only when the extra is installed
    import torch
    from torch import nn

    TORCH_AVAILABLE = True
    _Base: Any = nn.Module
except ImportError:  # pragma: no cover - the common case in CI
    torch = None
    nn = None
    TORCH_AVAILABLE = False
    _Base = object


class TorchNotInstalledError(RuntimeError):
    """Raised when the neural strategy is used without the ``[ml]`` extra."""

    def __init__(self) -> None:
        super().__init__(
            "PyTorch is not installed. Install the optional extra: pip install -e '.[ml]'"
        )


class TorchEmbeddingRecommender(RecommendationStrategy, _Base):  # type: ignore[misc]
    """Matrix-factorisation recommender over (member, book) interactions.

    Members and books each get a learned vector; a high dot product means
    "this member tends to borrow this kind of book". Recommendations are the
    unread books whose vectors sit closest to the member's.
    """

    key = "neural"
    label = "Learned (PyTorch)"
    explanation = "Similar to books you have borrowed, learned from history"

    def __init__(
        self,
        member_ids: list[str],
        book_ids: list[str],
        embedding_dim: int = 16,
        seed: int = 7,
    ) -> None:
        if not TORCH_AVAILABLE:
            raise TorchNotInstalledError()
        # ONE super() call initialises RecommendationStrategy *and*
        # nn.Module (which sets up _parameters, _modules and friends).
        # Skipping it is the classic PyTorch bug: parameters never register
        # and the optimizer silently trains nothing.
        super().__init__()
        torch.manual_seed(seed)
        self._member_index = {member_id: i for i, member_id in enumerate(member_ids)}
        self._book_index = {book_id: i for i, book_id in enumerate(book_ids)}
        self._books = list(book_ids)
        self.embedding_dim = embedding_dim
        self.member_embedding = nn.Embedding(max(len(member_ids), 1), embedding_dim)
        self.book_embedding = nn.Embedding(max(len(book_ids), 1), embedding_dim)
        nn.init.normal_(self.member_embedding.weight, std=0.1)
        nn.init.normal_(self.book_embedding.weight, std=0.1)
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.to(self.device)
        self._trained = False

    # --- torch plumbing -----------------------------------------------------------------
    def forward(self, members: Any, books: Any) -> Any:
        """Score member/book pairs: the dot product of their embeddings."""
        member_vectors = self.member_embedding(members)
        book_vectors = self.book_embedding(books)
        return (member_vectors * book_vectors).sum(dim=1)

    def fit(
        self,
        interactions: list[tuple[str, str]],
        epochs: int = 60,
        learning_rate: float = 0.05,
        negatives_per_positive: int = 2,
    ) -> float:
        """Train on ``(member_id, book_id)`` pairs; returns the final loss.

        Implicit feedback: observed loans are positives, random unborrowed
        books are sampled as negatives.
        """
        pairs = [
            (self._member_index[m], self._book_index[b])
            for m, b in interactions
            if m in self._member_index and b in self._book_index
        ]
        if not pairs or len(self._books) < 2:
            logger.info("Not enough history to train the neural recommender")
            return 0.0

        rng = random.Random(7)  # noqa: S311 - sampling negatives, not crypto
        seen = set(pairs)
        optimizer = torch.optim.Adam(self.parameters(), lr=learning_rate)
        loss_function = nn.BCEWithLogitsLoss()
        self.train()

        loss_value = 0.0
        for _ in range(epochs):
            members: list[int] = []
            items: list[int] = []
            labels: list[float] = []
            for member_idx, book_idx in pairs:
                members.append(member_idx)
                items.append(book_idx)
                labels.append(1.0)
                for _ in range(negatives_per_positive):
                    negative = rng.randrange(len(self._books))
                    if (member_idx, negative) in seen:
                        continue
                    members.append(member_idx)
                    items.append(negative)
                    labels.append(0.0)

            member_tensor = torch.tensor(members, dtype=torch.long, device=self.device)
            item_tensor = torch.tensor(items, dtype=torch.long, device=self.device)
            label_tensor = torch.tensor(labels, dtype=torch.float, device=self.device)

            # Gradients accumulate by default in PyTorch: without zero_grad()
            # every step would add this batch's gradients to the previous
            # batch's, and the model would train on a growing sum of history.
            optimizer.zero_grad()
            scores = self(member_tensor, item_tensor)  # forward pass
            loss = loss_function(scores, label_tensor)
            loss.backward()  # backward pass: fills .grad on every parameter
            optimizer.step()  # apply the update
            loss_value = float(loss.item())

        self.eval()
        self._trained = True
        logger.info(
            "Trained neural recommender on %d interactions (loss %.4f)", len(pairs), loss_value
        )
        return loss_value

    # --- the strategy contract -------------------------------------------------------
    def recommend(self, member: Member, books: list[Book], limit: int = 5) -> list[Book]:
        """Recommend by cosine similarity in the learned embedding space."""
        candidates = self._candidates(member, books)
        if not self._trained or member.id not in self._member_index or not candidates:
            return []
        with torch.no_grad():
            member_index = torch.tensor(
                [self._member_index[member.id]], dtype=torch.long, device=self.device
            )
            member_vector = self.member_embedding(member_index)
            book_positions = [
                (book, self._book_index[book.id])
                for book in candidates
                if book.id in self._book_index
            ]
            if not book_positions:
                return []
            index_tensor = torch.tensor(
                [pos for _, pos in book_positions], dtype=torch.long, device=self.device
            )
            book_vectors = self.book_embedding(index_tensor)
            similarity = torch.nn.functional.cosine_similarity(member_vector, book_vectors)
            # .cpu() before .numpy(): a CUDA tensor cannot be converted directly.
            scores = similarity.cpu().numpy()
        ranked = sorted(
            zip([b for b, _ in book_positions], scores, strict=True),
            key=lambda pair: float(pair[1]),
            reverse=True,
        )
        return [book for book, _ in ranked[:limit]]

    # --- persistence -------------------------------------------------------------------
    def save(self, path: str | Path) -> Path:
        """Save weights and the id-to-index maps."""
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        torch.save(
            {
                "state_dict": self.state_dict(),
                "member_index": self._member_index,
                "book_index": self._book_index,
                "embedding_dim": self.embedding_dim,
                "trained": self._trained,
            },
            target,
        )
        return target

    @classmethod
    def load(cls, path: str | Path) -> TorchEmbeddingRecommender:
        """Rebuild a saved recommender."""
        if not TORCH_AVAILABLE:
            raise TorchNotInstalledError()
        blob = torch.load(Path(path), map_location="cpu", weights_only=False)
        model = cls(
            member_ids=list(blob["member_index"]),
            book_ids=list(blob["book_index"]),
            embedding_dim=int(blob["embedding_dim"]),
        )
        model.load_state_dict(blob["state_dict"])
        model._trained = bool(blob.get("trained", True))
        model.eval()
        return model


def build_from_history(
    interactions: list[tuple[str, str]],
    member_ids: list[str],
    book_ids: list[str],
    epochs: int = 60,
) -> TorchEmbeddingRecommender | None:
    """Train a recommender, or return ``None`` when torch is unavailable.

    This is the graceful-degradation seam: callers check for ``None`` and fall
    back to the heuristic strategies.
    """
    if not TORCH_AVAILABLE:
        logger.info("torch not installed - neural recommendations disabled")
        return None
    model = TorchEmbeddingRecommender(member_ids, book_ids)
    model.fit(interactions, epochs=epochs)
    return model
