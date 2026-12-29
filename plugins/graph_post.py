import os
import re
from typing import Dict, List, Tuple

import aiohttp
from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

# user_id -> {"step": "title" | "media", "title": str, "items": list[dict]}
GRAPH_SESSIONS: Dict[int, Dict] = {}
# Fallback in-memory store (replace with your database/database.py helpers)
USER_AUTHORS: Dict[int, Tuple[str, str]] = {}
USER_POSTS: Dict[int, List[Dict]] = {}

GRAPH_API = "https://api.graph.org"


def _slug_preview(title: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9]+", "-", title.strip()).strip("-")
    return clean or "Post"


async def _upload_to_catbox(file_path: str) -> str:
    async with aiohttp.ClientSession() as session:
        data = aiohttp.FormData()
        data.add_field("reqtype", "fileupload")
        with open(file_path, "rb") as f:
            data.add_field("fileToUpload", f, filename=os.path.basename(file_path))
        async with session.post("https://catbox.moe/user/api.php", data=data, timeout=60) as resp:
            url = (await resp.text()).strip()
            if resp.status != 200 or not url.startswith("http"):
                raise RuntimeError(f"Media upload failed: {url}")
            return url


async def _create_graph_account(short_name: str = "LinkSharing") -> str:
    async with aiohttp.ClientSession() as session:
        async with session.post(
            f"{GRAPH_API}/createAccount",
            data={"short_name": short_name, "author_name": short_name},
            timeout=30,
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
        caption = item.get("caption") or ""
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
    async with aiohttp.ClientSession() as session:
        async with session.post(f"{GRAPH_API}/createPage", json=payload, timeout=30) as resp:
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
        await message.reply_text("Current `/create` session cancel kar diya gaya hai.")
    else:
        await message.reply_text("Koi active session nahi chal raha.")


@Client.on_message(filters.private & filters.command("create"))
async def start_create_graph(client: Client, message: Message):
    if not message.from_user:
        return
    uid = message.from_user.id
    GRAPH_SESSIONS[uid] = {"step": "title", "title": "", "items": []}
    await message.reply_text(
        "Post ka **Title** bhejo (isi se link ka slug banega, jaise `Premium Post`).\n"
        "Cancel karne ke liye `/cancel` bhejo."
    )


@Client.on_message(filters.private & filters.command("setauthor"))
async def set_graph_author(client: Client, message: Message):
    if not message.from_user or not message.text:
        return
    uid = message.from_user.id
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.reply_text("Usage: `/setauthor Author Name | https://t.me/channel`")
        return
    parts = [p.strip() for p in args[1].split("|", 1)]
    name = parts[0]
    url = parts[1] if len(parts) > 1 and parts[1].startswith("http") else "https://t.me"
    USER_AUTHORS[uid] = (name, url)
    await message.reply_text(f"Author set ho gaya: **{name}**")


@Client.on_message(filters.private & filters.command("done"))
async def finish_create_graph(client: Client, message: Message):
    if not message.from_user:
        return
    uid = message.from_user.id
    session = GRAPH_SESSIONS.get(uid)
    if not session or session["step"] != "media":
        await message.reply_text("Pehle `/create` se post start karo.")
        return
    if not session["items"]:
        await message.reply_text("Kam se kam 1 media item bhejo ya `/cancel` karo.")
        return

    status = await message.reply_text("Graph.org page publish ho raha hai...")
    try:
        token = os.getenv("GRAPH_TOKEN") or await _create_graph_account()
        author_name, author_url = USER_AUTHORS.get(uid, ("Graph Bot", "https://t.me"))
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
        await status.edit_text(f"Post ready hai:\n`{url}`", reply_markup=buttons)
    except Exception as e:
        await status.edit_text(f"Error: `{e}`")


@Client.on_message(filters.private & filters.command("myposts"))
async def my_graph_posts(client: Client, message: Message):
    if not message.from_user:
        return
    uid = message.from_user.id
    posts = USER_POSTS.get(uid, [])[-10:]
    if not posts:
        await message.reply_text("Abhi tak koi Graph post save nahi hai.")
        return
    lines = [f"{i+1}. [{p['title']}]({p['url']})" for i, p in enumerate(reversed(posts))]
    await message.reply_text("\n".join(lines), disable_web_page_preview=True)


@Client.on_callback_query(filters.regex("^graph_recreate$"))
async def cb_recreate(client: Client, query):
    if not query.from_user:
        return
    uid = query.from_user.id
    GRAPH_SESSIONS[uid] = {"step": "title", "title": "", "items": []}
    await query.answer()
    await query.message.reply_text("Naya **Title** bhejo (ya `/cancel`).")


@Client.on_message(
    filters.private
    & ~filters.command(["create", "cancel", "done", "setauthor", "myposts"]),
    group=1,
)
async def handle_graph_flow(client: Client, message: Message):
    if not message.from_user:
        return
    uid = message.from_user.id
    session = GRAPH_SESSIONS.get(uid)
    if not session:
        return

    if session["step"] == "title":
        if not message.text:
            await message.reply_text("Text title bhejo ya `/cancel`.")
            return
        title = message.text.strip()
        session["title"] = title
        session["step"] = "media"
        await message.reply_text(
            f"Title set: **{title}** (preview slug: `{_slug_preview(title)}`)\n"
            "Ab photo, GIF, ya video bhejo (caption ke sath). Multiple ke liye bhejte raho, phir `/done`."
        )
        return

    media = message.photo or message.animation or message.video or message.document
    if not media:
        await message.reply_text("Photo/GIF/Video bhejo, `/done` se publish karo, ya `/cancel`.")
        return

    wait = await message.reply_text("Media upload ho raha hai...")
    local_path = await message.download()
    try:
        url = await _upload_to_catbox(local_path)
        is_video = bool(
            message.video
            or (message.document and (message.document.mime_type or "").startswith("video/"))
        )
        session["items"].append({"url": url, "caption": message.caption or "", "is_video": is_video})
        await wait.edit_text(
            f"Added ({len(session['items'])}). Aur media bhejo ya publish ke liye `/done`."
        )
    except Exception as e:
        await wait.edit_text(f"Upload fail: `{e}`")
    finally:
        if local_path and os.path.exists(local_path):
            os.remove(local_path)
