from cogniverse.training.bttr_batching import (
    epoch_order,
    plan_batches,
    shuffled_plan,
    stratified_subset,
)


def test_plan_covers_every_sample_once():
    dims = [(100, 400), (97, 412), (481, 200), (50, 50), (300, 300), (120, 90)]
    plan = plan_batches(dims, max_batch_size=2, max_padded_pixels=500_000)
    assert plan.coverage(len(dims))
    assert all(len(batch) <= 2 for batch in plan.batches)
    assert plan.sample_count == len(dims)


def test_padded_budget_bounds_tensor_area():
    dims = [(500, 500), (500, 500), (100, 100)]
    plan = plan_batches(dims, max_batch_size=8, max_padded_pixels=600_000)
    assert all(area <= 600_000 for area in plan.padded_pixels)
    assert plan.coverage(len(dims))


def test_oversized_image_kept_as_singleton_and_listed():
    dims = [(100, 100), (1280, 258), (120, 120)]
    plan = plan_batches(dims, max_batch_size=4, max_padded_pixels=100_000)
    assert plan.coverage(len(dims))
    singleton = next(batch for batch in plan.batches if 1 in batch)
    assert singleton == [1]
    assert plan.oversized == [1]


def test_epoch_order_is_deterministic_and_changes():
    dims = [(i % 7 * 30 + 40, i % 5 * 40 + 40) for i in range(40)]
    first = epoch_order(dims, seed=42, epoch=0)
    assert first == epoch_order(dims, seed=42, epoch=0)
    assert first != epoch_order(dims, seed=42, epoch=1)
    assert sorted(first) == list(range(40))


def test_shuffled_plan_covers_all_samples_each_epoch():
    dims = [(i % 7 * 30 + 40, i % 5 * 40 + 40) for i in range(60)]
    for epoch in range(3):
        plan = shuffled_plan(
            dims, seed=42, epoch=epoch, max_batch_size=6, max_padded_pixels=400_000
        )
        assert plan.coverage(len(dims))


def test_stratified_subset_is_deterministic_and_in_range():
    counts = list(range(1, 101))
    first = stratified_subset(counts, 12, seed=42)
    assert first == stratified_subset(counts, 12, seed=42)
    assert len(first) == 12
    assert len(set(first)) == 12
    assert all(0 <= index < 100 for index in first)


def test_stratified_subset_include_extra_and_shortfall():
    counts = [1, 2, 3, 4]
    selected = stratified_subset(counts, 4, seed=7, extra=[0])
    assert selected == [0, 1, 2, 3]
    selected = stratified_subset(counts, 1, seed=7, extra=[3])
    assert 3 in selected
    assert len(selected) == 2
