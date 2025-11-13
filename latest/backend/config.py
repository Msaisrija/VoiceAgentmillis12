"""Configuration constants and environment variables"""

import os
from dotenv import load_dotenv

load_dotenv()

# Millis API Configuration
MILLIS_API_URL = "https://api-west.millis.ai:8080"
MILLIS_PRIVATE_KEY = os.getenv("MILLIS_PRIVATE_KEY")
MILLIS_PUBLIC_KEY = os.getenv("MILLIS_PUBLIC_KEY")
AGENT_ID = os.getenv("AGENT_ID")
FROM_PHONE = os.getenv("FROM_PHONE")
FROM_PHONE_US = os.getenv("FROM_PHONE_US")
FROM_PHONE_IN = os.getenv("FROM_PHONE_IN")
# qqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq
# Database Configuration
DB_HOST = os.getenv('DB_HOST')
DB_PORT = os.getenv('DB_PORT', '3306')
DB_NAME = os.getenv('DB_NAME')
DB_USER = os.getenv('DB_USER')
DB_PASSWORD = os.getenv('DB_PASSWORD')
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')

# OpenAI Client (will be initialized in app.py)
# openai_client = OpenAI(api_key=OPENAI_API_KEY)

