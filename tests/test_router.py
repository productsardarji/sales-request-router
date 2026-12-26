from conftest import route_rows, one, router, ROOT
import os


def cats(df, version):
    return list(df[df.version == version].sort_values("ask_no").category)


def test_v1_one_ask_v2_splits():
    _, df = route_rows(one("Copperline wants 15% off to sign this month. Also their IT needs our SOC 2 report before Friday", rep="R13"))
    assert cats(df, "v1") == ["security"]            # one ask: the stronger category wins, the pricing ask is lost
    assert cats(df, "v2") == ["pricing", "security"]
    v2 = df[df.version == "v2"].set_index("category")
    assert v2.loc["pricing", "owner"] == "Ana G." and v2.loc["security", "owner"] == "Lena Q."


def test_bare_and_is_only_split_in_the_trial():
    _, df = route_rows(one("copperline wants 15% off and their IT needs our SOC 2 report", rep="R13"))
    assert len(cats(df, "v2")) == 1
    assert sorted(cats(df, "v3_trial")) == ["pricing", "security"]


def test_context_part_stays_with_its_ask():
    _, df = route_rows(one("does it support Geotab? Redfern has 90 trucks and their dispatcher is new", rep="R02"))
    v2 = df[df.version == "v2"]
    assert list(v2.category) == ["technical"]
    assert "90 trucks" in v2.iloc[0].ask_text


def test_account_name_is_masked_before_sorting():
    _, df = route_rows(one("Elmstead Security Patrol wants pricing on 160 vehicles", rep="R02"))
    assert set(df.category) == {"pricing"}


def test_unknown_account_is_asked_not_guessed():
    _, df = route_rows(one("the big courier on king street wants a demo", rep="R05"))
    r = df[df.version == "v2"].iloc[0]
    assert r.needs_account and r.account_id is None and r.region == "Central"   # rep's own region until the rep answers


def test_form_account_wins():
    _, df = route_rows(one("they want a demo next week", rep="R05", account="A07"))
    r = df[df.version == "v2"].iloc[0]
    assert r.account_found_by == "form" and r.queue == "se_central"


def test_enterprise_goes_to_enterprise_se():
    _, df = route_rows(one("Ironwood wants a demo for their yard managers", rep="R14"))
    assert set(df[df.version == "v2"].queue) == {"se_enterprise"}


def test_priority_follows_close_date():
    # Harbor Lane: Negotiation, closes Oct 18
    _, near = route_rows(one("harbor lane wants a quote for 180 vehicles", when="2026-10-07 10:00:00"))
    _, far = route_rows(one("harbor lane wants a quote for 180 vehicles", when="2026-09-10 10:00:00"))
    assert near.iloc[0].priority == "high" and near.iloc[0].sla_hours == 4
    assert far.iloc[0].priority == "normal" and far.iloc[0].sla_hours == 8


def test_no_clear_ask_goes_to_sales_ops():
    _, df = route_rows(one("hey, quick favour when someone has a sec"))
    assert set(df.queue) == {"sales_ops"} and df.article_id.isna().all()


def test_repeats_in_the_pilot_log_are_linked():
    rows = router.read_csv(os.path.join(ROOT, "data", "requests.csv"))
    _, df = route_rows(rows)
    v2 = df[(df.version == "v2") & (df.ask_no == 1)].set_index("request_id")
    bumps = [r for r in rows if r["gold_asks"].startswith("repeat:")]
    assert bumps
    for b in bumps:
        assert v2.loc[b["request_id"], "repeat_of"] == b["gold_asks"].split(":")[1]


def test_run_cli(capsys):
    router.main(["--text", "harbor lane wants net 45 and a demo for their shop", "--rep", "R01"])
    out = capsys.readouterr().out
    assert "deal_desk" in out and "Ana G." in out
