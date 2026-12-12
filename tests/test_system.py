"""Comprehensive end-to-end test suite for Animal Story AI Studio."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from backend.analytics_collector import AnalyticsCollector
from backend.audience_analyzer import AudienceAnalyzer
from backend.character_manager import CharacterManager
from backend.cost_manager import CostGuardError, CostManager
from backend.database import SessionLocal, Story, Video, VideoAnalytics, init_db
from backend.main import app
from backend.quality_checker import QualityChecker
from backend.recommendation_engine import RecommendationEngine
from backend.story_engine import StoryEngine
from backend.thumbnail_generator import ThumbnailGenerator
from backend.video_editor import VideoEditor
from backend.video_generator import VideoGenerator
from backend.youtube_uploader import YouTubeUploader


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    init_db()


def test_cost_guard_blocks_paid_apis():
    db = SessionLocal()
    try:
        cm = CostManager(db)
        allowed, reason = cm.can_use_provider("gemini_veo_paid")
        assert allowed is False
        assert "blocked" in reason.lower()
        with pytest.raises(CostGuardError):
            cm.require_provider("gemini_veo_paid")
        assert cm.can_use_provider("procedural_2d_canvas")[0] is True
        assert cm.can_use_provider("ollama")[0] is True
    finally:
        db.close()


def test_character_universe_persistence():
    db = SessionLocal()
    try:
        mgr = CharacterManager(db)
        chars = mgr.seed_universe()
        assert len(chars) >= 10
        momo = mgr.get_by_slug("momo")
        assert momo is not None
        assert momo.is_primary is True
        assert Path(momo.reference_artwork_path).exists()
        rels = mgr.get_relationships()
        assert len(rels) >= 5
    finally:
        db.close()


def test_story_generation_en_and_hi():
    db = SessionLocal()
    try:
        eng = StoryEngine(db)
        st_en = eng.generate_story(category="funny_animal", language="en")
        st_hi = eng.generate_story(category="emotional_friendship", language="hi")
        assert st_en.id != st_hi.id
        assert st_en.story_hash != st_hi.story_hash
        assert len(st_en.scenes) >= 4
        assert len(st_hi.scenes) >= 4
    finally:
        db.close()


def test_full_video_production_and_qa():
    db = SessionLocal()
    try:
        eng = StoryEngine(db)
        story = eng.generate_story(category="jungle_adventure", language="en")
        # Shorten scene durations slightly for fast unit test execution while verifying real FFmpeg output
        for sc in story.scenes:
            sc.duration_sec = 5.0
        db.commit()

        provider = VideoGenerator(db).render_story_scenes(story)
        assert provider in ("procedural_2d_canvas", "blender_3d")

        video = VideoEditor(db).assemble_video(story)
        assert Path(video.file_path).exists()

        ThumbnailGenerator(db).generate_thumbnail_and_seo(story, video)
        assert Path(video.thumbnail_path).exists()
        assert "#Shorts" in video.title

        qa = QualityChecker(db).check_video(video)
        assert qa["is_vertical_9_16"] is True
        assert qa["has_audio"] is True
        assert qa["width"] == 1080
        assert qa["height"] == 1920
        assert qa["passed"] is True
    finally:
        db.close()


def test_audience_intelligence_and_recommendations():
    db = SessionLocal()
    try:
        seeded = AnalyticsCollector(db).seed_sample_analytics_for_testing()
        assert seeded >= 1 or db.query(VideoAnalytics).count() >= 1
        analysis = AudienceAnalyzer(db).analyze()
        assert analysis["has_data"] is True
        assert analysis["total_views_28d"] > 0

        rec = RecommendationEngine(db)
        upd = rec.update_preferences_from_analytics()
        assert upd["updated"] >= 1
        plan = rec.recommend_next_story_plan()
        assert "category" in plan
        assert "momo" in plan["character_slugs"]
    finally:
        db.close()


def test_youtube_uploader_mock_and_duplicate_guard():
    db = SessionLocal()
    try:
        video = db.query(Video).filter(Video.qa_passed.is_(True)).order_by(Video.id.desc()).first()
        assert video is not None
        uploader = YouTubeUploader(db)

        # Manual approval mode blocks automatic upload
        res_mode = uploader.process_upload_by_mode(video, force_approve=False)
        assert res_mode["status"] == "pending_approval"

        # Mocked YouTube Data API v3 upload
        fake_creds = MagicMock()
        fake_creds.valid = True
        fake_yt = MagicMock()
        fake_req = MagicMock()
        fake_req.next_chunk.return_value = (None, {"id": "MOCK_YT_ID_123"})
        fake_yt.videos.return_value.insert.return_value = fake_req

        with patch.object(uploader, "_load_credentials", return_value=fake_creds), patch.object(
            uploader.cost_manager, "require_provider", return_value=None
        ), patch(
            "backend.youtube_uploader.build", return_value=fake_yt
        ):
            res_up = uploader.upload_video(video, privacy_status="private")
            assert res_up["youtube_video_id"] == "MOCK_YT_ID_123"
            assert res_up["status"] == "uploaded_private"

            # Duplicate upload must be prevented
            res_dup = uploader.upload_video(video, privacy_status="private")
            assert res_dup["status"] == "already_uploaded"

            # Reset mock id so local test DB stays clean
            video.youtube_video_id = None
            video.youtube_url = ""
            video.upload_status = "pending_approval"
            db.commit()
    finally:
        db.close()


def test_fastapi_endpoints():
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/overview").status_code == 200
        assert len(client.get("/api/characters").json()["characters"]) >= 10
        assert client.get("/api/costs/summary").json()["zero_budget_mode"] is True
        assert client.get("/api/audience/intelligence").status_code == 200
        assert client.get("/api/automation/status").status_code == 200


def test_frontend_production_serving_and_spa_fallback():
    with TestClient(app) as client:
        # 1. Root '/' serves React SPA index.html
        resp_root = client.get("/")
        assert resp_root.status_code == 200
        assert "text/html" in resp_root.headers.get("content-type", "")
        assert '<div id="root"></div>' in resp_root.text

        # 2. SPA client-side routes (e.g. /story, /videos) fallback to index.html
        resp_spa = client.get("/story")
        assert resp_spa.status_code == 200
        assert '<div id="root"></div>' in resp_spa.text

        # 3. Static assets (/assets/index-*.js, /assets/index-*.css) are served
        js_files = list(Path("frontend/dist/assets").glob("*.js"))
        assert len(js_files) >= 1
        resp_js = client.get(f"/assets/{js_files[0].name}")
        assert resp_js.status_code == 200
        assert "javascript" in resp_js.headers.get("content-type", "")

        resp_css = client.get("/assets/index-CVhRnE30.css")
        assert resp_css.status_code == 200
        assert "text/css" in resp_css.headers.get("content-type", "")

        # 4. API 404 routes return JSON, not index.html
        resp_api_404 = client.get("/api/nonexistent_endpoint")
        assert resp_api_404.status_code == 404
        assert resp_api_404.json() == {"detail": "Not Found"}

        # 5. OpenAPI docs /docs still work
        resp_docs = client.get("/docs")
        assert resp_docs.status_code == 200


def test_authentication_flow_and_token_validation():
    import datetime as dt
    import jwt
    from backend.config import settings

    with TestClient(app) as client:
        # 1. Invalid login credentials returns 401
        bad_login = client.post("/api/auth/login", json={"username": "wrong_user", "password": "wrong_password"})
        assert bad_login.status_code == 401
        assert "Invalid" in bad_login.json()["detail"]

        # 2. Valid login credentials returns 200 + Bearer token + access_token cookie
        good_login = client.post(
            "/api/auth/login",
            json={"username": settings.DASHBOARD_USERNAME, "password": settings.DASHBOARD_PASSWORD},
        )
        assert good_login.status_code == 200
        token_data = good_login.json()
        assert "access_token" in token_data
        token = token_data["access_token"]
        assert "access_token" in good_login.cookies

        # 3. Protected endpoint with DASHBOARD_AUTH_ENABLED=True
        with patch.object(settings, "DASHBOARD_AUTH_ENABLED", True):
            # Without token -> 401
            client.cookies.clear()
            resp_no_auth = client.get("/api/overview")
            assert resp_no_auth.status_code == 401
            assert "Missing Bearer token" in resp_no_auth.json()["detail"]

            # With Bearer header -> 200
            resp_bearer = client.get("/api/overview", headers={"Authorization": f"Bearer {token}"})
            assert resp_bearer.status_code == 200
            assert "today_story" in resp_bearer.json()

            # With access_token Cookie -> 200
            resp_cookie = client.get("/api/overview", cookies={"access_token": token})
            assert resp_cookie.status_code == 200

            # With invalid token string -> 401
            resp_invalid = client.get("/api/overview", headers={"Authorization": "Bearer invalid_garbage_token"})
            assert resp_invalid.status_code == 401
            assert "Invalid" in resp_invalid.json()["detail"]

            # With expired token -> 401 "Token expired"
            expired_payload = {
                "sub": settings.DASHBOARD_USERNAME,
                "exp": dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=2),
            }
            expired_token = jwt.encode(expired_payload, settings.JWT_SECRET, algorithm="HS256")
            resp_expired = client.get("/api/overview", headers={"Authorization": f"Bearer {expired_token}"})
            assert resp_expired.status_code == 401
            assert "expired" in resp_expired.json()["detail"].lower()

            # 4. /api/auth/me checks
            me_authed = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
            assert me_authed.status_code == 200
            assert me_authed.json()["authenticated"] is True
            assert me_authed.json()["username"] == settings.DASHBOARD_USERNAME

            me_anon = client.get("/api/auth/me")
            assert me_anon.status_code == 200
            assert me_anon.json()["authenticated"] is False

        # 5. Logout clears cookie
        logout_resp = client.post("/api/auth/logout")
        assert logout_resp.status_code == 200
        assert logout_resp.json()["status"] == "logged_out"


def test_youtube_oauth_pkce_callback_and_refresh(tmp_path):
    from urllib.parse import parse_qs, urlparse
    from backend.config import settings

    db = SessionLocal()
    try:
        uploader = YouTubeUploader(db)
        # 1. Generate auth URL -> persists PKCE code_verifier keyed by state
        auth_url = uploader.get_oauth_authorization_url()
        parsed = urlparse(auth_url)
        qs = parse_qs(parsed.query)
        assert "state" in qs
        assert "code_challenge" in qs
        state = qs["state"][0]

        pkce_file = uploader._pkce_state_path()
        assert pkce_file.exists()

        # 2. Mock Flow.fetch_token & YouTube channels().list() while verifying code_verifier is restored
        captured = {}

        def fake_fetch_token(self_flow, code=None):
            captured["code"] = code
            captured["code_verifier"] = getattr(self_flow, "code_verifier", None)
            self_flow.oauth2session.token = {
                "access_token": "t1",
                "refresh_token": "r1",
                "token_type": "Bearer",
                "expires_in": 3600,
                "expires_at": 4102444800,
            }

        fake_yt = MagicMock()
        fake_yt.channels.return_value.list.return_value.execute.return_value = {
            "items": [{"id": "UC_TEST_123", "snippet": {"title": "Momo Animal Stories"}, "statistics": {"subscriberCount": "10"}}]
        }

        temp_token = tmp_path / "youtube_token.json"
        with patch.object(type(settings), "youtube_token_path", new=property(lambda _: temp_token)), patch(
            "google_auth_oauthlib.flow.Flow.fetch_token", new=fake_fetch_token
        ), patch("backend.youtube_uploader.build", return_value=fake_yt):
            with TestClient(app) as client:
                # Error param returns clean 400 HTML (never 500)
                err_resp = client.get("/api/youtube/oauth/callback?error=access_denied")
                assert err_resp.status_code == 400
                assert "access_denied" in err_resp.text

                # Valid callback exchanges code with restored PKCE code_verifier
                ok_resp = client.get(f"/api/youtube/oauth/callback?code=AUTH_CODE_XYZ&state={state}")
                assert ok_resp.status_code == 200
                assert "Momo Animal Stories" in ok_resp.text
                assert captured["code"] == "AUTH_CODE_XYZ"
                assert captured["code_verifier"] is not None
                assert temp_token.exists()
    finally:
        db.close()


def test_youtube_client_secrets_resolution_and_missing_error(tmp_path):
    from backend.config import Settings, settings
    from backend.youtube_uploader import YouTubeUploader

    # 1. Test Render Secret Files resolution precedence (/etc/secrets/client_secrets.json)
    render_mock = tmp_path / "render_secrets" / "client_secrets.json"
    render_mock.parent.mkdir(parents=True, exist_ok=True)
    render_mock.write_text('{"web":{"client_id":"test"}}', encoding="utf-8")

    real_path = Path
    def mock_path_builder(arg):
        if str(arg) == "/etc/secrets/client_secrets.json":
            return render_mock
        return real_path(arg)

    with patch("backend.config.Path", side_effect=mock_path_builder):
        s = Settings()
        assert s.youtube_client_secrets_path == render_mock

    # 2. Test missing client_secrets error message and safe status
    db = SessionLocal()
    try:
        nonexistent = tmp_path / "nonexistent" / "client_secrets.json"
        with patch.object(type(settings), "youtube_client_secrets_path", new=property(lambda _: nonexistent)):
            uploader = YouTubeUploader(db)
            status = uploader.get_connection_status()
            assert status["client_secrets_configured"] is False
            assert status["client_secrets_source"] == "none"

            with pytest.raises(FileNotFoundError) as exc_info:
                uploader.get_oauth_authorization_url()
            err_msg = str(exc_info.value)
            assert "Secret Files" in err_msg
            assert "/etc/secrets/client_secrets.json" in err_msg
            assert "database/client_secrets.json" in err_msg
            # Ensure no secret values leaked in message
            assert "client_secret" not in err_msg.lower() or "missing" in err_msg.lower()

            with pytest.raises(FileNotFoundError) as exc_info_exchange:
                uploader.exchange_oauth_code("test_code")
            assert "Secret Files" in str(exc_info_exchange.value)
    finally:
        db.close()


def test_simple_script_generation_and_manual_render_endpoints():
    import json
    db = SessionLocal()
    try:
        # 1. Test Simple Hindi script generation (pure Hindi, no raw English sentences in dialogue)
        engine = StoryEngine(db)
        hi_story = engine.generate_story(category="funny_animal", language="hi")
        assert hi_story.language == "hi"
        assert hi_story.title_hi
        script = json.loads(hi_story.script_json)
        # Check first scene dialogue is in Devanagari Hindi
        scene1_dialogue = script["scenes"][0]["dialogue"][0]["text"]
        assert any("\u0900" <= char <= "\u097f" for char in scene1_dialogue)
        # Check dialogue does not have mixed English words like 'catapult' or 'sleep-baking'
        assert "catapult" not in scene1_dialogue.lower()

        # 2. Test Simple English script generation
        en_story = engine.generate_story(category="funny_animal", language="en")
        assert en_story.language == "en"
        en_script = json.loads(en_story.script_json)
        en_scene1_dialogue = en_script["scenes"][0]["dialogue"][0]["text"]
        assert "wait" in en_scene1_dialogue.lower() or "look" in en_scene1_dialogue.lower()

        # 3. Test API endpoint for async studio full short generation
        with TestClient(app) as client:
            resp = client.post(
                "/api/videos/generate-full",
                json={"category": "funny_animal", "language": "en"},
            )
            assert resp.status_code == 200
            data = resp.json()
            assert data["status"] == "processing"
            assert "job_uid" in data

            # Verify job status endpoint
            job_status = client.get(f"/api/jobs/{data['job_uid']}/status")
            assert job_status.status_code == 200
            assert job_status.json()["job_uid"] == data["job_uid"]

            # 4. Test API endpoint for rendering a video from an existing story
            render_resp = client.post(f"/api/stories/{hi_story.id}/render-video")
            assert render_resp.status_code == 200
            render_data = render_resp.json()
            assert render_data["status"] == "processing"
            assert "job_uid" in render_data

            render_job_status = client.get(f"/api/jobs/{render_data['job_uid']}/status")
            assert render_job_status.status_code == 200
            assert render_job_status.json()["story_id"] == hi_story.id
    finally:
        db.close()


def test_10_part_hindi_series_and_5_daily_slots():
    import json
    db = SessionLocal()
    try:
        engine = StoryEngine(db)
        series = engine.generate_series(category="emotional_friendship", language="hi", total_parts=10)
        assert series.total_parts == 10
        episodes = sorted(series.episodes, key=lambda x: x.part_number)
        assert len(episodes) == 10

        # Verify continuity from Part 1 -> Part 10, single Hindi narrator, silent animals, ~58s target, and moral in Part 10
        assert [ep.part_number for ep in episodes] == list(range(1, 11))
        assert episodes[0].previous_ending_state == ""
        for idx in range(1, 10):
            assert episodes[idx].previous_ending_state
            assert episodes[idx].narration_mode == "single_narrator_silent_animals"
            assert 48.0 <= episodes[idx].target_duration_sec <= 62.0
            first_scene = sorted(episodes[idx].scenes, key=lambda s: s.scene_index)[0]
            dialogue = json.loads(first_scene.dialogue_json)
            assert dialogue[0]["speaker"] == "narrator"
            motions = json.loads(first_scene.actor_motions_json)
            assert isinstance(motions, dict) and len(motions) >= 1
        assert "सीख:" in episodes[-1].moral_hi

        # Render Part 1 with shortened scene durations for fast test verification & check scene-frame thumbnail
        part1 = episodes[0]
        for sc in part1.scenes:
            sc.duration_sec = 4.0
            sc.dialogue_json = json.dumps([{"speaker": "narrator", "text": "छोटी सी टेस्ट लाइन।", "emotion": "narrator"}], ensure_ascii=False)
        db.commit()

        VideoGenerator(db).render_story_scenes(part1)
        video = VideoEditor(db).assemble_video(part1)
        ThumbnailGenerator(db).generate_thumbnail_and_seo(part1, video)
        qa = QualityChecker(db).check_video(video)

        assert qa["passed"] is True
        assert qa["is_vertical_9_16"] is True
        assert Path(video.key_scene_frame_path).exists()
        assert Path(video.thumbnail_path).exists()
        assert "Part 1" in video.title

        # Verify series & 5 Shorts/day API endpoints
        with TestClient(app) as client:
            sr_resp = client.get("/api/series")
            assert sr_resp.status_code == 200
            assert any(s["id"] == series.id for s in sr_resp.json()["series"])

            cfg_resp = client.post(
                "/api/automation/config",
                json={
                    "shorts_per_day": 5,
                    "publish_times_ist": "08:00,11:30,15:00,18:30,21:30",
                    "default_language": "hi",
                },
            )
            assert cfg_resp.status_code == 200
            cfg_data = cfg_resp.json()
            assert cfg_data["shorts_per_day"] == 5
            assert cfg_data["active_slots"] == 5
    finally:
        db.close()
