# +++ Modified By obito [telegram username: @i_killed_my_clan]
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

# user_id -> {"title": str, "items": list[dict]}
GRAPH_SESSIONS: Dict[int, Dict] = {}
USER_AUTHORS: Dict[int, Tuple[str, str]] = {}
USER_TITLES: Dict[int, str] = {}
USER_POSTS: Dict[int, List[Dict]] = {}

GRAPH_API = "https://api.graph.org"
DEFAULT_GRAPH_TITLE = os.getenv("GRAPH_DEFAULT_TITLE", "Nexus Post")
DEFAULT_AUTHOR_NAME = os.getenv("GRAPH_DEFAULT_AUTHOR", "Nexus Node Router")
DEFAULT_AUTHOR_URL = os.getenv("GRAPH_DEFAULT_AUTHOR_URL", "https://t.me")


def _slug_preview(title: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9]+", "-", title.strip()).strip("-")
    return clean or "Post"


async def _upload_to_catbox(file_path: str) -> str:
    filename = os.path.basename(file_path)
    # Read bytes before closing so aiohttp never hits a closed file handle.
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
    author_name: str,
    author_url: str,
    items: List[Dict],
) -> Dict:
    content = []
    for item in items:
        media_url = item["url"]
        caption = (item.get("caption") or "").strip()
        tag = "video" if item["is_video"] else "img"
        content.append({"tag": tag, "attrs": {"src": media_url}})
        if caption:
            content.append({"tag": "p", "children": [caption]})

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


@Client.on_message(filters.private & filters.command("cancel"))
async def cancel_graph_flow(client: Client, message: Message):
    if not message.from_user:
        return
    uid = message.from_user.id
    if GRAPH_SESSIONS.pop(uid, None):
        await message.reply_text("Active <code>/create</code> session cancelled.", parse_mode=ParseMode.HTML)
    else:
        await message.reply_text("No active Graph post session found.", parse_mode=ParseMode.HTML)


@Client.on_message(filters.private & filters.command("settitle"))
async def set_graph_title(client: Client, message: Message):
    if not message.from_user or not message.text:
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        await message.reply_text("Usage: <code>/settitle Your Post Title</code>", parse_mode=ParseMode.HTML)
        return
    title = parts[1].strip()
    USER_TITLES[message.from_user.id] = title
    await message.reply_text(
        f"Default Graph title updated to <b>{title}</b> (slug preview: <code>{_slug_preview(title)}</code>).",
        parse_mode=ParseMode.HTML,
    )


@Client.on_message(filters.private & filters.command("setauthor"))
async def set_graph_author(client: Client, message: Message):
    if not message.from_user or not message.text:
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
    url = (
        split_val[1]
        if len(split_val) > 1 and split_val[1].startswith(("http://", "https://"))
        else DEFAULT_AUTHOR_URL
    )
    USER_AUTHORS[message.from_user.id] = (name, url)
    await message.reply_text(f"Graph author set to <b>{name}</b>.", parse_mode=ParseMode.HTML)


@Client.on_message(filters.private & filters.command("create"))
async def start_create_graph(client: Client, message: Message):
    if not message.from_user:
        return
    uid = message.from_user.id
    title = USER_TITLES.get(uid, DEFAULT_GRAPH_TITLE)
    GRAPH_SESSIONS[uid] = {"title": title, "items": []}
    await message.reply_text(
        f"Session started with title <b>{title}</b> (<code>{_slug_preview(title)}</code>).\n"
        "Send your photo, GIF, or video (with optional caption). Send multiple items, then run <code>/done</code> or <code>/cancel</code>.",
        parse_mode=ParseMode.HTML,
    )


@Client.on_message(filters.private & filters.command("done"))
async def finish_create_graph(client: Client, message: Message):
    if not message.from_user:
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
        await status.edit_text(f"Publish failed: <code>{exc}</code>", parse_mode=ParseMode.HTML)


@Client.on_message(filters.private & filters.command("myposts"))
async def my_graph_posts(client: Client, message: Message):
    if not message.from_user:
        return
    uid = message.from_user.id
    posts = USER_POSTS.get(uid, [])[-10:]
    if not posts:
        await message.reply_text("No Graph posts saved yet.", parse_mode=ParseMode.HTML)
        return
    lines = [
        f"{idx + 1}. <a href=\"{p['url']}\">{p['title']}</a>"
        for idx, p in enumerate(reversed(posts))
    ]
    await message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML, disable_web_page_preview=True)


@Client.on_callback_query(filters.regex("^graph_recreate$"))
async def cb_recreate(client: Client, query: CallbackQuery):
    if not query.from_user:
        return
    uid = query.from_user.id
    title = USER_TITLES.get(uid, DEFAULT_GRAPH_TITLE)
    GRAPH_SESSIONS[uid] = {"title": title, "items": []}
    await query.answer()
    await query.message.reply_text(
        f"New session started with title <b>{title}</b>. Send media or run <code>/cancel</code>.",
        parse_mode=ParseMode.HTML,
    )


@Client.on_message(
    filters.private
    & ~filters.command(["create", "cancel", "done", "setauthor", "settitle", "myposts"]),
    group=1,
)
async def handle_graph_flow(client: Client, message: Message):
    if not message.from_user:
        return
    uid = message.from_user.id
    session = GRAPH_SESSIONS.get(uid)
    if not session:
        return

    media = message.photo or message.animation or message.video or message.document
    if not media:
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
        session["items"].append({
            "url": url,
            "caption": message.caption or "",
            "is_video": is_video,
        })
        await wait.edit_text(
            f"Added item #{len(session['items'])}. Send more media or run <code>/done</code>.",
            parse_mode=ParseMode.HTML,
        )
    except Exception as exc:
        await wait.edit_text(f"Upload failed: <code>{exc}</code>", parse_mode=ParseMode.HTML)
    finally:
        if local_path and os.path.exists(local_path):
            try:
                os.remove(local_path)
            except OSError:
                pass
