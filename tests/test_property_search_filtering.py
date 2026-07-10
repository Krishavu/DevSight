import pytest
from datetime import datetime, timedelta
from hypothesis import given, strategies as st
from typing import List, Dict, Optional

# Simulating the MongoDB filtering logic implemented in the dashboard API
def apply_search_filters(
    reports: List[Dict], 
    search_repo: Optional[str] = None, 
    start_date: Optional[datetime] = None, 
    end_date: Optional[datetime] = None, 
    severity: Optional[str] = "All"
) -> List[Dict]:
    """
    Simulates the backend query with regex, date bounds, and severity filters.
    """
    filtered = []
    for report in reports:
        # Repository search filter (case-insensitive regex match)
        if search_repo and search_repo.lower() not in report["repository"].lower():
            continue
            
        # Date filters
        if start_date and report["timestamp"] < start_date:
            continue
        if end_date and report["timestamp"] > end_date:
            continue
            
        # Severity filter
        if severity and severity != "All":
            field = f"{severity.lower()}_count"
            if report.get("summary", {}).get(field, 0) <= 0:
                continue
                
        filtered.append(report)
    return filtered

# Strategies
dates_st = st.datetimes(
    min_value=datetime(2020, 1, 1), 
    max_value=datetime(2030, 1, 1)
)

report_st = st.fixed_dictionaries({
    "report_id": st.uuids().map(str),
    "repository": st.text(alphabet="abcdefghijklmnopqrstuvwxyz/", min_size=1, max_size=20),
    "timestamp": dates_st,
    "summary": st.fixed_dictionaries({
        "critical_count": st.integers(min_value=0, max_value=10),
        "high_count": st.integers(min_value=0, max_value=10),
        "medium_count": st.integers(min_value=0, max_value=10),
        "low_count": st.integers(min_value=0, max_value=10),
    })
})

@given(
    st.lists(report_st, min_size=0, max_size=50),
    st.one_of(st.none(), st.text(alphabet="abcdefghijklmnopqrstuvwxyz/", min_size=1, max_size=5)),
    st.one_of(st.none(), dates_st),
    st.one_of(st.none(), dates_st),
    st.sampled_from(["All", "Critical", "High", "Medium", "Low"])
)
def test_dashboard_search_filtering_property(
    reports: List[Dict], 
    search_repo: Optional[str], 
    start_date: Optional[datetime], 
    end_date: Optional[datetime], 
    severity: str
):
    """
    Property 21: Dashboard Search Filtering
    Validates Requirement 9.7: Filter controls for repository, date range, and severity.
    """
    # Ensure start_date <= end_date if both are provided
    if start_date and end_date and start_date > end_date:
        start_date, end_date = end_date, start_date
        
    filtered_reports = apply_search_filters(reports, search_repo, start_date, end_date, severity)
    
    for report in filtered_reports:
        # Property 1: Search match
        if search_repo:
            assert search_repo.lower() in report["repository"].lower()
            
        # Property 2: Date bounds
        if start_date:
            assert report["timestamp"] >= start_date
        if end_date:
            assert report["timestamp"] <= end_date
            
        # Property 3: Severity condition
        if severity != "All":
            field = f"{severity.lower()}_count"
            assert report["summary"][field] > 0

if __name__ == "__main__":
    pytest.main(["-v", __file__])
