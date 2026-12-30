"""Pruebas unitarias para Radar de Casos de Uso de IA."""

import tempfile
import unittest
from pathlib import Path

from collector.classifier import classify_use_case, extract_tools
from collector.db import RadarSQLiteDB


class TestRadarIA(unittest.TestCase):
    def test_business_peru_classification(self):
        res = classify_use_case(
            "BCP e Interbank despliegan agentes de IA generativa para atención al cliente en Perú",
            "Los bancos peruanos aceleran la adopción de copilotos con Gemini y RAG en producción.",
            default_scope="peru_latam",
            default_profile="negocio",
        )
        self.assertTrue(res.is_relevant)
        self.assertEqual(res.scope, "peru_latam")
        self.assertEqual(res.industry, "banca_finanzas")
        self.assertIn("Gemini", res.tools)
        self.assertIn("RAG", res.tools)

    def test_technical_agent_classification(self):
        res = classify_use_case(
            "How to build autonomous coding agents with MCP, Python and Claude",
            "Step-by-step architecture tutorial deploying agentic workflows on Cloud Run.",
        )
        self.assertTrue(res.is_relevant)
        self.assertEqual(res.profile, "tecnico")
        self.assertEqual(res.pattern, "agentes")
        self.assertIn("MCP", res.tools)
        self.assertIn("Claude", res.tools)
        self.assertIn("Python", res.tools)

    def test_non_ai_filtered_out(self):
        res = classify_use_case(
            "Resultados del torneo de fútbol local este fin de semana",
            "El equipo ganó 2-0 en el estadio nacional.",
        )
        self.assertFalse(res.is_relevant)

    def test_sqlite_save_and_query(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = RadarSQLiteDB(Path(tmp) / "test.db")
            item = {
                "uid": "abc123",
                "title": "Build RAG agents with Gemini",
                "summary": "Practical guide for enterprise RAG.",
                "excerpt": "Practical guide for enterprise RAG using Vertex AI.",
                "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                "published_at": "2026-12-30T10:00:00+00:00",
                "source_id": "yt_googlecloud",
                "source_name": "Google Cloud Tech",
                "kind": "youtube",
                "scope": "global",
                "language": "en",
                "industry": "desarrollo_software",
                "industry_label": "Software e Ingeniería",
                "pattern": "rag_conocimiento",
                "pattern_label": "RAG y Gestión Documental",
                "profile": "mixto",
                "profile_label": "Mixto (Negocio + Técnico)",
                "tools": extract_tools("Build RAG agents with Gemini and Vertex AI"),
                "thumbnail_url": "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
                "youtube_id": "dQw4w9WgXcQ",
            }
            db.save_items([item], ran_at="2026-12-30T11:00:00+00:00", errors=[], fetched_raw=1)
            found = db.query_items(kind="youtube", tool="Gemini")
            self.assertEqual(len(found), 1)
            self.assertEqual(found[0]["youtube_id"], "dQw4w9WgXcQ")
            stats = db.get_stats()
            self.assertEqual(stats["youtube_count"], 1)


if __name__ == "__main__":
    unittest.main()
