"""Connects the lab to Wazuh's official Docker setup.
  python wazuh/setup_wazuh.py PATH_TO/wazuh-docker/single-node
Safe to run twice. It adds one block to Wazuh's config and writes one override file.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MARK = "<!-- northgate-bank -->"
BLOCK = f"""
{MARK}
<ossec_config>
  <localfile>
    <log_format>json</log_format>
    <location>/var/log/northgate/bank.jsonl</location>
  </localfile>
</ossec_config>
"""


def override(lab):
    logs, rules = (lab / "logs").as_posix(), (lab / "wazuh/northgate_rules.xml").as_posix()
    return f"""# Written by setup_wazuh.py. Keeps Wazuh on this computer only.
services:
  wazuh.manager:
    ports: !override
      - "127.0.0.1:55000:55000"
    volumes:
      - "{logs}:/var/log/northgate:ro"
      - "{rules}:/wazuh-config-mount/etc/rules/northgate_rules.xml:ro"
  wazuh.indexer:
    ports: !override
      - "127.0.0.1:9200:9200"
  wazuh.dashboard:
    ports: !override
      - "127.0.0.1:8443:5601"
"""


def main(target):
    config = target / "config/wazuh_cluster/wazuh_manager.conf"
    if not config.exists():
        sys.exit(f"Can't find {config}. Point me at wazuh-docker/single-node.")
    text = config.read_text(encoding="utf-8")
    if MARK not in text:
        with config.open("w", encoding="utf-8", newline="\n") as f:  # Wazuh runs on Linux
            f.write(text.rstrip() + "\n" + BLOCK)
    log = HERE.parent / "logs/bank.jsonl"
    log.parent.mkdir(exist_ok=True)
    log.touch()  # Wazuh needs the file to exist when it starts
    (target / "docker-compose.override.yml").write_text(override(HERE.parent), encoding="utf-8")
    print("Done. Now start Wazuh from", target)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve() if len(sys.argv) == 2 else sys.exit(__doc__))
