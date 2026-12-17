"""Run me: python example.py

Needs PRISM_API_KEY in the environment (or edit API_KEY below).
"""

import os
import time

from prism_chat import Chat, PrismAPIError, PrismClient

API_KEY = os.environ.get("PRISM_API_KEY")  # or paste "sk-prism-..." here


def main() -> None:
    client = PrismClient(api_key=API_KEY)

    print("models:", client.model_ids())

    start = time.time()
    reply = client.chat("Hi")
    print("\nchat() in %.1fs ->\n%s" % (time.time() - start, reply))

    print("\nstream() ->")
    start = time.time()
    for piece in client.stream("Count from 1 to 5, digits only."):
        print(piece, end="", flush=True)
    print("\n(first token to last, %.1fs)" % (time.time() - start))

    chat = Chat(client=client, system="You are a terse assistant.")
    print("\nhistory turn 1:", chat.ask("My name is Swapnendu."))
    print("history turn 2:", chat.ask("What is my name?"))
    print("messages in history:", len(chat))

    full = client.chat_full("Say OK", temperature=0)
    print("\nusage:", full.get("usage"))

    try:
        PrismClient(api_key="sk-prism-not-a-real-key").chat("Hi")
    except PrismAPIError as exc:
        print("\nbad key ->", exc.status, exc.code)


if __name__ == "__main__":
    main()
