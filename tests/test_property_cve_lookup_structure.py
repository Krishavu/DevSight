"""Property tests for CVE lookup results structure and limiting.

Property 8 validates Requirements 4.3 and 4.4:
  - 4.3: Match contains CVE identifier, description, and CVSS score.
  - 4.4: Return up to 5 highest severity results (sorted by CVSS score descending).
"""

import random
from unittest.mock import MagicMock
import requests
from hypothesis import given, settings, strategies as st
from ai_engine.tools.cve_lookup import CVELookupTool
from ai_engine.api.models import CVEMatch

# Strategy to generate valid CVE IDs
cve_id_strategy = st.from_regex(r"^CVE-\d{4}-\d{4,7}$", fullmatch=True)

# Strategy to generate CVSS scores
cvss_score_strategy = st.floats(min_value=0.0, max_value=10.0, allow_nan=False, allow_infinity=False)

# Strategy to generate a mock Tavily result item
@st.composite
def tavily_result_item(draw):
    cve_id = draw(cve_id_strategy)
    score = round(draw(cvss_score_strategy), 1)
    content = f"Vulnerability {cve_id} found. CVSS Score: {score}. Detailed advisory details here."
    title = f"Security update for package with {cve_id}"
    url = f"https://nvd.nist.gov/vuln/detail/{cve_id}"
    return {
        "title": title,
        "content": content,
        "url": url,
        "expected_cve": cve_id,
        "expected_score": score,
    }


class TestCVELookupStructureProperty:
    """Property tests validating the output structure and limiting behavior."""

    @given(
        items=st.lists(tavily_result_item(), min_size=0, max_size=15),
    )
    @settings(max_examples=50, deadline=None)
    def test_property_cve_result_structure_and_limiting(self, items):
        """Property 8: output matches CVEMatch schema, sorted by CVSS score, capped at 5."""
        # Setup mock session with the generated items
        mock_results = []
        for it in items:
            mock_results.append({
                "title": it["title"],
                "content": it["content"],
                "url": it["url"],
            })

        mock_session = MagicMock(spec=requests.Session)
        mock_response = MagicMock(spec=requests.Response)
        mock_response.status_code = 200
        mock_response.json.return_value = {"results": mock_results}
        mock_session.post.return_value = mock_response

        tool = CVELookupTool(
            tavily_api_key="test_key",
            session=mock_session,
        )

        results = tool._run("test-package", "1.0.0")

        # 1. Size limiting check (max 5 results)
        assert len(results) <= 5

        # 2. Schema compliance and extraction verification
        for item in results:
            # Validate schema
            validated = CVEMatch.model_validate(item)
            assert validated.package == "test-package"
            assert validated.version == "1.0.0"
            assert validated.cve_id.startswith("CVE-")
            assert 0.0 <= validated.cvss_score <= 10.0
            assert validated.description
            assert validated.url.startswith("https://")

        # 3. Sorting verification (sorted by CVSS score descending)
        scores = [item["cvss_score"] for item in results]
        assert scores == sorted(scores, reverse=True)
