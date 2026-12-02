from modules.alerts import is_significant_alert


def test_significant_alert_filter_includes_warnings_and_extreme_severity():
    assert is_significant_alert(
        {"title": "Flood Warning", "severity": "Moderate"}
    )
    assert is_significant_alert(
        {"title": "Weather Alert", "severity": "Extreme"}
    )
    assert not is_significant_alert(
        {"title": "Rain", "severity": "Minor"}
    )
