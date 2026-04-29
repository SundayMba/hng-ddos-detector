import threading
import yaml
import uvicorn
from audit import AuditLogger
from baseline import BaselineEngine
from blocker import IptablesBlocker
from dashboard import app
from detector import DetectionEngine
from monitor import LogMonitor
from notifier import SlackNotifier
from unbanner import Unbanner


def load_config():
    with open("config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


if __name__ == "__main__":
    config = load_config()
    audit = AuditLogger(config["audit_log_file"])
    notifier = SlackNotifier(config["slack_webhook_url"])
    blocker = IptablesBlocker(config, audit, notifier)
    baseline = BaselineEngine(config, audit)
    detector = DetectionEngine(config, blocker, audit, notifier)
    monitor = LogMonitor(config, baseline, detector)
    unbanner = Unbanner(blocker)

    threading.Thread(target=monitor.run_forever, daemon=True).start()
    threading.Thread(target=unbanner.run_forever, daemon=True).start()

    uvicorn.run(app, host=config["dashboard"]["host"], port=config["dashboard"]["port"])
