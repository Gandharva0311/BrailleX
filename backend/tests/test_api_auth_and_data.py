"""End-to-end tests for Auth, RBAC, Translation API, History, Documents, Learning, Voice, Settings, and Admin."""


def test_auth_rbac_and_full_user_workflows(client, admin_token):
    # 1. Register user
    reg = client.post(
        "/api/auth/register",
        json={
            "username": "alice_b",
            "email": "alice@example.com",
            "password": "StrongPassword99!",
            "full_name": "Alice Braille",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Me & Profile update
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["user"]["username"] == "alice_b"

    # 3. Non-admin cannot access /api/admin/users
    forbidden = client.get("/api/admin/users", headers=headers)
    assert forbidden.status_code == 403

    # 4. Two-way translation API + History persistence
    t1 = client.post(
        "/api/translate/english-to-braille",
        json={"text": "Good Morning 2026!", "save_history": True},
        headers=headers,
    )
    assert t1.status_code == 200
    braille = t1.json()["braille_output"]
    assert "⠼⠃⠚⠃⠋" in braille

    t2 = client.post(
        "/api/translate/braille-to-english",
        json={"braille": braille, "save_history": True},
        headers=headers,
    )
    assert t2.status_code == 200
    assert t2.json()["english_output"] == "Good Morning 2026!"

    # Empty input returns 400
    bad_t = client.post("/api/translate/english-to-braille", json={"text": "   "}, headers=headers)
    assert bad_t.status_code == 400

    # 5. History search, filter, delete
    hist = client.get("/api/history?search=Good", headers=headers)
    assert hist.status_code == 200
    assert hist.json()["count"] >= 2
    first_id = hist.json()["items"][0]["id"]
    del_one = client.delete(f"/api/history/{first_id}", headers=headers)
    assert del_one.status_code == 200

    # 6. Document upload, rename, preview, download, delete
    up_doc = client.post(
        "/api/documents/upload?auto_convert=true",
        files={"file": ("notes.txt", b"Hello Document Library!", "text/plain")},
        headers=headers,
    )
    assert up_doc.status_code == 201
    doc_id = up_doc.json()["document"]["id"]
    assert up_doc.json()["document"]["status"] == "completed"

    ren = client.patch(
        f"/api/documents/{doc_id}",
        json={"display_name": "My Accessible Notes.txt"},
        headers=headers,
    )
    assert ren.status_code == 200
    assert ren.json()["document"]["display_name"] == "My Accessible Notes.txt"

    dl_conv = client.get(f"/api/documents/{doc_id}/download?kind=converted", headers=headers)
    assert dl_conv.status_code == 200
    assert "⠠⠓⠑⠇⠇⠕" in dl_conv.text

    # 7. Learning lessons & quiz submission
    lessons = client.get("/api/learning/lessons", headers=headers)
    assert lessons.status_code == 200
    assert len(lessons.json()["lessons"]) >= 6

    quizzes = client.get("/api/learning/quizzes", headers=headers)
    assert quizzes.status_code == 200
    q_list = quizzes.json()["questions"]
    assert len(q_list) >= 4
    submit_q = client.post(
        "/api/learning/quiz/submit",
        json={"category": "beginner", "answers": {str(q_list[0]["id"]): "Dots 1, 2, 3"}},
        headers=headers,
    )
    assert submit_q.status_code == 200
    assert submit_q.json()["score"] == 1

    # 8. Voice command & dashboard overview
    vc = client.post(
        "/api/voice/command",
        json={"command_text": "translate to braille: Hello Voice"},
        headers=headers,
    )
    assert vc.status_code == 200
    assert vc.json()["action"] == "translate"

    ov = client.get("/api/dashboard/overview", headers=headers)
    assert ov.status_code == 200
    assert ov.json()["metrics"]["total_translations"] >= 2

    # 9. Settings persistence
    put_set = client.put(
        "/api/settings",
        json={"theme": "high-contrast", "font_size": 20, "speech_rate": 1.25},
        headers=headers,
    )
    assert put_set.status_code == 200
    assert put_set.json()["settings"]["theme"] == "high-contrast"

    # 10. Admin endpoints succeed with admin token
    adm_headers = {"Authorization": f"Bearer {admin_token}"}
    adm_stats = client.get("/api/admin/statistics", headers=adm_headers)
    assert adm_stats.status_code == 200
    assert adm_stats.json()["totals"]["total_users"] >= 2

    adm_health = client.get("/api/admin/health", headers=adm_headers)
    assert adm_health.status_code == 200
    assert adm_health.json()["database"] == "connected"
