
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Set UTF-8 encoding for console output (Windows compatibility)
if sys.platform == 'win32' and not hasattr(sys.stdout, 'buffer'):
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# Load environment variables from .env file
# Check both booking folder and parent appointment folder
env_paths = [
    Path(__file__).parent / ".env",  # booking/.env
    Path(__file__).parent.parent / ".env",  # appointment/.env
]

for env_path in env_paths:
    if env_path.exists():
        print(f"[CONFIG] Loading .env from: {env_path}")
        load_dotenv(env_path)
        break
else:
    print("[CONFIG] Warning: .env file not found, using environment variables")
    load_dotenv()  # Fallback to system env vars

# Google API Configuration
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")
if not GOOGLE_API_KEY:
    print("[CONFIG] Warning: GOOGLE_API_KEY not found in environment variables")

# Model configuration
DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "gemini-2.5-flash")
DEFAULT_TEMPERATURE = float(os.getenv("DEFAULT_TEMPERATURE", "0.3"))

# Assistant configuration (must be set in environment)
ASSISTANT_ID = os.getenv("ASSISTANT_ID")
DEFAULT_DURATION_MINUTES = int(os.getenv("DEFAULT_DURATION_MINUTES", "30"))
DEFAULT_TIMEZONE = os.getenv("DEFAULT_TIMEZONE", "Asia/Kolkata")

# Validate required assistant ID
if not ASSISTANT_ID:
    raise ValueError("ASSISTANT_ID environment variable is required")

# Backend API configuration (must be set in environment)
APPOINTMENT_BACKEND_URL = os.getenv("APPOINTMENT_BACKEND_URL")
USER_BACKEND_URL = os.getenv("USER_BACKEND_URL")

# Validate required URLs
if not APPOINTMENT_BACKEND_URL:
    raise ValueError("APPOINTMENT_BACKEND_URL environment variable is required")
if not USER_BACKEND_URL:
    raise ValueError("USER_BACKEND_URL environment variable is required")

# Debug: Show which URLs are being used
print(f"[CONFIG] Appointment Backend: {APPOINTMENT_BACKEND_URL}")
print(f"[CONFIG] User Backend: {USER_BACKEND_URL}")

# Streamlit UI configuration
STREAMLIT_TITLE = "AI Booking Assistant"
STREAMLIT_ICON = "robot"
STREAMLIT_LAYOUT = "centered"

# Validation constants
MIN_BOOKING_ADVANCE_HOURS = 1
MAX_BOOKING_ADVANCE_DAYS = 180
BUSINESS_HOURS_START = 9  # 9 AM
BUSINESS_HOURS_END = 18   # 6 PM

# Print startup message
if GOOGLE_API_KEY:
    print("[CONFIG] Configuration loaded successfully")

print(f"🔧 Single Agent Pipeline Configuration Loaded")
print(f"   🤖 Model: {DEFAULT_MODEL}")
print(f"   🌡️ Temperature: {DEFAULT_TEMPERATURE}")
print(f"   🆔 Assistant ID: {ASSISTANT_ID}")
print(f"   ⏱️ Default Duration: {DEFAULT_DURATION_MINUTES} minutes")
print(f"   🌍 Timezone: {DEFAULT_TIMEZONE}")