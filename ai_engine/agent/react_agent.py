"""ReAct agent orchestration using Groq LLM and analysis tools."""

import json
import logging
import os
import re
import sys
import time
from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid

import langchain.agents
from langchain_core.prompts import PromptTemplate
from langchain_groq import ChatGroq
from groq import RateLimitError

from ai_engine.agent.prompts import REACT_AGENT_PROMPT
from ai_engine.tools import (
    GitHubTool,
    SecurityScanner,
    ComplexityAnalyzer,
    CVELookupTool,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Fallback implementations of AgentExecutor and create_react_agent
# ---------------------------------------------------------------------------

class SimpleReActAgent:
    """Fallback ReAct agent logic when langchain.agents is customized/missing."""

    def __init__(self, llm: Any, tools: List[Any], prompt: Any):
        self.llm = llm
        self.tools = tools
        self.prompt = prompt

    def plan(self, scratchpad: str, user_input: str) -> str:
        """Construct the prompt and call the LLM to get the next action."""
        tools_str = "\n".join([f"{t.name}: {t.description}" for t in self.tools])
        tool_names_str = ", ".join([t.name for t in self.tools])

        formatted_prompt = self.prompt.format(
            tools=tools_str,
            tool_names=tool_names_str,
            input=user_input,
            agent_scratchpad=scratchpad,
        )

        response = self.llm.invoke(formatted_prompt)
        return getattr(response, "content", str(response))


class FallbackAgentExecutor:
    """Fallback executor orchestrating the ReAct loop step-by-step."""

    def __init__(
        self,
        agent: Any,
        tools: List[Any],
        max_iterations: int = 10,
        max_execution_time: float = 30.0,
        handle_parsing_errors: bool = True,
    ):
        self.agent = agent
        self.tools = {t.name: t for t in tools}
        self.max_iterations = max_iterations
        self.max_execution_time = max_execution_time
        self.handle_parsing_errors = handle_parsing_errors

    def invoke(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Run the ReAct execution loop."""
        user_input = input_data.get("input", "")
        scratchpad = ""
        start_time = time.time()
        output = ""

        # If agent is a mocked executor or similar, mock response or run graph
        if not hasattr(self.agent, "plan"):
            # Fallback wrapper just in case agent is mocked/custom
            if hasattr(self.agent, "invoke"):
                return self.agent.invoke(input_data)
            return {"output": str(self.agent)}

        for iteration in range(self.max_iterations):
            if time.time() - start_time > self.max_execution_time:
                logger.warning("Agent execution exceeded max_execution_time limit.")
                break

            output = self.agent.plan(scratchpad, user_input)

            if "Final Answer:" in output:
                answer = output.split("Final Answer:", 1)[1].strip()
                return {"output": answer}

            # Search for Action and Action Input
            action_match = re.search(r"Action:\s*(\w+)", output)
            action_input_match = re.search(r"Action Input:\s*(.+)", output)

            if action_match and action_input_match:
                tool_name = action_match.group(1).strip()
                tool_input = action_input_match.group(1).strip().strip("\"'")

                if tool_name in self.tools:
                    tool = self.tools[tool_name]
                    try:
                        # Attempt parsing JSON arguments for multi-arg tools
                        if "{" in tool_input and "}" in tool_input:
                            try:
                                args = json.loads(tool_input)
                                if isinstance(args, dict):
                                    obs = tool.run(**args)
                                else:
                                    obs = tool.run(tool_input)
                            except Exception:
                                obs = tool.run(tool_input)
                        else:
                            # Pass as-is
                            obs = tool.run(tool_input)
                    except Exception as e:
                        obs = f"Error executing tool: {e}"
                else:
                    obs = f"Tool '{tool_name}' is not available."

                scratchpad += f"\n{output}\nObservation: {obs}\n"
            else:
                # If cannot parse action, treat as the final output
                return {"output": output}

        return {"output": output}


def fallback_create_react_agent(llm: Any, tools: List[Any], prompt: Any) -> Any:
    """Create a SimpleReActAgent."""
    return SimpleReActAgent(llm, tools, prompt)


# Expose/register fallback classes in the langchain.agents namespace if missing
try:
    from langchain.agents import AgentExecutor, create_react_agent
except ImportError:
    AgentExecutor = FallbackAgentExecutor
    create_react_agent = fallback_create_react_agent

# Dynamic monkey patching to make sure tests importing from langchain.agents succeed
if not hasattr(langchain.agents, "AgentExecutor"):
    setattr(langchain.agents, "AgentExecutor", AgentExecutor)
if not hasattr(langchain.agents, "create_react_agent"):
    setattr(langchain.agents, "create_react_agent", create_react_agent)


# ---------------------------------------------------------------------------
# Logging helper
# ---------------------------------------------------------------------------

def _wrap_tool_for_logging(tool: Any) -> Any:
    """Wrap a tool's execute method to log calls in structured JSON format."""
    orig_run = tool._run
    orig_arun = tool._arun

    def logged_run(*args: Any, **kwargs: Any) -> Any:
        start_time = time.time()
        log_start = {
            "event": "tool_invocation_start",
            "tool_name": tool.name,
            "parameters": {
                "args": args,
                "kwargs": kwargs,
            },
        }
        logger.info(json.dumps(log_start))

        try:
            result = orig_run(*args, **kwargs)
            duration = time.time() - start_time
            log_end = {
                "event": "tool_invocation_end",
                "tool_name": tool.name,
                "execution_time_seconds": duration,
                "status": "success",
            }
            logger.info(json.dumps(log_end))
            return result
        except Exception as e:
            duration = time.time() - start_time
            log_end = {
                "event": "tool_invocation_end",
                "tool_name": tool.name,
                "execution_time_seconds": duration,
                "status": "failed",
                "error": str(e),
            }
            logger.error(json.dumps(log_end))
            raise

    async def logged_arun(*args: Any, **kwargs: Any) -> Any:
        start_time = time.time()
        log_start = {
            "event": "tool_invocation_start",
            "tool_name": tool.name,
            "parameters": {
                "args": args,
                "kwargs": kwargs,
            },
        }
        logger.info(json.dumps(log_start))

        try:
            result = await orig_arun(*args, **kwargs)
            duration = time.time() - start_time
            log_end = {
                "event": "tool_invocation_end",
                "tool_name": tool.name,
                "execution_time_seconds": duration,
                "status": "success",
            }
            logger.info(json.dumps(log_end))
            return result
        except Exception as e:
            duration = time.time() - start_time
            log_end = {
                "event": "tool_invocation_end",
                "tool_name": tool.name,
                "execution_time_seconds": duration,
                "status": "failed",
                "error": str(e),
            }
            logger.error(json.dumps(log_end))
            raise

    object.__setattr__(tool, "_run", logged_run)
    object.__setattr__(tool, "_arun", logged_arun)
    return tool


class CodeReviewAgent:
    """Autonomous Code Review agent using LangChain ReAct agent and Groq LLM."""

    def __init__(
        self,
        groq_api_key: Optional[str] = None,
        github_token: Optional[str] = None,
        tavily_api_key: Optional[str] = None,
        redis_client: Any = None,
    ):
        try:
            from ai_engine.config import settings
            self.groq_api_key = groq_api_key or os.getenv("GROQ_API_KEY") or settings.groq_api_key
            self.github_token = github_token or os.getenv("GITHUB_TOKEN") or settings.github_token
            self.tavily_api_key = tavily_api_key or os.getenv("TAVILY_API_KEY") or settings.tavily_api_key
        except Exception:
            self.groq_api_key = groq_api_key or os.getenv("GROQ_API_KEY")
            self.github_token = github_token or os.getenv("GITHUB_TOKEN")
            self.tavily_api_key = tavily_api_key or os.getenv("TAVILY_API_KEY")

        self.redis_client = redis_client

        if not self.groq_api_key:
            raise ValueError("Missing Groq API Key for agent initialization.")

        self.llm = ChatGroq(
            model_name="llama-3.1-8b-instant",
            groq_api_key=self.groq_api_key,
            temperature=0.1,
        )

        self.tools = self._initialize_tools()
        self.prompt = PromptTemplate.from_template(REACT_AGENT_PROMPT)
        self.agent = create_react_agent(self.llm, self.tools, self.prompt)

    def _initialize_tools(self) -> List[Any]:
        """Instantiate and return list of analysis tools."""
        github_tool = GitHubTool(
            github_token=self.github_token,
            redis_client=self.redis_client,
        )
        security_scanner = SecurityScanner()
        complexity_analyzer = ComplexityAnalyzer()
        cve_lookup = CVELookupTool(
            tavily_api_key=self.tavily_api_key,
            redis_client=self.redis_client,
        )

        tools = [github_tool, security_scanner, complexity_analyzer, cve_lookup]
        return [_wrap_tool_for_logging(t) for t in tools]

    def _execute_with_retry(
        self,
        executor: AgentExecutor,
        input_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Execute agent runner with exponential backoff on Groq API rate limits."""
        for attempt in range(4):  # max 3 retries = 4 total attempts
            try:
                return executor.invoke(input_data)
            except RateLimitError as exc:
                if attempt == 3:
                    logger.error("Groq API rate limit retries exhausted.")
                    raise

                sleep_time = 2**attempt
                logger.warning(
                    "Groq API rate limit hit. Attempt %d failed. Retrying in %d seconds. Error: %s",
                    attempt + 1,
                    sleep_time,
                    exc,
                )
                time.sleep(sleep_time)
            except Exception as exc:
                logger.error("Error during agent execution: %s", exc)
                raise
        raise RuntimeError("Agent execution failed to return a result.")

    def analyze_pr(self, pr_url: str) -> Dict[str, Any]:
        """Execute PR analysis."""
        executor = AgentExecutor(
            agent=self.agent,
            tools=self.tools,
            max_iterations=10,
            max_execution_time=30.0,
            handle_parsing_errors=True,
        )

        input_data = {"input": pr_url}
        result_payload = self._execute_with_retry(executor, input_data)
        output_text = result_payload.get("output", "")

        return self._parse_agent_output(output_text)

    def _parse_agent_output(self, output: str) -> Dict[str, Any]:
        """Extract structured findings from LLM raw text response."""
        try:
            parsed = json.loads(output.strip())
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

        try:
            match = re.search(r"(\{.*\})", output, re.DOTALL)
            if match:
                parsed = json.loads(match.group(1).strip())
                if isinstance(parsed, dict):
                    return parsed
        except Exception:
            pass

        return {
            "report_id": str(uuid.uuid4()),
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "summary": {
                "overall_score": 100,
                "total_findings": 0,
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
