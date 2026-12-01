from eval.evaluate import mrr, recall_at_k


def test_recall_at_k_counts_hits_within_k():
    ranks = [1, 2, 3, 4, 10]

    assert recall_at_k(ranks, 1) == 1 / 5
    assert recall_at_k(ranks, 3) == 3 / 5
    assert recall_at_k(ranks, 5) == 4 / 5


def test_recall_at_k_all_and_none():
    assert recall_at_k([1, 1, 1], 1) == 1.0
    assert recall_at_k([9, 8, 7], 3) == 0.0


def test_recall_at_k_empty():
    assert recall_at_k([], 1) == 0.0


def test_mrr_values():
    assert mrr([1, 2, 4]) == (1 + 1 / 2 + 1 / 4) / 3
    assert mrr([1]) == 1.0
    assert mrr([2]) == 0.5


def test_mrr_empty():
    assert mrr([]) == 0.0
