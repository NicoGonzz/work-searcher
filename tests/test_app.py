import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError
from unittest.mock import MagicMock, Mock, patch

from ddgs.exceptions import DDGSException
from docx import Document

import app


class SearchAppTests(unittest.TestCase):
    def test_build_search_input_trims_and_limits_user_request(self) -> None:
        self.assertEqual(
            app.build_search_input("  React developer remote  "),
            "React developer remote",
        )
        with self.assertRaises(ValueError):
            app.build_search_input("x" * (app.MAX_QUERY_LENGTH + 1))

    def test_build_search_input_rejects_empty_request(self) -> None:
        with self.assertRaises(ValueError):
            app.build_search_input("   ")

    def test_extract_resume_text_reads_utf8_text_files(self) -> None:
        self.assertEqual(
            app.extract_resume_text("resume.txt", b"Registered nurse, 5 years"),
            "Registered nurse, 5 years",
        )

    def test_extract_resume_text_reads_docx_paragraphs_and_tables(self) -> None:
        document = Document()
        document.add_paragraph("Registered nurse")
        document.add_table(rows=1, cols=1).cell(0, 0).text = "Patient care"
        file_content = io.BytesIO()
        document.save(file_content)

        text = app.extract_resume_text("resume.docx", file_content.getvalue())

        self.assertIn("Registered nurse", text)
        self.assertIn("Patient care", text)

    def test_extract_resume_text_rejects_unsupported_and_oversized_files(self) -> None:
        with self.assertRaisesRegex(ValueError, "PDF, DOCX, or UTF-8 TXT"):
            app.extract_resume_text("resume.rtf", b"Resume")
        with self.assertRaisesRegex(ValueError, "5 MB or smaller"):
            app.extract_resume_text(
                "resume.txt", b"x" * (app.MAX_CV_FILE_BYTES + 1)
            )

    def test_profile_search_query_includes_location_and_stretch_roles(self) -> None:
        query = app.build_profile_search_query(
            profession="Registered nurse",
            country="Colombia",
            city="Medellin",
            years_experience="2 years",
            education="Nursing degree",
            skills="Patient care",
            certifications="",
            target_roles="Nurse",
            include_stretch_roles=True,
            additional_preferences="Day shift",
        )

        self.assertIn("Location: Medellin, Colombia", query)
        self.assertIn("Include suitable roles", query)
        self.assertIn("Day shift", query)

    def test_profile_search_query_requires_profession_and_country(self) -> None:
        profile = {
            "profession": "Teacher",
            "country": "Colombia",
            "city": "Bogota",
            "years_experience": "",
            "education": "",
            "skills": "",
            "certifications": "",
            "target_roles": "",
            "include_stretch_roles": False,
            "additional_preferences": "",
        }
        with self.assertRaisesRegex(ValueError, "profession or job title"):
            app.build_profile_search_query(**{**profile, "profession": ""})
        with self.assertRaisesRegex(ValueError, "country"):
            app.build_profile_search_query(**{**profile, "country": ""})

    def test_resume_analysis_uses_ollama_and_validates_stretch_roles(self) -> None:
        analysis = {
            "professional_summary": "Registered nurse with hospital experience.",
            "suggested_profession": "Registered nurse",
            "years_experience": "3 years",
            "education": "Nursing degree",
            "skills": ["Patient care"],
            "certifications": [],
            "target_roles": ["Registered nurse"],
            "stretch_roles": [
                {
                    "role": "Nurse supervisor",
                    "possible_gaps": ["Leadership experience"],
                }
            ],
        }
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(
            {"message": {"content": json.dumps(analysis)}}
        ).encode()

        with patch("app.urlopen", return_value=response) as urlopen:
            result = app.analyze_resume_with_ollama(
                "Registered nurse, 3 years", "qwen2.5:3b", "http://localhost:11434"
            )

        self.assertEqual(result, analysis)
        payload = json.loads(urlopen.call_args.args[0].data)
        self.assertEqual(payload["format"], "json")
        self.assertEqual(
            payload["options"]["num_predict"],
            app.LOCAL_CV_ANALYSIS_OUTPUT_TOKENS,
        )
        self.assertIn("Registered nurse, 3 years", payload["messages"][1]["content"])

    def test_resume_analyzer_factory_uses_ollama_adapter(self) -> None:
        analyzer = app.create_resume_analyzer(
            "ollama",
            "qwen2.5:3b",
            "http://localhost:11434",
        )
        analysis = {
            "professional_summary": "Accountant",
            "suggested_profession": "Accountant",
            "years_experience": "Unknown",
            "education": "Unknown",
            "skills": [],
            "certifications": [],
            "target_roles": [],
            "stretch_roles": [],
        }

        with patch("app.analyze_resume_with_ollama", return_value=analysis) as analyze:
            self.assertEqual(analyzer.analyze_resume("Resume text"), analysis)

        analyze.assert_called_once_with(
            "Resume text",
            "qwen2.5:3b",
            "http://localhost:11434",
        )

    def test_resume_analyzer_factory_rejects_unavailable_providers(self) -> None:
        with self.assertRaisesRegex(ValueError, "Currently supported: ollama"):
            app.create_resume_analyzer(
                "copilot",
                "qwen2.5:3b",
                "http://localhost:11434",
            )

    def test_missing_ollama_model_error_includes_install_command(self) -> None:
        error = HTTPError(
            "http://localhost:11434/api/chat",
            404,
            "Not Found",
            None,
            io.BytesIO(b'{"error":"model \'qwen2.5:3b\' not found"}'),
        )

        with patch("app.urlopen", side_effect=error):
            with self.assertRaisesRegex(RuntimeError, r"ollama pull qwen2.5:3b"):
                app.call_ollama(
                    [{"role": "user", "content": "Analyze this resume"}],
                    "qwen2.5:3b",
                    "http://localhost:11434",
                    app.LOCAL_CV_ANALYSIS_OUTPUT_TOKENS,
                    response_format="json",
                )

    def test_local_queries_preserve_any_requested_career_and_location(self) -> None:
        self.assertEqual(
            app.build_local_search_queries("Nurse in Medellin"),
            [
                "Nurse in Medellin",
                "Nurse in Medellin job openings",
            ],
        )

    def test_search_jobs_uses_fixed_model_and_search_budget(self) -> None:
        client = Mock()
        client.responses.create.return_value.output_text = "Results with citations"
        query = "Registered nurse in Medellin, day shift"

        report = app.search_jobs(client, query)

        self.assertEqual(report, "Results with citations")
        kwargs = client.responses.create.call_args.kwargs
        self.assertEqual(kwargs["input"], query)
        self.assertIn(
            "technology/software or invent candidate qualifications",
            kwargs["instructions"],
        )
        self.assertEqual(kwargs["model"], "gpt-6-luna")
        self.assertEqual(
            kwargs["tools"],
            [
                {
                    "type": "web_search",
                    "search_context_size": app.OPENAI_SEARCH_CONTEXT_SIZE,
                }
            ],
        )
        self.assertEqual(kwargs["tool_choice"], "required")
        self.assertEqual(kwargs["max_output_tokens"], app.OPENAI_MAX_OUTPUT_TOKENS)
        self.assertEqual(kwargs["max_tool_calls"], app.OPENAI_MAX_TOOL_CALLS)
        self.assertEqual(kwargs["reasoning"], {"effort": "low"})
        self.assertEqual(app.OPENAI_MAX_TOOL_CALLS, 12)
        self.assertEqual(app.OPENAI_MAX_OUTPUT_TOKENS, 6000)
        self.assertEqual(app.OPENAI_SEARCH_CONTEXT_SIZE, "medium")

    def test_search_jobs_extracts_text_from_response_output_items(self) -> None:
        client = Mock()
        client.responses.create.return_value = SimpleNamespace(
            output_text="",
            output=[
                SimpleNamespace(
                    type="message",
                    role="assistant",
                    content=[
                        SimpleNamespace(
                            type="output_text",
                            text="Report recovered from output items",
                        )
                    ],
                )
            ],
        )

        report = app.search_jobs(client, "Teacher in Colombia")

        self.assertEqual(report, "Report recovered from output items")

    def test_search_jobs_rejects_empty_model_response(self) -> None:
        client = Mock()
        client.responses.create.return_value = SimpleNamespace(
            output_text="  ",
            output=[],
            status="incomplete",
            incomplete_details=SimpleNamespace(reason="max_tool_calls"),
            id="resp_test",
        )

        with self.assertRaisesRegex(
            RuntimeError,
            r"status=incomplete; reason=max_tool_calls.*response_id=resp_test",
        ):
            app.search_jobs(client, "Software engineer remote")

    def test_local_search_uses_yahoo_week_filter_and_deduplicates(self) -> None:
        first_result = {
            "title": "Job listing",
            "href": "https://example.com/job",
            "body": "Remote role",
        }
        with patch("app.DDGS") as ddgs:
            ddgs.return_value.text.side_effect = [
                [
                    first_result,
                    {
                        "title": "BairesDev Software Engineer",
                        "href": "https://bairesdev.com/jobs",
                        "body": "Remote job",
                    },
                ],
                [
                    first_result,
                    {
                        "title": "Another job",
                        "href": "https://example.org/job",
                        "body": "Role in Colombia",
                    },
                ],
            ]

            results = app.search_local_web("Software engineer remote")

        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["url"], "https://example.com/job")
        calls = ddgs.return_value.text.call_args_list
        self.assertEqual(len(calls), 2)
        for call in calls:
            self.assertEqual(call.kwargs["backend"], "yahoo")
            self.assertEqual(call.kwargs["region"], "wt-wt")
            self.assertEqual(call.kwargs["timelimit"], "w")
            self.assertEqual(call.kwargs["max_results"], app.LOCAL_RESULTS_PER_QUERY)

    def test_local_search_continues_when_one_query_has_no_results(self) -> None:
        with patch("app.DDGS") as ddgs:
            ddgs.return_value.text.side_effect = [
                DDGSException("No results found"),
                [
                    {
                        "title": "Job listing",
                        "href": "https://example.com/job",
                        "body": "Open role",
                    }
                ],
            ]

            results = app.search_local_web("Software engineer remote")

        self.assertEqual(len(results), 1)

    def test_ollama_summary_uses_local_endpoint_and_output_limit(self) -> None:
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(
            {"message": {"content": "Local summary"}}
        ).encode()

        with patch("app.urlopen", return_value=response) as urlopen:
            report = app.summarize_locally(
                "Software engineer remote",
                [
                    {
                        "title": "Job listing",
                        "url": "https://example.com/job",
                        "snippet": "Remote role",
                    }
                ],
                "qwen2.5:3b",
                "http://localhost:11434/",
            )

        self.assertEqual(report, "Local summary")
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "http://localhost:11434/api/chat")
        payload = json.loads(request.data)
        self.assertEqual(payload["options"]["num_predict"], app.LOCAL_OUTPUT_TOKENS)
        self.assertIn("https://example.com/job", payload["messages"][1]["content"])

    def test_local_search_skips_model_when_no_results_are_found(self) -> None:
        with (
            patch("app.search_local_web", return_value=[]),
            patch("app.summarize_locally") as summarize_locally,
        ):
            report, results = app.search_jobs_locally(
                "Software engineer remote", "qwen2.5:3b", "http://localhost:11434"
            )

        self.assertIn("found no recent results", report)
        self.assertEqual(results, [])
        summarize_locally.assert_not_called()

    def test_save_report_includes_sources(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(app, "REPORTS_DIR", Path(temp_dir)):
                report_path = app.save_report(
                    "Software engineer remote",
                    "Local summary",
                    [
                        {
                            "title": "Job listing",
                            "url": "https://example.com/job",
                            "snippet": "Open role",
                        }
                    ],
                )

            contents = report_path.read_text(encoding="utf-8")

        self.assertIn("Software engineer remote", contents)
        self.assertIn("Local summary", contents)
        self.assertIn("https://example.com/job", contents)


if __name__ == "__main__":
    unittest.main()
