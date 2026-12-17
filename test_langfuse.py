
from dotenv import load_dotenv
from langfuse import get_client

# Load environment variables from .env
load_dotenv(override=True)

# Connect to Langfuse
lf = get_client()

# Create first test trace
with lf.start_as_current_observation(
    as_type="span",
    name="Smart-Grocery-Test-Trace",
    input={"agent": "planner_agent"},
) as span:
    span.update(
        output={
            "status": "success",
            "message": "First trace received",
        }
    )

# Send trace to Langfuse Cloud
lf.flush()

print("Test trace sent to Langfuse!")
