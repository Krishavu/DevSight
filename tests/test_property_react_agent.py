"""Property tests for ReAct agent report generation.

Property 9 validates Requirement 5.7:
  - When analysis is complete, the agent shall generate a structured Review_Report.
  - The output must always match or be parseable into a valid ReviewReport schema.
"""

import json
from unittest.mock import MagicMock
from hypothesis import given, settings, strategies as st
from ai_engine.agent.react_agent import CodeReviewAgent
from ai_engine.api.models import ReviewReport

# Generate arbitrary text strings
random_text = st.text(
    alphabet=st.characters(blacklist_characters=["{", "}"]),
    min_size=1,
    max_size=100,
)


@st.composite
def generated_report_json(draw):
    """Generate a valid or partially wrapped ReviewReport JSON payload."""
    report_id = draw(st.uuids())
    overall_score = draw(st.integers(min_value=0, max_value=100))
    total_findings = draw(st.integers(min_value=0, max_value=50))
    
    report_dict = {
        "report_id": str(report_id),
        "timestamp": "2026-07-01T12:00:00Z",
        "summary": {
            "overall_score": overall_score,
            "total_findings": total_findings,
            "critical_count": 0,
            "high_count": 0,
            "medium_count": 0,
            "low_count": 0,
        },
        "security_findings": [],
        "complexity_findings": [],
        "bug_patterns": [],
        "cve_matches": [],
        "recommendations": [],
    }
    
    json_str = json.dumps(report_dict)
    
    # Randomly wrap it in markdown or text
    format_type = draw(st.sampled_from(["pure_json", "markdown_code", "wrapped_text"]))
    if format_type == "pure_json":
        return json_str, report_dict
    elif format_type == "markdown_code":
        return f"```json\n{json_str}\n```", report_dict
    else:
        prefix = draw(random_text)
        suffix = draw(random_text)
        return f"{prefix}\n{json_str}\n{suffix}", report_dict


class TestReActAgentReportProperty:
    """Property tests validating that agent results parse into ReviewReport."""

    @given(report_data=generated_report_json())
    @settings(max_examples=40, deadline=None)
    def test_property_agent_report_generation_valid_and_wrapped(self, report_data):
        """Property 9: Parseable LLM outputs always yield valid ReviewReport structure."""
        llm_output, expected_dict = report_data

        # Mock the AgentExecutor run to return our mocked LLM response
        mock_executor = MagicMock()
        mock_executor.invoke.return_value = {"output": llm_output}

        # Initialize agent with a dummy API key
        agent = CodeReviewAgent(groq_api_key="dummy_key")

        # Mock the executor call inside analyze_pr
        results = agent._parse_agent_output(llm_output)

        # Validate that the parsed output conforms to ReviewReport
        validated = ReviewReport.model_validate(results)
        assert validated.report_id == expected_dict["report_id"]
        assert validated.summary.overall_score == expected_dict["summary"]["overall_score"]

    @given(garbage_output=random_text)
    @settings(max_examples=40, deadline=None)
    def test_property_agent_report_generation_garbage_fallback(self, garbage_output):
        """Property 9: Completely non-JSON outputs fall back to a valid ReviewReport template."""
        agent = CodeReviewAgent(groq_api_key="dummy_key")
        results = agent._parse_agent_output(garbage_output)

        # Validate that even fallback output conforms to ReviewReport
        validated = ReviewReport.model_validate(results)
        assert validated.report_id is not None
        assert validated.summary.overall_score == 100
        assert len(validated.security_findings) == 0
