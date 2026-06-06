from app.domains.normalizers import normalize_procurement_scope, normalize_topic_category, normalize_topic_duration


def test_topic_normalizers_keep_legacy_guards():
    assert normalize_topic_category("随便填") == "提案"
    assert normalize_procurement_scope("前道设备") == "TPE"
    assert normalize_procurement_scope("unknown") == "IDP"
    assert normalize_topic_duration("") == 15
    assert normalize_topic_duration("3") == 5
    assert normalize_topic_duration("500") == 180
