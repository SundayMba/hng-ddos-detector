import requests
from utils import utc_now_iso


class SlackNotifier:
    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url

    def send(self, title: str, fields: dict):
        if not self.webhook_url or "PASTE_YOUR" in self.webhook_url:
            return

        text_lines = [title]
        for key, value in fields.items():
            text_lines.append(f"{key}: {value}")
        text_lines.append(f"timestamp: {utc_now_iso()}")

        try:
            requests.post(self.webhook_url, json={"text": "\n".join(text_lines)}, timeout=5)
        except Exception as exc:
            print(f"Slack notification failed: {exc}", flush=True)
