from backend import database as db
from backend.csv_service import import_rows, parse_csv, template_csv
from backend.sample_data import SAMPLE_CSV

HEADER = "posted_date,platform,content_format,topic,caption,likes,comments,shares,reach\n"


def test_template_round_trip_and_duplicates(business):
    parsed = parse_csv(template_csv().encode())
    assert not parsed["errors"] and len(parsed["rows"]) == 2
    assert import_rows(business["id"], parsed["rows"]) == (2, 0)
    assert import_rows(business["id"], parsed["rows"]) == (0, 2)


def test_bad_rows_are_reported_and_good_rows_kept():
    text = HEADER + ("2026-10-01,instagram,image,A,x,1,2,3,100\n"
                     "2026-13-40,Instagram,Image,A,x,1,2,3,100\n"
                     "2026-10-01,TikTok,Image,A,x,1,2,3,100\n"
                     "2026-10-01,Instagram,Image,A,x,-5,2,3,100\n"
                     "05/10/2026,LinkedIn,Text,B,y,\"1,200\",,3,\n")
    parsed = parse_csv(text.encode())
    assert len(parsed["rows"]) == 2 and len(parsed["errors"]) == 3
    assert parsed["rows"][1] == {**parsed["rows"][1], "likes": 1200, "comments": None, "reach": None,
                                 "posted_date": "2026-10-05"}
    assert parsed["warnings"]


def test_rejects_unusable_files():
    assert "Missing required" in parse_csv(b"a,b\n1,2\n")["errors"][0]
    assert parse_csv(b"")["errors"]
    assert parse_csv(b"x" * 2_000_001)["errors"]
    assert "several businesses" in parse_csv(SAMPLE_CSV.read_bytes())["errors"][0]
