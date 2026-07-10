import os
import time
from dotenv import load_dotenv
from ai_engine.tools.cve_lookup import CVELookupTool

# Load API keys
load_dotenv()

print("--- Running DevSight CVE Lookup Tool ---")
if not os.getenv("TAVILY_API_KEY"):
    print("❌ ERROR: TAVILY_API_KEY not found in .env file! The API call will fail.")
    exit()

tool = CVELookupTool()

package = "log4j"
version = "2.14.1" # The version vulnerable to Log4Shell

print(f"\n🔍 First Run: Searching Tavily API for {package} v{version}...")
start_time = time.time()
try:
    results = tool._run(package_name=package, version=version)
    first_run_time = time.time() - start_time

    if results:
        print(f"✅ SUCCESS! Found {len(results)} CVEs (Should be capped at 5).")
        for cve in results:
            print(f"   🚨 {cve.get('cve_id', 'UNKNOWN')} | CVSS: {cve.get('cvss_score', 'N/A')} | {cve.get('description', '')[:75]}...")
    else:
        print("⚠️ No results found. (Check your internet connection and API key).")
except Exception as e:
    print(f"❌ Error during First Run: {e}")
    first_run_time = 0

print(f"⏱️ First run took: {first_run_time:.2f} seconds")

# Test the Redis Cache
print("\n🔍 Second Run: Searching again to test Redis Cache...")
start_time = time.time()
try:
    cached_results = tool._run(package_name=package, version=version)
    second_run_time = time.time() - start_time
    
    print(f"⏱️ Second run took: {second_run_time:.4f} seconds")
    
    if second_run_time < (first_run_time / 2):
        print("✅ SUCCESS! Redis Cache is working perfectly (Lightning fast!).")
    else:
        print("⚠️ Redis Cache might not be connected properly, it took too long.")
except Exception as e:
    print(f"❌ Error during Second Run: {e}")