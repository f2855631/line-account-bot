import os
import sys

# 在 import src.* 之前先放好假的環境變數 (config.py 於 import 時就會讀取)
os.environ.setdefault("LINE_CHANNEL_ACCESS_TOKEN", "test-token")
os.environ.setdefault("LINE_CHANNEL_SECRET", "test-secret")
os.environ.setdefault("GEMINI_API_KEY", "test-key")
os.environ.setdefault("LIFF_ID", "1234567890-abcdefgh")
os.environ.pop("DISABLE_AUTH", None)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
