import asyncio
import json
import logging
from pathlib import Path

from telethon import TelegramClient
from telethon.errors import FloodWaitError

# ---------------- CONFIG ----------------
API_ID = 123456                 # Replace with your Telegram API ID
API_HASH = "YOUR_API_HASH"       # Replace with your Telegram API hash

# GET API ID AND HASH FROM https://my.telegram.org -> LOGIN -> CREATE APP 

SESSION_NAME = "channel_exporter"

SOURCE_CHANNEL = "https://t.me/source_channel"
DESTINATION_CHANNEL = "https://t.me/destination_channel"

BATCH_SIZE = 10
DELAY_BETWEEN_POSTS = 1.5
MAX_RETRIES = 5
RETRY_BASE_DELAY = 3

DOWNLOAD_DIR = Path("downloads")
PROGRESS_FILE = Path("export_progress.json")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)
log = logging.getLogger("channel-exporter")


def load_last_id():
    if not PROGRESS_FILE.exists():
        return 0
    try:
        data = json.loads(PROGRESS_FILE.read_text(encoding="utf-8"))
        return int(data.get("last_successful_message_id", 0))
    except (ValueError, OSError, json.JSONDecodeError):
        log.warning("Could not read progress file; starting from the beginning.")
        return 0


def save_last_id(message_id):
    temp_file = PROGRESS_FILE.with_suffix(".tmp")
    temp_file.write_text(
        json.dumps({"last_successful_message_id": message_id}, indent=2),
        encoding="utf-8"
    )
    temp_file.replace(PROGRESS_FILE)


async def retry(label, operation, *args, **kwargs):
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            return await operation(*args, **kwargs)
        except FloodWaitError as exc:
            wait_seconds = exc.seconds + 1
            log.warning(
                "%s: Telegram FloodWait %ss (attempt %s/%s)",
                label, exc.seconds, attempt, MAX_RETRIES
            )
            if attempt == MAX_RETRIES:
                raise
            await asyncio.sleep(wait_seconds)
        except Exception as exc:
            if attempt == MAX_RETRIES:
                log.error("%s failed after %s attempts: %s", label, MAX_RETRIES, exc)
                raise
            wait_seconds = RETRY_BASE_DELAY * (2 ** (attempt - 1))
            log.warning(
                "%s failed (attempt %s/%s): %s; retrying in %ss",
                label, attempt, MAX_RETRIES, exc, wait_seconds
            )
            await asyncio.sleep(wait_seconds)


async def export_one_post(client, source, destination, message):
    """Copy one post by downloading media locally, then uploading it."""
    text = message.message or ""

    if message.media:
        DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
        local_path = DOWNLOAD_DIR / f"{message.id}"

        downloaded_path = await retry(
            f"Download source post {message.id}",
            client.download_media,
            message,
            file=str(local_path)
        )

        if not downloaded_path:
            raise RuntimeError(f"Telegram returned no downloaded file for post {message.id}")

        downloaded_path = Path(downloaded_path)

        try:
            await retry(
                f"Upload post {message.id}",
                client.send_file,
                destination,
                str(downloaded_path),
                caption=text or None,
                force_document=False
            )
        except Exception:
            log.error("Upload failed; keeping local file: %s", downloaded_path)
            raise
        else:
            downloaded_path.unlink(missing_ok=True)
            log.info("Uploaded post %s; deleted local file", message.id)

    elif text.strip():
        await retry(
            f"Send text post {message.id}",
            client.send_message,
            destination,
            text,
            link_preview=bool(message.web_preview)
        )
        log.info("Copied text post %s", message.id)
    else:
        log.info("Skipping empty or unsupported post %s", message.id)


async def main():
    if API_ID == 123456 or API_HASH == "YOUR_API_HASH":
        raise ValueError("Set API_ID and API_HASH before running the script.")

    client = TelegramClient(SESSION_NAME, API_ID, API_HASH)
    await client.start()

    try:
        source = await retry("Resolve source channel", client.get_entity, SOURCE_CHANNEL)
        destination = await retry(
            "Resolve destination channel", client.get_entity, DESTINATION_CHANNEL
        )

        last_id = load_last_id()
        log.info("Starting after source message ID %s", last_id)

        batch = []
        processed = 0
        failed = False

        async for message in client.iter_messages(
            source,
            reverse=True,
            min_id=last_id
        ):
            if message.id <= last_id:
                continue

            batch.append(message)

            if len(batch) < BATCH_SIZE:
                continue

            log.info("Processing batch: source IDs %s to %s", batch[0].id, batch[-1].id)

            for post in batch:
                try:
                    await export_one_post(client, source, destination, post)
                    save_last_id(post.id)
                    last_id = post.id
                    processed += 1
                except Exception:
                    log.exception(
                        "Stopping at source post %s. Progress is saved through ID %s.",
                        post.id, last_id
                    )
                    failed = True
                    break

                await asyncio.sleep(DELAY_BETWEEN_POSTS)

            batch.clear()
            if failed:
                break

            log.info("Batch complete. Moving to the next %s posts.", BATCH_SIZE)

        if batch and not failed:
            log.info("Processing final batch of %s posts", len(batch))
            for post in batch:
                try:
                    await export_one_post(client, source, destination, post)
                    save_last_id(post.id)
                    last_id = post.id
                    processed += 1
                except Exception:
                    log.exception(
                        "Stopping at source post %s. Progress is saved through ID %s.",
                        post.id, last_id
                    )
                    failed = True
                    break

                await asyncio.sleep(DELAY_BETWEEN_POSTS)

        log.info("Finished this run. Successfully processed %s posts.", processed)
        log.info("Last successful source message ID: %s", last_id)
        if failed:
            log.warning("A post failed. Fix the issue and rerun; it will resume from saved progress.")

    finally:
        await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
