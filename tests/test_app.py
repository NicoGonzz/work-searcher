import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

from ddgs.exceptions import DDGSException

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
        self.assertEqual(kwargs["reasoning"], {"effort": "medium"})

    def test_search_jobs_rejects_empty_model_response(self) -> None:
        client = Mock()
        client.responses.create.return_value.output_text = "  "

        with self.assertRaises(RuntimeError):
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
