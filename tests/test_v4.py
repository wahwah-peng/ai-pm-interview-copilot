import json
import sys
from contextlib import contextmanager
from types import ModuleType
from unittest import TestCase
from unittest.mock import MagicMock, patch
from uuid import uuid4

from interview.personal import validate_collection, collect, update_mistake
from interview.storage import Conflict, Postgres


class V4PersonalTests(TestCase):
    def test_confirmation_separates_ability_and_single_answer_problem(self):
        form = {"dimension_id": "ai", "ability_id": "boundary", "problem": "未说明拦截条件",
                "improvement": "给出门槛", "quote": "先灰度", "note": "需要再想一下"}
        snapshot = validate_collection(form, "我会先灰度。")
        self.assertEqual(snapshot["ability"], "AI 能力边界与风险判断")
        self.assertEqual(snapshot["problem"], "未说明拦截条件")
        with self.assertRaises(ValueError):
            validate_collection(dict(form, quote="没有说过的事实"), "我会先灰度。")
        with self.assertRaises(ValueError):
            validate_collection(dict(form, ability_id="unknown"), "我会先灰度。")

    def test_database_drops_privileges_and_sets_claims_inside_transaction(self):
        conn = MagicMock()
        store = Postgres("unused", "15b68d11-53c8-494f-a70d-69bb062a2819")
        with patch.object(store, "raw_connect", return_value=conn):
            with store.connect():
                pass
        calls = conn.__enter__.return_value.execute.call_args_list
        self.assertEqual(calls[0].args[0], "SET LOCAL ROLE authenticated")
        claims = json.loads(calls[1].args[1][0])
        self.assertEqual(claims["sub"], store.user_id)
        with self.assertRaises(PermissionError):
            with Postgres("unused").connect():
                pass

    def test_updates_use_owner_and_version_and_detect_conflict(self):
        conn = MagicMock()
        conn.execute.return_value.fetchone.return_value = None
        store = MagicMock(user_id=str(uuid4()))
        store.connect.return_value.__enter__.return_value = conn
        with self.assertRaises(Conflict):
            update_mistake(store, str(uuid4()), 3, "done", "笔记")
        sql, params = conn.execute.call_args.args
        self.assertIn("owner_id=%s AND version=%s", sql)
        self.assertIn(store.user_id, params)
        self.assertIn(3, params)
        with self.assertRaises(ValueError):
            update_mistake(store, str(uuid4()), 3, "delete_all")

    def test_collection_snapshot_is_read_from_authorized_source(self):
        practice_id, turn_id = str(uuid4()), str(uuid4())
        practice = {
            "phase": "complete", "focuses": [{"title": "风险判断"}],
            "turns": [{"id": turn_id, "focus": 0, "question": "能否放行？", "answer": "先灰度"}],
            "review": {"items": [{"turn_id": turn_id, "observation": "需要门槛", "suggestion": "补充标准"}]},
        }
        conn = MagicMock()
        conn.execute.return_value.fetchone.return_value = ("existing-id",)
        store = MagicMock(user_id=str(uuid4()))
        store.load.return_value = (0, practice)
        store.load_catalog.return_value = None
        store.connect.return_value.__enter__.return_value = conn
        jsonb_module = ModuleType("psycopg.types.json")
        jsonb_module.Jsonb = lambda value: value
        with patch.dict(sys.modules, {"psycopg.types.json": jsonb_module}):
            result = collect(store, practice_id, turn_id, {
                "dimension_id": "ai", "ability_id": "boundary",
                "problem": "缺少门槛", "improvement": "列出拦截条件", "quote": "先灰度",
            })
            self.assertEqual(result, "existing-id")
            params = conn.execute.call_args.args[1]
            self.assertEqual(params[0], store.user_id)
            self.assertEqual(params[-1]["answer"], "先灰度")
            self.assertEqual(params[-1]["draft"]["problem"], "需要门槛")
            with self.assertRaises(ValueError):
                collect(store, practice_id, "foreign-turn", {
                    "dimension_id": "ai", "ability_id": "boundary", "problem": "x", "improvement": "x",
                })


class V4AuthTests(TestCase):
    def test_login_uses_auth_verified_user_not_token_response_user(self):
        from interview.auth import Auth

        auth = Auth("https://example.supabase.co", "public-key")
        authenticated_id = str(uuid4())
        with patch.object(auth, "request", side_effect=[
            {"access_token": "not-logged", "refresh_token": "not-logged", "expires_in": 60,
             "user": {"id": str(uuid4())}},
            {"id": authenticated_id, "email": "test@example.com"},
        ]) as request:
            session = auth.login(" test@example.com ", "not-logged")
        self.assertEqual(session["user"]["id"], authenticated_id)
        self.assertEqual(request.call_args.args[0], "/user")
        self.assertEqual(request.call_args.kwargs["token"], session["access_token"])

    def test_session_refresh_is_revalidated_and_invalid_user_rejected(self):
        from interview.auth import Auth, InvalidSession

        auth = Auth("https://example.supabase.co", "public-key")
        session = {"expires_at": 0, "access_token": "old", "refresh_token": "refresh"}
        expected_id = str(uuid4())
        with patch.object(auth, "request", side_effect=[
            {"access_token": "new", "refresh_token": "new-refresh", "expires_in": 3600},
            {"id": expected_id, "email": "test@example.com"},
        ]):
            self.assertEqual(auth.current(session)["id"], expected_id)
        with patch.object(auth, "request", return_value={"id": "invalid"}):
            with self.assertRaises(InvalidSession):
                auth.user("unused")

    def test_verified_identity_cache_expires_and_refresh_forces_validation(self):
        import time
        from interview.auth import Auth, InvalidSession

        auth = Auth("https://example.supabase.co", "public-key")
        user = {"id": str(uuid4()), "email": "test@example.com"}
        session = {"user": user, "expires_at": time.time() + 3600,
                   "verified_at": time.time(), "access_token": "token", "refresh_token": "refresh"}
        with patch.object(auth, "request") as request:
            self.assertEqual(auth.current(session), user)
            request.assert_not_called()
        session["verified_at"] = time.time() - 61
        with patch.object(auth, "request", side_effect=InvalidSession):
            with self.assertRaises(InvalidSession):
                auth.current(session)
        session["verified_at"] = time.time()
        session["expires_at"] = time.time()
        with patch.object(auth, "request", side_effect=[
            {"access_token": "new", "refresh_token": "new", "expires_in": 3600}, user,
        ]) as request:
            self.assertEqual(auth.current(session), user)
            self.assertEqual(request.call_count, 2)
