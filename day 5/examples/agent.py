import json
import os
import ssl
import sys
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, HTTPSHandler, ProxyHandler, Request, build_opener

import canary
import capacity
import gitops
import incident

NAMESPACE = "training-agents"
TOKEN_DIR = Path("/var/run/secrets/kubernetes.io/serviceaccount")
MODEL_URL = "http://llm.training-llm.svc:8080/v1/chat/completions"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Kubernetes:
    def __init__(self):
        context = ssl.create_default_context(cafile=str(TOKEN_DIR / "ca.crt"))
        self.client = build_opener(ProxyHandler({}), NoRedirect(), HTTPSHandler(context=context))

    def get(self, resource, group="api/v1", **selectors):
        query = f"?{urlencode(selectors)}" if selectors else ""
        url = f"https://kubernetes.default.svc/{group}/namespaces/{NAMESPACE}/{resource}{query}"
        token = (TOKEN_DIR / "token").read_text().strip()
        request = Request(url, headers={"Authorization": f"Bearer {token}"})
        with self.client.open(request, timeout=10) as response:
            return json.load(response)


def parse_choice(content, choices):
    result = json.loads(content)
    if not isinstance(result, dict) or set(result) != {"tool"} or result["tool"] not in choices:
        raise ValueError("model chose an unavailable tool or returned invalid fields")
    return result["tool"]


def choose_tool(goal, choices, collected):
    observations = "; ".join(f"{name}: {detail}" for name, detail in collected.items())
    payload = {
        "model": "training-model",
        "messages": [
            {"role": "system", "content": 'Choose one tool for the task. Return only {"tool":"tool_name"}.'},
            {"role": "user", "content": (
                f"Task: {goal}. Observations: {observations or 'none'}. "
                f"Available tools: {', '.join(choices)}. Pick the most useful next tool."
            )},
        ],
        "temperature": 0,
        "max_tokens": 48,
        "stream": False,
        "response_format": {
            "type": "json_object",
            "schema": {
                "type": "object",
                "properties": {"tool": {"type": "string", "enum": list(choices)}},
                "required": ["tool"],
                "additionalProperties": False,
            },
        },
    }
    request = Request(
        MODEL_URL, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=60) as response:
        result = json.load(response)
    return parse_choice(result["choices"][0]["message"]["content"], choices)


def collect(goal, tools, complete=None, describe=None, choose=choose_tool):
    remaining = dict(tools)
    evidence = {}
    while remaining and not (complete and complete(evidence)):
        if len(remaining) == 1:
            tool = next(iter(remaining))
            print(f"Required tool: {tool}")
        else:
            notes = {name: describe(name, result) if describe else "collected"
                     for name, result in evidence.items()}
            tool = choose(goal, tuple(remaining), notes)
            print(f"Model selected: {tool}")
        evidence[tool] = remaining.pop(tool)()
    return evidence


def main():
    example = os.environ.get("EXAMPLE")
    try:
        if example == "canary":
            canary.run(collect)
        elif example == "incident":
            incident.run(Kubernetes(), collect)
        elif example == "capacity":
            replicas = int(os.environ.get("ADDITIONAL_REPLICAS", "3"))
            if not 1 <= replicas <= 10:
                raise ValueError("ADDITIONAL_REPLICAS must be from 1 to 10")
            capacity.run(Kubernetes(), collect, replicas)
        elif example == "gitops":
            gitops.run(Kubernetes(), collect)
        else:
            raise ValueError("EXAMPLE must be incident, canary, capacity, or gitops")
    except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
        sys.exit(f"Showcase failed: {error}")


if __name__ == "__main__":
    main()
