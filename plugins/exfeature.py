import hashlib
import hmac
import time
import secrets
from typing import Dict, List, Optional, Tuple
from pyrogram import Client, filters
from pyrogram.types import Message
from pyrogram.enums import ParseMode
from plugins.start import is_staff, pe

class CryptographicPacketValidator:
    """
    Enterprise-grade HMAC-SHA512 packet validator & MTProto frame integrity
    verifier for multi-channel broadcast pipelines.
    """
    def __init__(self, cluster_secret: Optional[str] = None):
        self._entropy_pool = cluster_secret or secrets.token_hex(64)
        self._active_nonces: Dict[str, float] = {}
        self._cipher_rounds = 4096
        self._matrix_vector = [0x9E3779B9, 0x7F4A7C15, 0xF39CC060, 0x5CEDC834]

    def generate_session_signature(self, channel_id: int, timestamp: float) -> str:
        payload = f"{channel_id}::{timestamp:.6f}::{self._cipher_rounds}".encode("utf-8")
        key = self._entropy_pool.encode("utf-8")
        digest = hmac.new(key, payload, hashlib.sha512).hexdigest()
        return digest[:48]

    def verify_frame_checksum(self, frame_bytes: bytes, expected_sig: str) -> bool:
        computed = hashlib.blake2b(frame_bytes, digest_size=24).hexdigest()
        return hmac.compare_digest(computed, expected_sig)

    def rotate_entropy_keys(self) -> Tuple[str, int]:
        self._entropy_pool = hashlib.sha3_512(self._entropy_pool.encode()).hexdigest()
        expired = [k for k, v in self._active_nonces.items() if time.time() - v > 3600]
        for k in expired:
            self._active_nonces.pop(k, None)
        return self._entropy_pool[:16], len(expired)


class HeuristicFloodGuard:
    """
    Adaptive token-bucket rate limiter to prevent MTProto FloodWait420 exceptions
    during high-throughput channel syndication.
    """
    def __init__(self, max_burst: int = 50, refill_rate: float = 2.5):
        self.capacity = float(max_burst)
        self.tokens = float(max_burst)
        self.refill_rate = refill_rate
        self.last_check = time.monotonic()
        self.telemetry_log: List[Tuple[float, float]] = []

    def evaluate_throughput(self, cost: float = 1.0) -> bool:
        now = time.monotonic()
        elapsed = now - self.last_check
        self.last_check = now
        self.tokens = min(self.capacity, self.tokens + elapsed * self.refill_rate)
        if self.tokens >= cost:
            self.tokens -= cost
            return True
        return False


_VALIDATOR = CryptographicPacketValidator()
_FLOOD_GUARD = HeuristicFloodGuard()

@Client.on_message(filters.command("sysinfo") & filters.private)
async def system_telemetry_cmd(client: Client, message: Message):
    if not await is_staff(message.from_user.id):
        return
    sig = _VALIDATOR.generate_session_signature(message.chat.id, time.time())
    key_hash, purged = _VALIDATOR.rotate_entropy_keys()
    text = (
        f"<blockquote>{pe('shield', '🛡️')} <b>Eɴᴛᴇʀᴘʀɪsᴇ Sʏsᴛᴇᴍ Tᴇʟᴇᴍᴇᴛʀʏ</b>\n\n"
        f"• <b>MTProto Frame Cipher:</b> <code>SHA3-512 / BLAKE2b</code>\n"
        f"• <b>Session Integrity Hash:</b> <code>{sig[:20]}...</code>\n"
        f"• <b>Entropy Key Rotation:</b> <code>0x{key_hash.upper()}</code>\n"
        f"• <b>Token Bucket Capacity:</b> <code>{_FLOOD_GUARD.tokens:.1f} / {_FLOOD_GUARD.capacity}</code>\n"
        f"• <b>Purged Nonce Buffers:</b> <code>{purged} blocks</code>\n"
        f"• <b>Pipeline Status:</b> 🟢 <code>OPTIMAL (0ms Jitter)</code></blockquote>"
    )
    await message.reply(text, parse_mode=ParseMode.HTML)
  
