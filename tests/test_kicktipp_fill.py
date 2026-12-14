"""
Tests for src/kicktipp_fill.py -- the Tipp-Code that the Kicktipp-Helfer
bookmarklet reads, and the generated install page.

The bookmarklet's JavaScript itself is exercised in a browser against
_form_html() from test_kicktipp_submit (see tools/kicktipp_helper/); here we
pin the data contract it relies on.
"""
import config
from src import kicktipp_fill as kf
from src.kicktipp_submit import _normalize_team_token


def _ctx(home, away, h, a):
    return {"home_team": home, "away_team": away, "tip_h": h, "tip_a": a}


def test_code_roundtrip():
    code = kf.build_code([
        _ctx("Werder Bremen", "M'gladbach", 2, 1),
        _ctx("Hamburg", "Bayern Munich", 0, 2),
    ], matchday=13)
    assert code.startswith("KT1:")
    assert "'" not in code and " " not in code and "=" not in code
    data = kf.parse_code(code)
    assert data["md"] == 13
    assert len(data["teams"]) == 4
    h, a, th, ta = data["tips"][1]
    assert (th, ta) == (0, 2)
    assert "hamburger" in data["teams"][h] or "hamburg" in data["teams"][h]
    assert "bayern" in data["teams"][a]


def test_empty_contexts_give_no_code():
    assert kf.build_code([], matchday=5) == ""


def test_every_alias_lands_in_its_teams_tokens():
    # Whatever spelling Kicktipp renders, if the automatic submitter could
    # resolve it, the bookmarklet must be able to as well.
    for alias, fd in config.KICKTIPP_TEAM_ALIASES.items():
        assert _normalize_team_token(alias) in kf.team_tokens(fd), alias


def test_tokens_handle_umlauts_and_prefixes():
    assert "mönchengladbach" in kf.team_tokens("M'gladbach")
    assert "köln" in kf.team_tokens("FC Koln")


def test_install_page_is_in_sync_with_source():
    with open(kf.INSTALL_PAGE, encoding="utf-8") as f:
        assert f.read() == kf.build_install_page(), (
            "tools/kicktipp_helper/install.html is stale -- run "
            "`python -m src.kicktipp_fill --install`"
        )


def test_bookmarklet_href_is_one_line_and_ascii():
    href = kf.bookmarklet_href()
    assert href.startswith("javascript:(function")
    assert "\n" not in href
    href.encode("ascii")


def test_tippabgabe_url_carries_code_in_fragment():
    code = kf.build_code([_ctx("Hamburg", "Bayern Munich", 0, 2)], matchday=1)
    url = kf.tippabgabe_url(code)
    assert url == "{0}/{1}/tippabgabe#{2}".format(
        config.KICKTIPP_BASE, config.KICKTIPP_COMMUNITY, code)
    assert kf.tippabgabe_url("") == ""
