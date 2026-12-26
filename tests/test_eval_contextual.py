from scripts.eval_contextual import compare, needed_rank, sign_test


def test_needed_rank():
    ids = ["a", "b", "c"]
    assert needed_rank("tek", ["c", "b"], ids) == 2  # biri yeter
    assert needed_rank("cok", ["a", "c"], ids) == 3  # hepsi gerekir
    assert needed_rank("cok", ["a", "yok"], ids) == float("inf")
    assert needed_rank("deneme", ["yok", "a"], ids) == 1


def test_sign_test():
    assert sign_test(0, 0) == 1
    assert sign_test(3, 3) == 1
    assert abs(sign_test(6, 0) - 2 / 64) < 1e-12


def test_compare_is_paired():
    c = compare([1, 9, 9, 2], [1, 2, 3, float("inf")], k=5, samples=200)
    assert (c["baglamsiz"], c["baglamli"], c["kazanilan"], c["kaybedilen"]) == (50, 75, 2, 1)
