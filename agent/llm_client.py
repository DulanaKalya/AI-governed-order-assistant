import os

from openai import OpenAI

GROQ_BASE_URL = "https://api.groq.com/openai/v1"


def get_client(provider):

    if provider == "openai":
        return OpenAI(
            api_key=os.environ["OPENAI_API_KEY"],
            timeout=30.0,
            max_retries=1
        )

    elif provider == "groq":
        return OpenAI(
            api_key=os.environ["GROQ_API_KEY"],
            base_url=GROQ_BASE_URL,
            timeout=30.0,
            max_retries=1
        )

    raise ValueError(f"Unsupported provider: {provider}")


def chat(provider, model_id, prompt, system=None, temperature=None):

    client = get_client(provider)

    messages = []

    if system:
        messages.append({
            "role": "system",
            "content": system
        })

    messages.append({
        "role": "user",
        "content": prompt
    })

    options = {}

    if temperature is not None:
        options["temperature"] = temperature

    response = client.chat.completions.create(
        model=model_id,
        messages=messages,
        **options
    )

    return (response.choices[0].message.content or "").strip()
