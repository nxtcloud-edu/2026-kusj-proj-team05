from build_db import display_name


def test_display_name_keeps_the_label_suffix():
    assert display_name("이상규 (1965년)", "이상규 (정치인)") == "이상규 (1965년)"
    assert display_name("김근태 (군인)") == "김근태 (군인)"


def test_display_name_takes_the_article_name():
    assert display_name("김똥", "김민석 (정치인)") == "김민석"
    assert display_name("리아", "김재원 (1975년)") == "김재원"
    assert display_name("도종환", "도종환") == "도종환"
