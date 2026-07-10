"""CVE lookup tool with Tavily integration and Redis caching."""

import hashlib
import json
import logging
import os
import re
from typing import Any, Dict, List, Optional

import requests
from pydantic import BaseModel, Field

try:
    from langchain.tools import BaseTool
    from pydantic import PrivateAttr

    def _private_attr(default: Any = None) -> Any:
        return PrivateAttr(default=default)

except ModuleNotFoundError:
    class BaseTool:
        """Minimal fallback for environments without LangChain installed."""

        def __init__(self, **kwargs: Any):
            for key, value in kwargs.items():
                setattr(self, key, value)

    def _private_attr(default: Any = None) -> Any:
        return default

logger = logging.getLogger(__name__)


class CVELookupInput(BaseModel):
    """Input model for CVE lookup."""
    package_name: str = Field(..., description="The name of the package/dependency to search CVEs for")
    version: str = Field(..., description="The version of the package/dependency")


class CVELookupTool(BaseTool):
    """Search CVE databases via Tavily API and cache results in Redis."""

    name: str = "cve_lookup"
    description: str = (
        "Search CVE databases via Tavily API for vulnerability information on a package and version."
    )
    args_schema: type[BaseModel] = CVELookupInput

    _tavily_api_key: Optional[str] = _private_attr(default=None)
    _redis_client: Any = _private_attr(default=None)
    _session: requests.Session = _private_attr()

    def __init__(
        self,
        tavily_api_key: Optional[str] = None,
        redis_client: Any = None,
        session: Optional[requests.Session] = None,
        **kwargs: Any,
    ):
        super().__init__(**kwargs)
        # Import config settings inside to avoid circular imports
        if tavily_api_key is not None:
            object.__setattr__(self, "_tavily_api_key", tavily_api_key)
        else:
            try:
                from ai_engine.config import settings
                object.__setattr__(self, "_tavily_api_key", os.getenv("TAVILY_API_KEY") or settings.tavily_api_key)
            except Exception:
                object.__setattr__(self, "_tavily_api_key", os.getenv("TAVILY_API_KEY"))

        object.__setattr__(self, "_redis_client", redis_client)
        object.__setattr__(self, "_session", session or requests.Session())

    def _run(self, package_name: str, version: str) -> List[Dict[str, Any]]:
        """Run CVE lookup for the given package and version."""
        # 1. Check Redis cache first
        cache_key = f"cve:{package_name}:{version}"
        if self._redis_client:
            try:
                cached_data = self._redis_client.get(cache_key)
                if cached_data:
                    # In python redis decode_responses=True handles decoding, but be safe
                    if isinstance(cached_data, bytes):
                        cached_data = cached_data.decode("utf-8")
                    logger.info("CVE cache hit for %s@%s", package_name, version)
                    return json.loads(cached_data)
            except Exception as e:
                logger.warning("Error querying Redis cache for CVE lookup: %s", e)

        # 2. Build search query
        query = f"CVE vulnerability security advisory {package_name} {version}"

        # 3. Query Tavily API
        if not self._tavily_api_key:
            logger.warning("Tavily API key is missing. Skipping CVE lookup.")
            return []

        try:
            url = "https://api.tavily.com/search"
            payload = {
                "api_key": self._tavily_api_key,
                "query": query,
                "search_depth": "basic",
                "include_answer": False,
                "include_raw_content": False,
                "max_results": 5,
            }
            response = self._session.post(url, json=payload, timeout=10)
            if response.status_code != 200:
                logger.warning(
                    "Tavily search API returned status code %d: %s",
                    response.status_code,
                    response.text,
                )
                return []
            
            data = response.json()
            search_results = data.get("results", [])
        except Exception as e:
            logger.error("Error querying Tavily API for CVE lookup: %s", e)
            return []

        # 4. Parse results to extract CVEs, descriptions, CVSS scores, and URLs
        cve_matches = self._parse_tavily_results(search_results, package_name, version)

        # 5. Cache results in Redis with 24-hour TTL (86400 seconds)
        if self._redis_client:
            try:
                self._redis_client.setex(cache_key, 86400, json.dumps(cve_matches))
                logger.info("CVE results cached for %s@%s", package_name, version)
            except Exception as e:
                logger.warning("Failed to write to Redis cache for CVE lookup: %s", e)

        return cve_matches

    async def _arun(self, package_name: str, version: str) -> List[Dict[str, Any]]:
        """Async wrapper required by BaseTool."""
        return self._run(package_name, version)

    def _parse_tavily_results(
        self,
        results: List[Dict[str, Any]],
        package_name: str,
        version: str,
    ) -> List[Dict[str, Any]]:
        """Parse search results to extract CVE details, descriptions, and scores."""
        cve_matches = []
        seen_cves = set()

        for item in results:
            content = item.get("content", "")
            title = item.get("title", "")
            url = item.get("url", "")

            combined_text = f"{title}\n{content}"

            # Regex to find CVE IDs: e.g. CVE-2021-3449
            cve_ids = re.findall(r"\bCVE-\d{4}-\d{4,7}\b", combined_text, re.IGNORECASE)

            for cve_id_raw in cve_ids:
                cve_id = cve_id_raw.upper()
                if cve_id in seen_cves:
                    continue
                seen_cves.add(cve_id)

                # Set description to content or title
                description = content or title or f"Vulnerability in {package_name} {version}"

                # Regex to extract CVSS scores
                cvss_patterns = [
                    r"(?i)cvss\s*(?:v[23])?\s*(?:score|base\s+score)?[:\s-]*([0-9]+(?:\.[0-9]+)?)",
                    r"(?i)score[:\s-]*([0-9]+(?:\.[0-9]+)?)",
                    r"\b([0-9]\.[0-9])\b",
                ]

                cvss_score = 0.0
                for pattern in cvss_patterns:
                    match = re.search(pattern, combined_text)
                    if match:
                        try:
                            score = float(match.group(1))
                            if 0.0 <= score <= 10.0:
                                cvss_score = score
                                break
                        except ValueError:
                            continue

                cve_matches.append({
                    "package": package_name,
                    "version": version,
                    "cve_id": cve_id,
                    "cvss_score": cvss_score,
                    "description": description,
                    "url": url,
                })

        # Sort by CVSS score descending
        cve_matches.sort(key=lambda x: x["cvss_score"], reverse=True)

        # Limit to top 5 results
        return cve_matches[:5]
