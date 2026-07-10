import os
import json
from dotenv import load_dotenv
from ai_engine.agent.react_agent import CodeReviewAgent

# Load API keys (Groq, GitHub, Tavily)
load_dotenv()

print("--- Booting DevSight Autonomous AI Agent ---")
if not os.getenv("GROQ_API_KEY"):
    print("❌ ERROR: GROQ_API_KEY not found in .env file! The AI cannot think without it.")
    exit()

# Initialize the Agent
agent = CodeReviewAgent()
test_pr = "https://github.com/octocat/Hello-World/pull/1"

print(f"\n🧠 Agent is analyzing PR: {test_pr}")
print("⏳ Please wait 10-30 seconds. The AI is actively reading code, checking vulnerabilities, and writing a report...\n")

try:
    # Trigger the full ReAct loop
    report = agent.analyze_pr(test_pr)
    
    print("✅ SUCCESS! The AI has finished its review.")
    print("\n" + "="*50)
    print("             FINAL AI CODE REVIEW")
    print("="*50)
    
    # Print the structured JSON output
    print(json.dumps(report, indent=2))
    
except Exception as e:
    print(f"\n❌ Error during Agent execution: {e}")