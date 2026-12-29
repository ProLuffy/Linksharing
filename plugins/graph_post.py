# +++ Modified By obito [telegram username: @i_killed_my_clan]
import html
import os
import re
from typing import Dict, List, Tuple

import aiohttp
from pyrogram import Client, filters
from pyrogram.enums import ParseMode
from pyrogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

try:
    from plugins.start import is_staff
except Exception:
    from config import ADMINS, OWNER_ID

    async def is_staff(user_id: int) -> bool:
        return bool(user_id and (user_id == OWNER_ID or user_id in ADMINS))

# user_id -> {"title": str, "headline": str, "items": list[dict]}
GRAPH_SESSIONS: Dict[int, Dict] = {}
USER_AUTHORS: Dict[int, Tuple[str, str]] = {}
USER_TITLES: Dict[int, str] = {}
USER_HEADLINES: Dict[int, str] = {}
USER_POSTS: Dict[int, List[Dict]] = {}

GRAPH_API = "https://api.graph.org"
DEFAULT_GRAPH_TITLE = os.getenv("GRAPH_DEFAULT_TITLE", "Nexus Post")
DEFAULT_GRAPH_HEADLINE = os.getenv("GRAPH_DEFAULT_HEADLINE", "")
DEFAULT_AUTHOR_NAME = os.getenv("GRAPH_DEFAULT_AUTHOR", "Nexus Node Router")
DEFAULT_AUTHOR_URL = os.getenv(
    "GRAPH_DEFAULT_AUTHOR_URL",
    os.getenv("GRAPH_AUTHOR_LINK", "https://t.me"),
)

URL_PATTERN = re.compile(r"(?i)\b((?:https?://|t\.me/)[^\s<>\"']+)")
ANCHOR_PATTERN = re.compile(r'(?is)<a\s+[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>')


def _normalize_url(raw_url: str) -> str:
    cleaned = raw_url.strip().rstrip(".,!?;:)")
    if cleaned.lower().startswith("t.me/"):
        return f"https://{cleaned}"
    return cleaned


def _extract_links(text: str) -> List[str]:
    if not text:
        return []
    found: List[str] = []
    for href, _ in ANCHOR_PATTERN.findall(text):
        norm = _normalize_url(href)
        if norm.startswith(("http://", "https://")) and norm not in found:
            found.append(norm)
    stripped = ANCHOR_PATTERN.sub(" ", text)
    for match in URL_PATTERN.findall(stripped):
        norm = _normalize_url(match)
        if norm.startswith(("http://", "https://")) and norm not in found:
            found.append(norm)
    return found


def _caption_to_nodes(caption: str) -> List[object]:
    if not caption or not caption.strip():
        return []

    tokens: List[Tuple[str, str, str]] = []
    last_idx = 0
    for m in ANCHOR_PATTERN.finditer(caption):
        if m.start() > last_idx:
            tokens.append(("text", caption[last_idx:m.start()], ""))
        href = _normalize_url(m.group(1))
        label = re.sub(r"<[^>]+>", "", m.group(2)).strip() or href
        tokens.append(("link", label, href))
        last_idx = m.end()
    if last_idx < len(caption):
        tokens.append(("text", caption[last_idx:], ""))

    children: List[object] = []
    for kind, val, href in tokens:
        if kind == "link":
            if href.startswith(("http://", "https://")):
                children.append({"tag": "a", "attrs": {"href": href}, "children": [val]})
            else:
                children.append(val)
            continue

        cursor = 0
        for um in URL_PATTERN.finditer(val):
            if um.start() > cursor:
                children.append(val[cursor:um.start()])
            raw = um.group(1)
            trailing = ""
            while raw and raw[-1] in ".,!?;:)":
                trailing = raw[-1] + trailing
                raw = raw[:-1]
            norm = _normalize_url(raw)
            if norm.startswith(("http://", "https://")):
                children.append({"tag": "a", "attrs": {"href": norm}, "children": [raw]})
            else:
                children.append(raw)
            if trailing:
                children.append(trailing)
            cursor = um.end()
        if cursor < len(val):
            children.append(val[cursor:])

    return [c for c in children if c != ""]


def _slug_preview(title: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9]+", "-", title.strip()).strip("-")
    return clean or "Post"


async def _upload_to_catbox(file_path: str) -> str:
    filename = os.path.basename(file_path)
    with open(file_path, "rb") as f:
        payload_bytes = f.read()

    timeout = aiohttp.ClientTimeout(total=120)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        data = aiohttp.FormData()
        data.add_field("reqtype", "fileupload")
        data.add_field(
            "fileToUpload",
            payload_bytes,
            filename=filename,
            content_type="application/octet-stream",
        )
        async with session.post("https://catbox.moe/user/api.php", data=data) as resp:
            url = (await resp.text()).strip()
            if resp.status != 200 or not url.startswith("http"):
                raise RuntimeError(f"Media upload failed ({resp.status}): {url}")
            return url


async def _create_graph_account(short_name: str = "NexusRouter") -> str:
    timeout = aiohttp.ClientTimeout(total=30)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post(
            f"{GRAPH_API}/createAccount",
            data={"short_name": short_name, "author_name": short_name},
        ) as resp:
            payload = await resp.json()
            if not payload.get("ok"):
                raise RuntimeError(f"Graph account error: {payload}")
            return payload["result"]["access_token"]


async def _create_graph_page(
    access_token: str,
    title: str,
    headline: str,
    author_name: str,
    author_url: str,
    items: List[Dict],
) -> Dict:
    content: List[object] = []
    if author_url and author_url.startswith(("http://", "https://")):
        content.append({
            "tag": "p",
            "children": [
                "Author: ",
                {"tag": "a", "attrs": {"href": author_url}, "children": [author_name]},
            ],
        })

    if headline and headline.strip():
        content.append({"tag": "h3", "children": [headline.strip()]})

    for item in items:
        media_url = item["url"]
        caption = item.get("caption") or ""
        tag = "video" if item["is_video"] else "img"
        content.append({"tag": tag, "attrs": {"src": media_url}})
        nodes = _caption_to_nodes(caption)
        if nodes:
            content.append({"tag": "p", "children": nodes})

    payload = {
        "access_token": access_token,
        "title": title,
        "author_name": author_name,
        "author_url": author_url,
        "content": content,
        "return_content": False,
    }
    timeout = aiohttp.ClientTimeout(total=30)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post(f"{GRAPH_API}/createPage", json=payload) as resp:
            data = await resp.json()
            if not data.get("ok"):
                raise RuntimeError(f"Graph createPage failed: {data}")
            return data["result"]


async def _require_admin(message: Message) -> bool:
    if not message.from_user:
        return False
    return await is_staff(message.from_user.id)


@Client.on_message(filters.private & filters.command("cancel"))
async def cancel_graph_flow(client: Client, message: Message):
    if not await _require_admin(message):
        return
    uid = message.from_user.id
    if GRAPH_SESSIONS.pop(uid, None):
        await message.reply_text("Active <code>/create</code> session cancelled.", parse_mode=ParseMode.HTML)
    else:
        await message.reply_text("No active Graph post session found.", parse_mode=ParseMode.HTML)


@Client.on_message(filters.private & filters.command("settitle"))
async def set_graph_title(client: Client, message: Message):
    if not await _require_admin(message) or not message.text:
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        await message.reply_text("Usage: <code>/settitle Your Post Title</code>", parse_mode=ParseMode.HTML)
        return
    title = parts[1].strip()
    USER_TITLES[message.from_user.id] = title
    await message.reply_text(
        f"Default Graph title updated to <b>{html.escape(title)}</b> "
        f"(slug preview: <code>{_slug_preview(title)}</code>).",
        parse_mode=ParseMode.HTML,
    )


@Client.on_message(filters.private & filters.command("setheadline"))
async def set_graph_headline(client: Client, message: Message):
    if not await _require_admin(message) or not message.text:
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        await message.reply_text(
            "Usage: <code>/setheadline Your Headline</code> (or <code>/setheadline clear</code>)",
            parse_mode=ParseMode.HTML,
        )
        return
    headline = parts[1].strip()
    uid = message.from_user.id
    if headline.lower() == "clear":
        USER_HEADLINES.pop(uid, None)
        if uid in GRAPH_SESSIONS:
            GRAPH_SESSIONS[uid]["headline"] = ""
        await message.reply_text("Default Graph headline cleared.", parse_mode=ParseMode.HTML)
        return
    USER_HEADLINES[uid] = headline
    if uid in GRAPH_SESSIONS:
        GRAPH_SESSIONS[uid]["headline"] = headline
    await message.reply_text(
        f"Graph headline set to <b>{html.escape(headline)}</b>.",
        parse_mode=ParseMode.HTML,
    )


@Client.on_message(filters.private & filters.command("setauthor"))
async def set_graph_author(client: Client, message: Message):
    if not await _require_admin(message) or not message.text:
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.reply_text(
            "Usage: <code>/setauthor Author Name | https://t.me/channel</code>",
            parse_mode=ParseMode.HTML,
        )
        return
    split_val = [p.strip() for p in parts[1].split("|", 1)]
    name = split_val[0] or DEFAULT_AUTHOR_NAME
    raw_url = split_val[1] if len(split_val) > 1 else DEFAULT_AUTHOR_URL
    url = _normalize_url(raw_url)
    if not url.startswith(("http://", "https://")):
        url = DEFAULT_AUTHOR_URL
    USER_AUTHORS[message.from_user.id] = (name, url)
    await message.reply_text(
        f"Graph author set to <a href=\"{html.escape(url)}\">{html.escape(name)}</a>.",
        parse_mode=ParseMode.HTML,
        disable_web_page_preview=True,
    )


@Client.on_message(filters.private & filters.command("create"))
async def start_create_graph(client: Client, message: Message):
    if not await _require_admin(message):
        return
    uid = message.from_user.id
    title = USER_TITLES.get(uid, DEFAULT_GRAPH_TITLE)
    headline = USER_HEADLINES.get(uid, DEFAULT_GRAPH_HEADLINE)
    GRAPH_SESSIONS[uid] = {"title": title, "headline": headline, "items": []}
    headline_line = f"\nHeadline: <b>{html.escape(headline)}</b>" if headline else ""
    await message.reply_text(
        f"Session started with title <b>{html.escape(title)}</b> (<code>{_slug_preview(title)}</code>).{headline_line}\n"
        "Send photos, GIFs, or videos with captions (links are auto-detected and clickable). "
        "Run <code>/done</code> to publish or <code>/cancel</code> to abort.",
        parse_mode=ParseMode.HTML,
    )


@Client.on_message(filters.private & filters.command("done"))
async def finish_create_graph(client: Client, message: Message):
    if not await _require_admin(message):
        return
    uid = message.from_user.id
    session = GRAPH_SESSIONS.get(uid)
    if not session:
        await message.reply_text("Start a session first with <code>/create</code>.", parse_mode=ParseMode.HTML)
        return
    if not session["items"]:
        await message.reply_text("Send at least one media item first, or run <code>/cancel</code>.", parse_mode=ParseMode.HTML)
        return

    status = await message.reply_text("Publishing Graph.org page...", parse_mode=ParseMode.HTML)
    try:
        token = os.getenv("GRAPH_TOKEN") or await _create_graph_account()
        author_name, author_url = USER_AUTHORS.get(uid, (DEFAULT_AUTHOR_NAME, DEFAULT_AUTHOR_URL))
        page = await _create_graph_page(
            access_token=token,
            title=session["title"],
            headline=session.get("headline", ""),
            author_name=author_name,
            author_url=author_url,
            items=session["items"],
        )
        url = page["url"]
        USER_POSTS.setdefault(uid, []).append({"title": session["title"], "url": url})
        GRAPH_SESSIONS.pop(uid, None)

        buttons = InlineKeyboardMarkup(
            [
                [InlineKeyboardButton("Open Graph Post", url=url)],
                [InlineKeyboardButton("Create Another", callback_data="graph_recreate")],
            ]
        )
        await status.edit_text(f"Graph post published:\n<code>{url}</code>", reply_markup=buttons, parse_mode=ParseMode.HTML)
    except Exception as exc:
        await status.edit_text(f"Publish failed: <code>{html.escape(str(exc))}</code>", parse_mode=ParseMode.HTML)


@Client.on_message(filters.private & filters.command("myposts"))
async def my_graph_posts(client: Client, message: Message):
    if not await _require_admin(message):
        return
    uid = message.from_user.id
    posts = USER_POSTS.get(uid, [])[-10:]
    if not posts:
        await message.reply_text("No Graph posts saved yet.", parse_mode=ParseMode.HTML)
        return
    lines = [
        f"{idx + 1}. <a href=\"{html.escape(p['url'])}\">{html.escape(p['title'])}</a>"
        for idx, p in enumerate(reversed(posts))
    ]
    await message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML, disable_web_page_preview=True)


@Client.on_message(filters.private & filters.command("checklinks"))
async def check_links_command(client: Client, message: Message):
    if not await _require_admin(message):
        return
    source = message.reply_to_message or message
    raw_text = (source.caption.html if source.caption else source.caption) or (
        source.text.html if source.text else source.text
    ) or ""
    links = _extract_links(raw_text)
    if not links:
        await message.reply_text("No links detected.", parse_mode=ParseMode.HTML)
        return
    formatted = "\n".join(f"• <code>{html.escape(u)}</code>" for u in links)
    await message.reply_text(f"Detected links ({len(links)}):\n{formatted}", parse_mode=ParseMode.HTML)


@Client.on_callback_query(filters.regex("^graph_recreate$"))
async def cb_recreate(client: Client, query: CallbackQuery):
    if not query.from_user or not await is_staff(query.from_user.id):
        return await query.answer("Admin access required.", show_alert=True)
    uid = query.from_user.id
    title = USER_TITLES.get(uid, DEFAULT_GRAPH_TITLE)
    headline = USER_HEADLINES.get(uid, DEFAULT_GRAPH_HEADLINE)
    GRAPH_SESSIONS[uid] = {"title": title, "headline": headline, "items": []}
    await query.answer()
    await query.message.reply_text(
        f"New session started with title <b>{html.escape(title)}</b>. Send media or run <code>/cancel</code>.",
        parse_mode=ParseMode.HTML,
    )


@Client.on_message(
    filters.private
    & ~filters.command([
        "create", "cancel", "done", "setauthor", "settitle", "setheadline", "myposts", "checklinks"
    ]),
    group=1,
)
async def handle_graph_flow(client: Client, message: Message):
    if not await _require_admin(message):
        return
    uid = message.from_user.id
    session = GRAPH_SESSIONS.get(uid)
    if not session:
        return

    media = message.photo or message.animation or message.video or message.document
    if not media:
        text_val = (message.text.html if message.text else message.text) or ""
        links = _extract_links(text_val)
        if links:
            joined = "\n".join(f"• <code>{html.escape(u)}</code>" for u in links)
            await message.reply_text(
                f"Links detected ({len(links)}):\n{joined}\n"
                "Send a photo, GIF, or video with caption, <code>/done</code>, or <code>/cancel</code>.",
                parse_mode=ParseMode.HTML,
            )
        else:
            await message.reply_text(
                "Send a photo, GIF, or video with caption, <code>/done</code> to publish, or <code>/cancel</code>.",
                parse_mode=ParseMode.HTML,
            )
        return

    wait = await message.reply_text("Uploading media...", parse_mode=ParseMode.HTML)
    local_path = None
    try:
        local_path = await message.download()
        url = await _upload_to_catbox(local_path)
        is_video = bool(
            message.video
            or (message.document and (message.document.mime_type or "").startswith("video/"))
        )
        caption_raw = (message.caption.html if message.caption else message.caption) or ""
        links = _extract_links(caption_raw)
        session["items"].append({
            "url": url,
            "caption": caption_raw,
            "is_video": is_video,
        })
        link_note = f" | Links detected: <code>{len(links)}</code>" if links else ""
        await wait.edit_text(
            f"Added item #{len(session['items'])}{link_note}. Send more media or run <code>/done</code>.",
            parse_mode=ParseMode.HTML,
        )
    except Exception as exc:
        await wait.edit_text(f"Upload failed: <code>{html.escape(str(exc))}</code>", parse_mode=ParseMode.HTML)
    finally:
        if local_path and os.path.exists(local_path):
            try:
                os.remove(local_path)
            except OSError:
                pass
