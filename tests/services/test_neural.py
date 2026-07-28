"""The optional torch recommender.

The point of these tests is that the *module* is importable and the app
degrades gracefully whether or not torch is installed; the training tests
themselves skip when it is not.
"""

from __future__ import annotations

import pytest

from smartlms import SmartLMS
from smartlms.domain.clock import FixedClock
from smartlms.services.recommendations import torch_available
from smartlms.services.recommendations.neural import (
    TORCH_AVAILABLE,
    TorchEmbeddingRecommender,
    TorchNotInstalledError,
    build_from_history,
)

requires_torch = pytest.mark.skipif(not TORCH_AVAILABLE, reason="torch is not installed")


def test_module_imports_without_torch() -> None:
    """Importing must never fail: a missing extra is a feature flag."""
    assert isinstance(TORCH_AVAILABLE, bool)
    assert torch_available() is TORCH_AVAILABLE


def test_app_degrades_gracefully(library: SmartLMS) -> None:
    enabled = library.enable_neural_recommendations()
    assert enabled is TORCH_AVAILABLE
    # Either way the heuristic strategies still work.
    assert library.recommendations.recommend_for("member1") is not None


@pytest.mark.skipif(TORCH_AVAILABLE, reason="only meaningful without torch")
def test_construction_without_torch_raises_a_clear_error() -> None:
    with pytest.raises(TorchNotInstalledError, match=r"pip install"):
        TorchEmbeddingRecommender(["member1"], ["B001", "B002"])
    assert build_from_history([("member1", "B001")], ["member1"], ["B001", "B002"]) is None


@requires_torch
@pytest.mark.torch
def test_training_reduces_loss_and_recommends(library: SmartLMS, clock: FixedClock) -> None:
    for member, book in (("member1", "B001"), ("member1", "B002"), ("member2", "B002")):
        library.inventory.issue_book(book, member)
        clock.advance(days=1)
        library.inventory.return_book(book, member)

    interactions = [
        (txn.member_id, txn.book_id) for txn in library.uow.transactions.list_by_type("Issue")
    ]
    members = [u.id for u in library.uow.users.list_by_role("Member")]
    books = [b.id for b in library.inventory.list_books()]

    model = TorchEmbeddingRecommender(members, books, embedding_dim=8)
    first = model.fit(interactions, epochs=1)
    last = model.fit(interactions, epochs=40)
    assert last < first  # it actually learns something

    member = library.auth.get_user("member1")
    picks = model.recommend(member, library.inventory.list_books(), limit=2)
    assert all(book.id not in member.borrow_history for book in picks)


@requires_torch
@pytest.mark.torch
def test_weights_round_trip(tmp_path, library: SmartLMS) -> None:
    model = TorchEmbeddingRecommender(["member1"], ["B001", "B002"], embedding_dim=4)
    model.fit([("member1", "B001")], epochs=5)
    path = model.save(tmp_path / "model.pt")
    reloaded = TorchEmbeddingRecommender.load(path)
    assert reloaded.embedding_dim == 4
    assert (
        reloaded.recommend(library.auth.get_user("member1"), library.inventory.list_books())
        is not None
    )


@requires_torch
@pytest.mark.torch
def test_untrained_model_recommends_nothing(library: SmartLMS) -> None:
    model = TorchEmbeddingRecommender(["member1"], ["B001"], embedding_dim=4)
    assert model.recommend(library.auth.get_user("member1"), library.inventory.list_books()) == []
