from build_db import display_name


def test_display_name_drops_the_disambiguation_suffix():
    assert display_name("이상규 (1965년)") == "이상규"
    assert display_name("이수진 (법조인 출신 정치인)") == "이수진"
    assert display_name("도종환") == "도종환"
