import argparse
import json
from urllib.request import ProxyHandler, Request, build_opener

PROBE_GLOSSARY = {
    "readiness": "A failing readiness probe removes the Pod from Service traffic.",
    "liveness": "A failing liveness probe can cause the kubelet to restart the container.",
    "startup": "A startup probe delays readiness and liveness probes until startup succeeds.",
}
TOPICS = (*PROBE_GLOSSARY, "unknown")
CHAT_URL = "http://llm:8080/v1/chat/completions"


def parse_topic(content):
    decision = json.loads(content)
    if not isinstance(decision, dict) or decision.keys() != {"topic"}:
        raise ValueError("expected an object with only a topic field")
    topic = decision["topic"]
    if topic not in TOPICS:
        raise ValueError("model chose an unsupported topic")
    return topic


def choose_topic(question):
    payload = {
        "model": "training-model",
        "messages": [
            {
                "role": "system",
                "content": (
                    "Classify the user's Kubernetes probe question. Return JSON with "
                    'one key, "topic". Use "readiness" for ready or Service traffic, '
                    '"liveness" for alive or restarts, "startup" for slow startup, '
                    'and "unknown" for unrelated topics. Do not answer the question.'
                ),
            },
            {"role": "user", "content": question},
        ],
        "temperature": 0,
        "max_tokens": 40,
        "stream": False,
        "response_format": {
            "type": "json_object",
            "schema": {
                "type": "object",
                "properties": {"topic": {"type": "string", "enum": TOPICS}},
                "required": ["topic"],
                "additionalProperties": False,
            },
        },
    }
    request = Request(
        CHAT_URL,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    opener = build_opener(ProxyHandler({}))
    with opener.open(request, timeout=60) as response:
        completion = json.load(response)
    return parse_topic(completion["choices"][0]["message"]["content"])


def lookup_topic(topic):
    return PROBE_GLOSSARY[topic]


def main():
    parser = argparse.ArgumentParser(description="Ask the Kubernetes probe glossary agent.")
    parser.add_argument("question")
    question = parser.parse_args().question.strip()
    if not 1 <= len(question) <= 240:
        parser.error("question must be 1 to 240 characters")

    try:
        topic = choose_topic(question)
    except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
        parser.exit(1, f"Agent could not read a valid model decision: {error}\n")

    if topic == "unknown":
        print("No tool called. Ask about readiness, liveness, or startup probes.")
        return

    print(f"Tool: lookup_topic({topic})")
    print(f"Result: {lookup_topic(topic)}")


if __name__ == "__main__":
    main()
