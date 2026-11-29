"""Publishing and rich text (FR-1..FR-4): formatting survives, scripts do not."""


def test_create_and_list_campus_post(client, make_user):
    _, h = make_user("Omar")
    res = client.post("/posts", json={"content_html": "<p>Hello campus</p>"}, headers=h)
    assert res.status_code == 201
    feed = client.get("/posts", headers=h).json()
    assert feed[0]["content_html"] == "<p>Hello campus</p>"
    assert feed[0]["author"]["display_name"] == "Omar"


def test_formatting_survives_save_and_reload(client, make_user):
    _, h = make_user("Omar")
    html = (
        "<h2>Title</h2><p><strong>bold</strong> <em>it</em> "
        '<a href="https://example.org">link</a></p><ul><li>one</li></ul><ol><li>two</li></ol>'
    )
    pid = client.post("/posts", json={"content_html": html}, headers=h).json()["id"]
    stored = client.get(f"/posts/{pid}", headers=h).json()["content_html"]
    for fragment in (
        "<h2>Title</h2>",
        "<strong>bold</strong>",
        "<em>it</em>",
        "<ul><li>one</li></ul>",
    ):
        assert fragment in stored
    assert 'href="https://example.org"' in stored


def test_scripts_and_handlers_are_removed(client, make_user):
    _, h = make_user("Omar")
    html = (
        '<p onclick="steal()">hi</p><script>alert(1)</script>'
        '<img src=x onerror="alert(2)"><a href="javascript:alert(3)">x</a>'
        '<iframe src="https://evil.example"></iframe><p style="color:red">styled</p>'
    )
    stored = client.post("/posts", json={"content_html": html}, headers=h).json()["content_html"]
    for bad in ("script", "onclick", "onerror", "javascript:", "iframe", "<img", "style="):
        assert bad not in stored


def test_only_http_https_mailto_links_kept(client, make_user):
    _, h = make_user("Omar")
    html = (
        '<p><a href="mailto:a@b.c">m</a><a href="data:text/html,x">d</a>'
        '<a href="ftp://x">f</a><a href="http://ok.example">h</a></p>'
    )
    stored = client.post("/posts", json={"content_html": html}, headers=h).json()["content_html"]
    assert 'href="mailto:a@b.c"' in stored
    assert 'href="http://ok.example"' in stored
    assert "data:" not in stored
    assert "ftp:" not in stored


def test_links_get_safe_rel(client, make_user):
    _, h = make_user("Omar")
    html = '<p><a href="https://x.example">x</a></p>'
    stored = client.post("/posts", json={"content_html": html}, headers=h).json()["content_html"]
    assert 'rel="noopener noreferrer nofollow"' in stored


def test_empty_after_cleaning_is_rejected(client, make_user):
    _, h = make_user("Omar")
    res = client.post("/posts", json={"content_html": "<script>x</script><p>  </p>"}, headers=h)
    assert res.status_code == 422
    assert res.json()["code"] == "invalid_length"


def test_too_long_text_is_rejected(client, make_user):
    _, h = make_user("Omar")
    res = client.post("/posts", json={"content_html": f"<p>{'a' * 1001}</p>"}, headers=h)
    assert res.status_code == 422


def test_campus_post_with_group_id_is_validation_error(client, make_user):
    _, h = make_user("Omar")
    res = client.post(
        "/posts",
        json={"content_html": "<p>x</p>", "visibility": "campus", "group_id": 1},
        headers=h,
    )
    assert res.status_code == 422


def test_group_post_by_member(client, make_user, make_group):
    omar, h = make_user("Omar")
    group = make_group("Chess", officers=[omar])
    res = client.post(
        "/posts",
        json={"content_html": "<p>gg</p>", "visibility": "group", "group_id": group.id},
        headers=h,
    )
    assert res.status_code == 201
    assert res.json()["group"]["name"] == "Chess"


def test_comments_oldest_first_and_counted(client, make_user):
    _, h = make_user("Omar")
    pid = client.post("/posts", json={"content_html": "<p>q</p>"}, headers=h).json()["id"]
    client.post(f"/posts/{pid}/comments", json={"content": "first"}, headers=h)
    client.post(f"/posts/{pid}/comments", json={"content": "second"}, headers=h)
    comments = client.get(f"/posts/{pid}/comments", headers=h).json()
    assert [c["content"] for c in comments] == ["first", "second"]
    assert client.get(f"/posts/{pid}", headers=h).json()["comment_count"] == 2


def test_empty_comment_rejected(client, make_user):
    _, h = make_user("Omar")
    pid = client.post("/posts", json={"content_html": "<p>q</p>"}, headers=h).json()["id"]
    assert (
        client.post(f"/posts/{pid}/comments", json={"content": "  "}, headers=h).status_code == 422
    )
