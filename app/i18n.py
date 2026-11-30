"""Recipient-based localization for the existing Russian bot templates.

Only catalogue phrases are translated; callback data, URLs, HTML attributes,
code blocks and account handles are never translated. This boundary also covers
notifications sent outside a user's update and the shared Mini App handlers.
"""
import json
import re
from contextvars import ContextVar
from contextlib import contextmanager
from pathlib import Path

from aiogram import BaseMiddleware
from aiogram.client.session.middlewares.base import BaseRequestMiddleware

CATALOG = json.loads((Path(__file__).parent / "miniapp_static/locales/en.json").read_text())
_phrases = re.compile("|".join(re.escape(k) for k in sorted(CATALOG, key=len, reverse=True)))
_protected = re.compile(r"<(?:code|pre)\b[^>]*>[\s\S]*?</(?:code|pre)>|<[^>]*>|(?:https?://|tg://)\S+|@(?!username\b)[\w.]+", re.I)
actor_id = ContextVar("locale_actor_id", default=None)
literal_content = ContextVar("locale_literal_content", default=())
raw_delivery = ContextVar("locale_raw_delivery", default=False)


@contextmanager
def original_message():
    token = raw_delivery.set(True)
    try:
        yield
    finally:
        raw_delivery.reset(token)



def translate(value, language="ru", *, protected=()):
    if language != "en" or not isinstance(value, str) or not re.search("[А-Яа-яЁё]", value):
        return value
    saved = []
    def save(match):
        saved.append(match.group())
        return f"\ufff0{len(saved)-1}\ufff1"
    # Protect authored content and identities before matching the UI catalogue.
    literals = tuple(x for x in (*literal_content.get(), *protected) if x)
    guard = _protected
    if literals:
        guard = re.compile(_protected.pattern + "|" + "|".join(re.escape(x) for x in sorted(set(literals), key=len, reverse=True)), re.I)
    value = guard.sub(save, value)
    def replace(match):
        start, end = match.span()
        original = match.group()
        # A short caption such as "Тип" must not alter a longer word or a tag.
        if (start and original[0].isalnum() and value[start-1].isalnum()) or (end < len(value) and original[-1].isalnum() and value[end].isalnum()):
            return original
        return CATALOG[original]
    value = _phrases.sub(replace, value)
    value = re.sub(r"(\d{2}\.\d{2}(?:\.\d{4})?) в (\d{2}:\d{2})", r"\1 at \2", value)
    return re.sub(r"\ufff0(\d+)\ufff1", lambda m: saved[int(m[1])] if int(m[1]) < len(saved) else m[0], value)


async def user_language(user_id):
    from app.db import get_user
    if not isinstance(user_id, int) or user_id <= 0:
        return "ru"
    user = await get_user(user_id)
    return "en" if user and user.language_code == "en" else "ru"


class LanguageContext(BaseMiddleware):
    async def __call__(self, handler, event, data):
        user = data.get("event_from_user")
        token = actor_id.set(user.id if user else None)
        try:
            return await handler(event, data)
        finally:
            actor_id.reset(token)


def localize_markup(markup, language):
    if not markup or not hasattr(markup, "inline_keyboard"):
        return markup
    return markup.model_copy(update={"inline_keyboard": [
        [button.model_copy(update={"text": translate(button.text, language)}) for button in row]
        for row in markup.inline_keyboard
    ]})


class LanguageTransport(BaseRequestMiddleware):
    async def __call__(self, make_request, bot, method):
        if raw_delivery.get() or method.__api_method__ not in {"sendMessage", "sendPhoto", "sendDocument", "sendVideo", "sendAnimation", "editMessageText", "editMessageCaption", "editMessageMedia", "editMessageReplyMarkup", "answerCallbackQuery"}:
            return await make_request(bot, method)
        # Empty callback acknowledgements have nothing to translate. Do not put
        # a database round trip in front of stopping Telegram's button spinner.
        if method.__api_method__ == "answerCallbackQuery" and not method.text:
            return await make_request(bot, method)
        from app.miniapp_transport import web_context
        ctx = web_context.get()
        uid = getattr(method, "chat_id", None)
        if method.__api_method__ == "answerCallbackQuery":
            uid = actor_id.get() or (ctx.user.id if ctx else None)
        if not isinstance(uid, int) or uid <= 0:
            return await make_request(bot, method)
        # The HTTP boundary localizes the Mini App snapshot from the raw template.
        if ctx and uid == ctx.user.id:
            return await make_request(bot, method)
        from app.db import get_user
        user = await get_user(uid)
        language = "en" if user and user.language_code == "en" else "ru"
        protected = (user.full_name, user.username) if user else ()
        if language == "ru":
            return await make_request(bot, method)
        changes = {}
        for key in ("text", "caption"):
            if isinstance(getattr(method, key, None), str):
                changes[key] = translate(getattr(method, key), language, protected=protected)
        media = getattr(method, "media", None)
        if media and isinstance(getattr(media, "caption", None), str):
            changes["media"] = media.model_copy(update={"caption": translate(media.caption, language, protected=protected)})
        markup = getattr(method, "reply_markup", None)
        if markup:
            changes["reply_markup"] = localize_markup(markup, language)
        return await make_request(bot, method.model_copy(update=changes))


def localize_payload(value, language, key=""):
    """Translate display fields only; IDs, names, drafts and action tokens are data."""
    if isinstance(value, dict):
        return {k: (translate(v, language, protected=value.get("literal", ())) if k == "html" else localize_payload(v, language, k))
                for k, v in value.items() if k != "literal"}
    if isinstance(value, list):
        return [localize_payload(v, language, key) for v in value]
    if key in {"html", "text", "title", "body", "label", "labels", "placeholder", "submit", "notices", "error"}:
        return translate(value, language)
    return value
