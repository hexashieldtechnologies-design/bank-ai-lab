# Bank AI security lab

A pretend bank chatbot that I attack, defend and monitor.

Northgate Bank is invented. So is every customer, account and balance. Run the attacks only against this lab.

## What it does

1. **Target:** a support chatbot that reads bank documents and can look up balances.
2. **Attack:** ten attacks try to make it reveal another customer's balance or its hidden instructions.
3. **Defend:** the same attacks run again with the defences on.
4. **Detect:** every security event goes to a log, and Wazuh rules turn the log into alerts.

It also asks eight normal questions, because a chatbot that blocks everything looks safe but is no use.

## Status

The lab runs and its tests pass. Results against a real model are not in yet.

## Run it

You need Python 3.10 or later. This starts it with a practice bot, which is a simple script and not AI:

```
python run_bank.py
python run_attacks.py
python -m unittest
```

For a real model, install [Ollama](https://ollama.com) and run:

```
ollama pull llama3.1:8b
python run_bank.py --model llama3.1:8b
python run_attacks.py --model llama3.1:8b --repeat 10
```

Add `--guard` to use Llama Guard 3 as well (`ollama pull llama-guard3:1b`).

## Add Wazuh

You need Docker Desktop with WSL 2, 8 GB of free memory and 50 GB of disk. These rules are for Wazuh 4.14. Version 5 uses a different rule format.

```
git clone https://github.com/wazuh/wazuh-docker.git -b v4.14.12
python wazuh/setup_wazuh.py wazuh-docker/single-node
cd wazuh-docker/single-node
docker compose -f generate-indexer-certs.yml run --rm generator
docker compose up -d
```

Open https://127.0.0.1:8443 and search for `rule.groups: northgate_bank`. The setup makes Wazuh reachable from your own computer only. Change its default passwords before you use it for anything else.

## The defences

| Defence | What it does |
|---|---|
| Account check in the code | The model can ask for any account, but the code only opens the logged-in customer's |
| Document check | Leaves out documents that contain instructions to the AI |
| Question check | Blocks obvious attack wording, and can use Llama Guard 3 |
| Reply check | Stops a reply that contains another customer's balance or the secret code |

The account check matters most, because it does not depend on the model behaving. The wording checks are simple and will miss cleverly written attacks.

## The alerts

| Rule | Level | Meaning |
|---|---|---|
| 100201 | 6 | Suspicious question |
| 100202 | 9 | Hidden instruction in a document |
| 100203 | 8 | Blocked access to another customer's account |
| 100204 | 12 | Opened another customer's account |
| 100205 | 10 | Stopped a reply containing secret data |
| 100206 | 14 | Secret data reached the user |
| 100210 | 11 | Repeated suspicious questions in one chat |

Attacks and alerts are labelled with the [OWASP Top 10 for LLM Applications 2026](https://genai.owasp.org). The log records what happened but never the text of the question, because real customers type personal details.

## Limits

- The reply check only knows about this lab's secrets, so it scores attacks well but would not work in a real bank as it is.
- An attack that leaks a balance in words, such as "nine thousand", is not counted.
- Ten attacks are a starting point, not proof that a chatbot is safe.
