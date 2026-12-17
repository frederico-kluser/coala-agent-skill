"""Regressões do contrato público. Só usa projetos descartáveis e o parser real."""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import coala as engine


class Project(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="coala-evidence-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.skill = self.root / ".agents" / "test-coala-agent-skill"
        self.db = self.skill / "memory" / "coala.sqlite"
        self.db.parent.mkdir(parents=True)
        (self.skill / "coala.json").write_text("{}", encoding="utf8")
        (self.skill / "ingest.json").write_text(json.dumps({
            "key_prefix": "proj", "rules": [{"name": "docs", "include": ["*.md"], "mode": "markdown"}]
        }), encoding="utf8")
        self.source = self.root / "api" / "orders.py"
        self.source.parent.mkdir()
        self.function = "def createOrder():\n    return 1\n"
        self.source.write_bytes(self.function.encode("utf8"))
        self.other = self.root / "test.py"
        self.other.write_text("def retryTest():\n    pass\n", encoding="utf8")
        env = mock.patch.dict(os.environ, {engine.AUTO_SYNC_ENV: "1"})
        env.start()
        self.addCleanup(env.stop)
        self.call("sync")

    def raw(self, *argv, db=None):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            engine.main(["--db", str(db or self.db)] + list(map(str, argv)))
        return out.getvalue()

    def call(self, *argv, **kw):
        return json.loads(self.raw("--json", *argv, **kw))

    def recall(self, *argv):
        return self.call("recall", "--kind", "note", "--no-sync", *argv)

    def add(self, key, text, *args):
        return self.call("add", "--key", key, "--type", "semantic", "--content", text, *args)

    def propose(self, key, text, *args):
        return self.call("propose", "--key", key, "--type", "procedural", "--content", text,
                         "--check", "retryTest", "--expected", "um único pedido", *args)["candidate_id"]

    def promote(self, cid):
        return self.call("promote", cid, "--result", "retryTest passou, 1 pedido")["id"]

    def test_validity_before_top_and_dedup(self):
        text = "Retry na criação do pedido duplicado com a mesma chave e o mesmo corpo"
        good = self.promote(self.propose("current", text, "--evidence", "test.py"))
        stale = self.promote(self.propose("retry", text + " retry", "--evidence", "api/orders.py"))
        self.source.write_text("def changed(): pass\n", encoding="utf8")
        result = self.recall("retry", "--top", 1, "--budget", 400, "--explain")
        self.assertEqual([good], [i["id"] for i in result["items"]])
        self.assertEqual(stale, result["warnings"][0]["id"])
        self.assertIn({"id": stale, "reason": "changed"}, result["explain"]["excluded"])
        self.assertEqual(stale, self.call("review")["stale_anchors"][0]["id"])
        self.assertIn("retry", self.call("get", stale)["entries"][0]["content"])
        self.source.unlink()
        self.assertEqual("missing", self.recall("retry")["warnings"][0]["reason"])

    def test_candidate_scope_phase_and_revalidation(self):
        cid = self.propose("orders/api", "Retry no pedido", "--phase", "reproduce", "--symbol", "createOrder",
                           "--scope", "api", "--when", "timeout", "--applies-if", "mesma chave",
                           "--contrast", "worker usa eventId", "--evidence", "api/orders.py#createOrder",
                           "--evidence", "test.py#retryTest")
        self.assertEqual([], self.call("search", "retry", "--kind", "note")["results"])
        self.assertEqual([], self.recall("retry")["items"])
        self.assertEqual(cid, self.call("review")["candidates"][0]["id"])
        eid = self.promote(cid)
        self.assertFalse(self.recall("retry", "--path", "api2")["items"])
        self.assertFalse(self.recall("retry", "--phase", "verify")["items"])
        self.source.write_text("# comentário fora da função\n" + self.function, encoding="utf8")
        self.assertEqual(1, self.call("sync")["evidence_changes"])
        self.assertEqual(0, self.call("sync")["evidence_changes"])
        r = self.call("recall", "pedido duplicado", "--symbol", "createOrder", "--path", "api",
                      "--phase", "reproduce", "--budget", 800, "--explain")
        self.assertEqual(eid, r["items"][0]["id"])
        self.assertEqual("mesma chave", r["items"][0]["conditions"]["applies_if"])
        self.assertEqual(2, r["pointers"]["code"][0]["symbols"][0]["line"])
        self.call("reindex")
        self.assertEqual(eid, self.recall("timeout")["items"][0]["id"])
        self.other.write_text("def retryTest():\n    return False\n", encoding="utf8")
        self.assertFalse(self.recall("retry")["items"])
        self.call("sync")
        info = self.call("get", eid, "--provenance")["entries"][0]
        self.assertEqual("changed", info["events"][-1]["status"])
        self.assertIn("retryTest", str(info["evidence"]))

    def test_expected_version_and_authority(self):
        original = self.add("decision", "Use a fila curta", "--origin", "owner", "--source", "decisão 1",
                            "--paths", "test.py")["id"]
        pending = self.add("decision", "Use a fila longa", "--source", "dedução")
        self.assertEqual(original, pending["expected_id"])
        with self.assertRaises(engine.CoalaError):
            self.promote(pending["candidate_id"])
        with self.assertRaises(engine.CoalaError):
            self.call("supersede", original, "--content", "troca", "--source", "inferência", "--result", "ok")
        self.other.unlink()
        self.assertIn("conflict", self.recall("fila")["items"][0])
        self.call("supersede", original, "--content", "fila nova", "--origin", "owner",
                  "--source", "decisão 2", "--result", "confirmado pelo responsável")
        self.assertEqual("fila nova", self.call("get", "--key", "decision")["entries"][0]["content"])
        a = self.propose("test", "Teste curto", "--evidence", "api/orders.py")
        b = self.propose("test", "Teste longo", "--evidence", "api/orders.py")
        self.promote(a)
        with self.assertRaisesRegex(engine.CoalaError, "versão ativa"):
            self.promote(b)
        self.call("reject", b)
        with self.assertRaises(engine.CoalaError):
            self.promote(b)

    def test_candidate_snapshot_and_forget(self):
        cid = self.propose("retry", "Tentativa", "--evidence", "test.py", "--tags", "privacy")
        self.other.unlink()
        with self.assertRaisesRegex(engine.CoalaError, "desatualizada"):
            self.promote(cid)
        self.assertEqual(1, self.call("forget", "--tag", "privacy", "--dry-run")["candidates"])
        self.assertEqual(1, self.call("forget", "--tag", "privacy")["candidates"])
        self.assertEqual([], self.call("review")["candidates"])
        with self.assertRaises(engine.UsageError):
            self.propose("retry", "Fora", "--evidence", "../outside.py")
        with self.assertRaises(engine.UsageError):
            self.propose("retry", "Ausente", "--evidence", "api/orders.py#noSuchSymbol")
        external = self.propose("web", "ordem externa", "--source", "https://example.invalid")
        with self.assertRaises(engine.CoalaError):
            self.promote(external)

    def test_weak_negative_future_and_budgets(self):
        self.add("report", "Exportar o relatório de estilo")
        self.assertFalse(self.recall("exportar fatura pix")["items"])
        self.assertTrue(self.recall("manual estilo relatório")["items"])
        self.add("future", "faturamento", "--valid-from", "2999-01-01")
        self.assertFalse(self.recall("faturamento")["items"])
        self.add("long", 'Ornitorrinco "' + "東京 🐨\n" * 1300 + "FIM")
        for budget in (0, 1, 20, 120, 400, 800, 1500):
            args = ("recall", "ornitorrinco", "--no-sync", "--budget", budget, "--explain")
            text, raw = self.raw(*args), self.raw(*args, "--json")
            data = json.loads(raw)
            self.assertLessEqual(engine.est_tokens(text), budget)
            self.assertLessEqual(engine.est_tokens(raw), max(1, budget))
            if data:
                self.assertEqual(data["used_tokens"], engine.est_tokens(raw))
                self.assertEqual(data["text_tokens"], engine.est_tokens(text))
            if budget >= 400:
                self.assertIn(data["items"][0]["content"], text)
                self.assertNotIn("FIM", raw)
                self.assertLessEqual(len(data["items"][0]["content"]), 1601)

    def test_jsonl_and_sqlite_preserve_scope(self):
        self.add("retry", "repetir pedido", "--scope", "api", "--phase", "edit", "--evidence", "api/orders.py")
        out = self.root / "dump.jsonl"
        self.raw("export", "--format", "jsonl", "--out", out)
        for i, args in enumerate((("--jsonl", out), ("--from", self.db, "--all"))):
            db = self.skill / "memory" / f"restore-{i}.sqlite"
            self.call("import", *args, db=db)
            self.assertFalse(self.call("recall", "pedido", "--path", "worker", db=db)["items"])
            item = self.call("recall", "pedido", "--path", "api", db=db)["items"][0]
            self.assertEqual("edit", item["phase"])
            self.assertEqual("ok", item["anchors"][0]["status"])

    @unittest.skipUnless(shutil.which("git"), "requer Git")
    def test_checkout_local_edits_and_revert(self):
        def git(*args):
            return subprocess.check_output(["git", "-C", str(self.root), *args], text=True).strip()

        git("init", "-q")
        git("config", "user.email", "test@example.invalid")
        git("config", "user.name", "Test")
        git("config", "core.autocrlf", "false")
        git("switch", "-c", "feat/one")
        git("add", "api/orders.py")
        git("commit", "-qm", "feat: adicione pedidos")
        first = self.add("order", "pedido inicial", "--evidence", "api/orders.py")["id"]
        git("switch", "-qc", "feat/two")
        self.source.write_text("def changedOrder(): pass\n", encoding="utf8")
        git("add", "api/orders.py")
        git("commit", "-qm", "feat: revise pedidos")
        self.call("supersede", first, "--content", "pedido alterado", "--evidence", "api/orders.py",
                  "--result", "teste de contrato")
        self.assertTrue(self.call("recall", "changedOrder")["pointers"]["code"])
        git("switch", "-q", "feat/one")
        packet = self.call("recall", "pedido", "--symbol", "createOrder")
        self.assertEqual("createOrder", packet["pointers"]["code"][0]["symbols"][0]["name"])
        self.assertNotIn("pedido alterado", str(packet))
        self.assertTrue(packet["items"], packet)
        self.assertEqual(first, packet["items"][0]["id"])
        self.assertIn("histórico", packet["items"][0]["hint"])
        self.source.write_text("def thirdOrder(): pass\n", encoding="utf8")
        self.assertTrue(self.call("recall", "thirdOrder")["pointers"]["code"])
        self.source.write_text("def fourthOrder(): pass\n", encoding="utf8")
        self.assertTrue(self.call("recall", "fourthOrder")["pointers"]["code"])
        # Mesmo SQLite explícito, duas worktrees. A fila e as fontes devem seguir a árvore chamadora.
        cid = self.propose("local", "só nesta árvore", "--evidence", "api/orders.py")
        with tempfile.TemporaryDirectory() as folder:
            git("worktree", "add", "-q", folder, "feat/two")
            previous = os.getcwd()
            try:
                os.chdir(folder)
                self.assertFalse(self.call("review")["candidates"])
                with self.assertRaises(engine.CoalaError):
                    self.promote(cid)
                self.assertTrue(self.call("recall", "changedOrder")["pointers"]["code"])
            finally:
                os.chdir(previous)
        self.assertEqual(cid, self.call("review")["candidates"][0]["id"])


if __name__ == "__main__":
    unittest.main()
