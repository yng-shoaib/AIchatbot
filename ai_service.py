"""
ai_service.py
-------------
Wraps calls to external AI providers (OpenAI or Google Gemini).

The rest of the application never talks to the AI API directly - it always
goes through AIService.generate_response(), which:
    1. Builds the correct request for whichever provider is configured
    2. Sends the conversation history for context memory
    3. Optionally injects uploaded-file content as extra context
    4. Catches network/API errors and returns a friendly message instead
       of raising an exception, so the chat UI never crashes.
"""

import requests
from config import Config


class AIService:
    def __init__(self):
        self.provider = Config.AI_PROVIDER
        self.openai_key = Config.OPENAI_API_KEY
        self.gemini_key = Config.GEMINI_API_KEY

    def generate_response(self, messages, file_context=None):
        """
        Generate an AI response for a conversation.

        Args:
            messages: list of {'role': 'user'|'assistant', 'content': str}
                      representing the conversation so far (oldest first).
            file_context: optional string of text extracted from a file the
                          user uploaded, injected as extra system context.

        Returns:
            (success: bool, text: str) - on success, text is the AI reply.
            On failure, text is a human-readable error message.
        """
        try:
            request_messages = list(messages)
            if file_context:
                context_note = (
                    "The user has uploaded a document. Use the following "
                    "content to help answer their questions when relevant:\n\n"
                    f"{file_context[:6000]}"
                )
                request_messages = [{"role": "system", "content": context_note}] + request_messages

            # Decide which provider to use based on configuration and
            # available keys, falling back gracefully if one is missing.
            if self.provider == "gemini" and self.gemini_key:
                return self._call_gemini(request_messages)
            if self.provider == "openai" and self.openai_key:
                return self._call_openai(request_messages)
            if self.openai_key:
                return self._call_openai(request_messages)
            if self.gemini_key:
                return self._call_gemini(request_messages)

            return False, (
                "No AI API key is configured. Please set OPENAI_API_KEY or "
                "GEMINI_API_KEY in your .env file and restart the server."
            )
        except Exception as exc:  # noqa: BLE001 - we want to catch everything here
            return False, f"An unexpected error occurred while generating a response: {exc}"

    # ------------------------------------------------------------------
    # Provider-specific implementations
    # ------------------------------------------------------------------

    def _call_openai(self, messages):
        """Call OpenAI's Chat Completions API."""
        try:
            headers = {
                "Authorization": f"Bearer {self.openai_key}",
                "Content-Type": "application/json",
            }
            payload = {
                "model": "gpt-4o-mini",
                "messages": messages,
                "max_tokens": 1000,
                "temperature": 0.7,
            }
            resp = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers=headers,
                json=payload,
                timeout=30,
            )
            if resp.status_code == 200:
                data = resp.json()
                text = data["choices"][0]["message"]["content"]
                return True, text

            # Try to surface a useful error message from the API response
            try:
                err_json = resp.json()
                err_msg = err_json.get("error", {}).get("message", resp.text[:200])
            except ValueError:
                err_msg = resp.text[:200]
            return False, f"OpenAI API error ({resp.status_code}): {err_msg}"

        except requests.exceptions.Timeout:
            return False, "The request to OpenAI timed out. Please try again."
        except requests.exceptions.ConnectionError:
            return False, "Could not connect to OpenAI. Check your internet connection."
        except requests.exceptions.RequestException as exc:
            return False, f"Network error contacting OpenAI: {exc}"

    def _call_gemini(self, messages):
        """Call Google's Gemini generateContent API."""
        try:
            # Gemini uses 'model' instead of 'assistant', and has no native
            # 'system' role in the same way, so we fold system text into the
            # first user turn.
            contents = []
            system_text = ""
            for m in messages:
                if m["role"] == "system":
                    system_text += m["content"] + "\n"
                    continue
                role = "user" if m["role"] == "user" else "model"
                contents.append({"role": role, "parts": [{"text": m["content"]}]})

            if system_text and contents:
                first_text = contents[0]["parts"][0]["text"]
                contents[0]["parts"][0]["text"] = f"{system_text}\n{first_text}"
            elif system_text and not contents:
                contents.append({"role": "user", "parts": [{"text": system_text}]})

            url = (
                "https://generativelanguage.googleapis.com/v1beta/models/"
                f"gemini-2.5-flash:generateContent?key={self.gemini_key}"
            )
            resp = requests.post(url, json={"contents": contents}, timeout=30)

            if resp.status_code == 200:
                data = resp.json()
                candidates = data.get("candidates", [])
                if not candidates:
                    return False, "Gemini returned no response candidates."
                text = candidates[0]["content"]["parts"][0]["text"]
                return True, text

            try:
                err_json = resp.json()
                err_msg = err_json.get("error", {}).get("message", resp.text[:200])
            except ValueError:
                err_msg = resp.text[:200]
            return False, f"Gemini API error ({resp.status_code}): {err_msg}"

        except requests.exceptions.Timeout:
            return False, "The request to Gemini timed out. Please try again."
        except requests.exceptions.ConnectionError:
            return False, "Could not connect to Gemini. Check your internet connection."
        except requests.exceptions.RequestException as exc:
            return False, f"Network error contacting Gemini: {exc}"
