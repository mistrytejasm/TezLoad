import pytest
from hypothesis import given
from hypothesis import strategies as st

from tezload.ui.patterns import (
    TooManyLinks,
    clipboard_link,
    expand,
    extension_of,
    name_of,
    read_links,
    site_of,
    with_scheme,
)


def test_numbers_keep_their_zeros():
    links = expand("https://a.example/file[01-20].zip")
    assert len(links) == 20
    assert links[0].endswith("file01.zip") and links[-1].endswith("file20.zip")
    assert expand("x[8-11]") == ["x8", "x9", "x10", "x11"]
    assert expand("x[008-10]") == ["x008", "x009", "x010"]


def test_letters_and_two_patterns():
    assert expand("p[a-c]") == ["pa", "pb", "pc"]
    assert expand("[A-B][1-2]") == ["A1", "A2", "B1", "B2"]
    assert expand("[3-1]") == ["3", "2", "1"]


@pytest.mark.parametrize("text", ["http://[::1]/a", "a[b]c", "a[1-]", "a[a-F]", "a[1-b]", "[]"])
def test_other_brackets_are_left_alone(text):
    assert expand(text) == [text]


@pytest.mark.parametrize("text", ["[1-5001]", "[1-100][1-100]", "[0-999999999999999999]"])
def test_too_many_is_refused_before_making_them(text):
    with pytest.raises(TooManyLinks):
        expand(text)


@given(st.integers(0, 3000), st.integers(0, 1999))
def test_count_is_always_right(first, extra):
    links = expand(f"f[{first}-{first + extra}]")
    assert len(links) == len(set(links)) == extra + 1


def test_reading_pasted_text():
    found = read_links(
        "See https://a.example/1.zip, and (https://a.example/2.zip).\n\n"
        "nothing here\nftp://b.example/[1-2].bin\nhttps://a.example/1.zip\n"
        "javascript:alert(1)\nhttps://a.example/x_(1).zip"
    )
    assert found.urls == [
        "https://a.example/1.zip",
        "https://a.example/2.zip",
        "ftp://b.example/1.bin",
        "ftp://b.example/2.bin",
        "https://a.example/x_(1).zip",
    ]
    assert found.bad_lines == 2 and not found.too_many


def test_the_whole_list_has_a_limit():
    found = read_links("https://a.example/[1-4000]\nhttps://b.example/[1-4000]")
    assert len(found.urls) == 5000 and found.too_many
    assert read_links("https://a.example/[1-9999]").too_many


def test_clipboard_offers_only_links_to_known_files():
    known = {"zip", "pdf"}
    assert clipboard_link(" https://a.example/x.ZIP?key=1 ", known)
    for text in (
        "https://a.example/page.html",
        "https://a.example/",
        "x.zip",
        "file:///c:/x.zip",
        "https://a.example/x.zip https://a.example/y.zip",
        "https://" + "a" * 5000 + ".zip",
        "",
    ):
        assert clipboard_link(text, known) is None


def test_small_helpers():
    assert name_of("https://a.example/a%20b.zip?x=1") == "a b.zip"
    assert name_of("https://a.example") == "download"
    assert extension_of("https://a.example/a.tar.GZ") == "gz"
    assert extension_of("https://example.com") == extension_of("noext") == ""
    assert with_scheme("a.example/x") == "https://a.example/x"
    assert site_of("https://me:pw@a.example:8443/x?y") == "https://a.example:8443"
