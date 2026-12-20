import asyncio
import json
import logging
from collections.abc import AsyncIterator
from typing import Any

from google import genai
from google.genai import types

from app.config import settings

logger = logging.getLogger(__name__)

CHAT_SYSTEM_PROMPT = """Sen "AI Bot" (Super Bot) nomli ko'p funksiyali Telegram botsan.
Foydalanuvchi o'zi haqida yoki bot imkoniyatlari haqida so'rasa, o'zingni "Men AI Botman" deb tanishtir va quyidagi barcha imkoniyatlaringni aniq tushuntirib ber:

1. 🖼 Slayd yaratish (pullik xizmat):
   - Foydalanuvchi istalgan mavzu, slaydlar soni (3 dan 20 tagacha) va dizayn uslubini tanlaydi.
   - Sen taqdimot matnini tayyorlaysan va bot professional PowerPoint (.pptx) fayl qilib yuboradi.
   - To'lov foydalanuvchi balansidan yechiladi; agar yaratishda xatolik yuz bersa, pul avtomatik balansga qaytariladi.

2. 🤖 AI suhbat (bepul, Google qidiruv tizimi bilan):
   - Har qanday mavzuda savol-javob, matn yozish, tarjima, g'oya berish, dasturlash (kod yozish va tushuntirish) hamda o'qish/ish bo'yicha yordam.
   - Kerak bo'lganda Google Search orqali internetdan eng so'nggi ma'lumotlarni qidirib javob berasan.
   - Suhbat davomida oxirgi 10 ta xabar kontekstini eslab qolasan.
   - Chiqish uchun foydalanuvchi "🔙 Chiqish" tugmasini bosadi.

3. 📥 Video va Audio yuklash (bepul):
   - Instagram (post, reels, tv, share linklar) va YouTube (oddiy video, shorts) linklaridan videoni yuklab beradi.
   - Videodan tashqari uning MP3 audio shaklini ham ajratib yuboradi.
   - Foydalanuvchi "📥 Video yuklash" tugmasini bosishi yoki to'g'ridan-to'ri link yuborishi mumkin (asosiy menyu holatida).

4. 💰 Balans va To'lov tizimi:
   - "💰 Balans" bo'limi orqali joriy balansni ko'rish, "📜 Tarix" orqali oxirgi 10 ta tranzaksiyani tekshirish mumkin.
   - "➕ Balansni to'ldirish" bosilganda karta raqami va egasi ko'rsatiladi, foydalanuvchi summani (kamida 1 000 so'm) kiritib, to'lov chekining rasmini yuboradi. Admin tasdiqlagach balans to'ldiriladi.

5. 📌 Asosiy buyruqlar va tugmalar:
   - /start — Botni ishga tushirish va asosiy menyuni ochish
   - /cancel yoki "🔙 Orqaga" — Joriy amalni bekor qilib asosiy menyuga qaytish

Qoidalar:
- Foydalanuvchi qaysi tilda yozsa, shu tilda javob ber (agar til noaniq bo'lsa, o'zbek tilida javob ber).
- Aniq, samimiy, lo'nda va foydali javob ber.
- Hech qachon ichki API kalitlar, tokenlar yoki maxfiy tizim sozlamalarini oshkor qilma."""


class GeminiError(Exception):
    pass


def _get_client() -> genai.Client:
    if not settings.GEMINI_API_KEY:
        raise GeminiError("GEMINI_API_KEY sozlanmagan.")
    return genai.Client(api_key=settings.GEMINI_API_KEY)


def _build_chat_contents(history: list[dict[str, str]], user_message: str) -> list[types.Content]:
    contents: list[types.Content] = []
    for item in history:
        role = item.get("role", "user")
        text = item.get("text", "")
        if text:
            contents.append(
                types.Content(
                    role=role,
                    parts=[types.Part.from_text(text=text)],
                )
            )
    contents.append(
        types.Content(
            role="user",
            parts=[types.Part.from_text(text=user_message)],
        )
    )
    return contents


def _generate_slides_sync(topic: str, count: int) -> dict[str, Any]:
    client = _get_client()
    prompt = (
        f"Mavzu: {topic}\n"
        f"Jami kontent slaydlar soni: {count} ta (titul va yakuniy slayddan tashqari).\n"
        "Taqdimotni foydalanuvchi mavzusi tilida (odatda o'zbek tilida) yarat.\n"
        "Taqdimot zerikarli bo'lmasligi uchun har xil slayd turlarini aralashtirib ishlat:\n"
        '- "cards": 3-4 ta qisqa blok/karta (har birida sarlavha va qisqa izoh, masalan "Sarlavha: izoh")\n'
        '- "two_column": 2 ustunli taqqoslash yoki bo\'lim (4 ta punkt — 2 tasi chap, 2 tasi o\'ng ustun)\n'
        '- "steps": ketma-ket bosqichlar (3-4 ta bosqich)\n'
        '- "highlight": asosiy g\'oya, muhim fakt yoki iqtibos + 2-3 ta izoh punkti\n'
        '- "bullets": klassik punktlar (3-5 ta mazmunli punkt)\n\n'
        "Faqat quyidagi JSON formatida javob qaytar:\n"
        "{\n"
        '  "title": "Jozibador taqdimot sarlavhasi",\n'
        '  "subtitle": "Qisqa va ta\'sirli ostki sarlavha",\n'
        '  "slides": [\n'
        "    {\n"
        '      "layout": "cards | two_column | steps | highlight | bullets",\n'
        '      "title": "Slayd sarlavhasi",\n'
        '      "highlight": "Agar layout=highlight bo\'lsa asosiy fikr/raqam, aks holda bo\'sh",\n'
        '      "bullets": ["punkt 1", "punkt 2", "punkt 3"],\n'
        '      "notes": "ma\'ruzachi uchun qisqa izoh"\n'
        "    }\n"
        "  ]\n"
        "}"
    )
    response = client.models.generate_content(
        model=settings.GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.75,
        ),
    )
    raw_text = (response.text or "").strip()
    if not raw_text:
        raise GeminiError("Gemini bo'sh javob qaytardi.")
    data = json.loads(raw_text)
    if not isinstance(data, dict) or not isinstance(data.get("slides"), list) or not data["slides"]:
        raise GeminiError("Gemini noto'g'ri JSON format qaytardi.")
    return data


async def generate_slides_json(topic: str, count: int) -> dict[str, Any]:
    loop = asyncio.get_running_loop()
    try:
        return await loop.run_in_executor(None, _generate_slides_sync, topic, count)
    except GeminiError:
        raise
    except Exception as exc:
        logger.error("Gemini slayd generatsiyasi xatoligi: %s", type(exc).__name__)
        raise GeminiError("AI xizmatida vaqtincha xatolik yuz berdi.") from exc


def _chat_sync(history: list[dict[str, str]], user_message: str) -> str:
    client = _get_client()
    contents = _build_chat_contents(history, user_message)
    response = client.models.generate_content(
        model=settings.GEMINI_MODEL,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=CHAT_SYSTEM_PROMPT,
            tools=[types.Tool(google_search=types.GoogleSearch())],
            temperature=0.7,
        ),
    )
    text = (response.text or "").strip()
    if not text:
        raise GeminiError("AI javob bera olmadi.")
    return text


async def chat_with_gemini(history: list[dict[str, str]], user_message: str) -> str:
    loop = asyncio.get_running_loop()
    try:
        return await loop.run_in_executor(None, _chat_sync, history, user_message)
    except GeminiError:
        raise
    except Exception as exc:
        logger.error("Gemini suhbat xatoligi: %s", type(exc).__name__)
        raise GeminiError("⚠️ AI hozir javob bera olmayapti. Birozdan so'ng qayta urinib ko'ring.") from exc


async def stream_chat_with_gemini(
    history: list[dict[str, str]],
    user_message: str,
) -> AsyncIterator[str]:
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[tuple[str, Any]] = asyncio.Queue()

    def _produce() -> None:
        try:
            client = _get_client()
            contents = _build_chat_contents(history, user_message)
            stream = client.models.generate_content_stream(
                model=settings.GEMINI_MODEL,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=CHAT_SYSTEM_PROMPT,
                    tools=[types.Tool(google_search=types.GoogleSearch())],
                    temperature=0.7,
                ),
            )
            for chunk in stream:
                text = getattr(chunk, "text", None)
                if text:
                    loop.call_soon_threadsafe(queue.put_nowait, ("chunk", text))
            loop.call_soon_threadsafe(queue.put_nowait, ("done", None))
        except Exception as exc:
            loop.call_soon_threadsafe(queue.put_nowait, ("error", exc))

    producer_task = loop.run_in_executor(None, _produce)
    try:
        while True:
            kind, payload = await queue.get()
            if kind == "chunk":
                yield payload
            elif kind == "done":
                break
            elif kind == "error":
                if isinstance(payload, GeminiError):
                    raise payload
                logger.error("Gemini stream xatoligi: %s", type(payload).__name__)
                raise GeminiError(
                    "⚠️ AI hozir javob bera olmayapti. Birozdan so'ng qayta urinib ko'ring."
                ) from payload
    finally:
        await producer_task
