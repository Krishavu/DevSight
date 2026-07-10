import pytest
from hypothesis import given, strategies as st
from typing import List, Set, Dict

# Simulating the MongoDB $in filter logic implemented in the dashboard API
def apply_repository_filter(reports: List[Dict[str, str]], authorized_repos: Set[str]) -> List[Dict[str, str]]:
    """
    Simulates the backend query:
    db.reports.find({ "repository": { "$in": authorized_repos } })
    """
    return [report for report in reports if report["repository"] in authorized_repos]

@given(
    st.lists(st.text(min_size=1), min_size=0, max_size=20),
    st.lists(st.text(min_size=1), min_size=0, max_size=20)
)
def test_dashboard_repository_filtering_property(repo_names: List[str], extra_auth_repos: List[str]):
    """
    Property 20: Dashboard Repository Filtering
    Validates Requirement 9.10: Users should only see reports for repositories they have authorized access to.
    """
    # Create a list of mock reports
    reports = [{"report_id": f"id_{i}", "repository": repo} for i, repo in enumerate(repo_names)]
    
    # Randomly select a subset of repos to be authorized
    import random
    if not repo_names and not extra_auth_repos:
        authorized_repos = set()
    else:
        # Some repos from the reports list, some totally random
        sample_size = random.randint(0, len(repo_names))
        authorized_subset = random.sample(repo_names, sample_size)
        authorized_repos = set(authorized_subset + extra_auth_repos)
        
    filtered_reports = apply_repository_filter(reports, authorized_repos)
    
    # Property 1: All filtered reports MUST have a repository in authorized_repos (No unauthorized access)
    for report in filtered_reports:
        assert report["repository"] in authorized_repos
        
    # Property 2: Any report NOT in filtered_reports MUST NOT be in authorized_repos
    filtered_ids = {r["report_id"] for r in filtered_reports}
    for report in reports:
        if report["report_id"] not in filtered_ids:
            assert report["repository"] not in authorized_repos
            
    # Property 3: Total count consistency
    # (If a repo appears multiple times, they all get included or excluded together)
    expected_count = sum(1 for r in reports if r["repository"] in authorized_repos)
    assert len(filtered_reports) == expected_count

if __name__ == "__main__":
    pytest.main(["-v", __file__])
