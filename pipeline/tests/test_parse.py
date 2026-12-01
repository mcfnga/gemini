import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from parse_archive import parse_record, parse_static, rewrite_link

FIX = Path(__file__).parent / "fixtures"


def test_record_fields():
    r = parse_record((FIX / "record_0000.html").read_text(), 0)
    f = r["fields"]
    assert f["catnum"] == "1.1"
    assert f["nga_accession"] == "1981.5.140"
    assert f["edition"] == "44 plus 6 AP, TP, RTP, PPII, 3 GEL, 2 CTP, C"
    assert f["edition_printing"] == "Stuart Henderson assisted by Andrew Vlady"
    assert r["extra_fields"] == {}
    assert r["images"] == ["d0001/00011001.jpg"]
    assert r["copyright_line"].startswith("© 2011 The Josef and Anni Albers Foundation")


def test_links():
    assert rewrite_link("gemini.pl?view=record&catnum=15.8&back=essay10") == "/works/15.8/"
    assert rewrite_link("essay3.htm#n2") == "/texts/essay3/#n2"
    assert rewrite_link("https://wayback.archive-it.org/22902/20241219173934/https://www.nga.gov/gemini/glossary.htm") == "/texts/glossary/"


def test_static():
    md = parse_static((FIX / "essay_sample.htm").read_text(), "essay10")
    assert 'title: "Essay: Art and Technology"' in md
    assert "## Art and Technology" in md and "|" not in md
    assert "(/works/15.8/)" in md and "(/texts/essay3/#n2)" in md
    assert "overview" not in md.split("---", 2)[2] and "Copyright" not in md


def test_accessions():
    from accessions import parse_accessions as p
    assert p("1981.5.140") == ["1981.5.140"]
    assert p("1990.27.51, 1990.27.52") == ["1990.27.51", "1990.27.52"]
    assert p("1985.47.43 - 1985.47.45") == ["1985.47.43", "1985.47.44", "1985.47.45"]
    assert p("1985.47.43 - 44") == ["1985.47.43", "1985.47.44"]
    assert p("1990.27.10.a, 1990.27.10.b") == ["1990.27.10.a", "1990.27.10.b"]
    assert p("1989.55.21. a, b") == ["1989.55.21.a", "1989.55.21.b"]
    assert p("") == []


def test_tidy_markdown():
    from parse_archive import tidy_markdown
    md = tidy_markdown("![Gemini G.E.L. Online](images/title.gif)\n[![previous](images/prev.gif)](essay2.htm)\n"
                       "![Buren at Gemini, 1988](images/large/88.024.jpg)\n![Murray print](murray-35.8.jpg)\n"
                       "![We are a support system.](images/quote.gif)")
    assert "title.gif" not in md and "← previous" in md
    assert md.count("photo-pending") == 2 and "> We are a support system." in md


def test_strip_repeated_heading():
    from parse_archive import strip_repeated_heading
    md = "Essay\n\n**Gemini G.E.L.: A Catalogue Raisonné, 1966–2005  \nThe 1960s**\n\nThe original mission"
    assert strip_repeated_heading(md, "Essay: The 1960s") == "The original mission"
    assert strip_repeated_heading("Guide\n\nIn its present form", "Guide") == "In its present form"
    pic = '<span class="photo-pending" data-src="x.gif">Photograph: GLOSSARY OF IMPRESSIONS</span>\n\n[A-D](#A-D)'
    assert strip_repeated_heading(pic, "Glossary of Impressions") == "[A-D](#A-D)"
    assert strip_repeated_heading("Overview of the text", "Overview").startswith("Overview of")


def test_merge_glossary(tmp_path):
    from parse_archive import merge_glossary
    head = '---\ntitle: "Glossary: {t}"\nsource: x\nstatus: needs-review\n---\n\n'
    menu = "[A-C](/texts/glossary/) [D-F](/texts/glossary2/) T-Z\n\n"
    (tmp_path / "glossary.md").write_text(head.format(t="A-C") + menu + "A  \n**AC**  \nArtist's copy. See [SP.](/texts/glossary2/#SP)\n")
    (tmp_path / "glossary2.md").write_text(head.format(t="D-F") + menu + "D\n\n**SP**  \nSpecial proof. See [AC](#AC)\n")
    redirects = merge_glossary(tmp_path)
    md = (tmp_path / "glossary.md").read_text()
    assert not (tmp_path / "glossary2.md").exists()
    assert redirects == {"/texts/glossary2/": "/texts/glossary/#d"}
    assert '<h2 id="d" class="az-letter">D</h2>' in md and '<a id="sp"></a>**SP**' in md
    assert "](#sp)" in md and "](#ac)" in md and "[A](#a) [D](#d)" in md and "A-C" not in md
