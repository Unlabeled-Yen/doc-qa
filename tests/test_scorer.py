from eval.run_eval import has, plain


def test_numbers_must_not_touch_other_digits():
    assert has("8小時", plain("時限為 8 小時"))
    assert not has("8小時", plain("時限為 168 小時"))
    assert not has("5%", plain("扣 15%"))
    assert has("2200", plain("上限 2,200 元"))
