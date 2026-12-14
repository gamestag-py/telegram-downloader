# Telegram Downloader

A small Python utility for downloading and exporting posts from Telegram channels using [Telethon](https://github.com/LonamiWebs/Telethon).

The script is designed to work with channels you have access to. It reads posts from a source channel in their original order, sends them to a destination channel, and keeps a progress file so an interrupted run can continue from the last successfully processed post.

## Features

- Connects to Telegram using your own API credentials.
- Reads channel posts from oldest to newest.
- Copies text posts and downloads then uploads media posts.
- Processes posts in batches.
- Retries failed Telegram operations, including handling Telegram flood waits.
- Saves progress after each successfully processed post.
- Resumes from the last saved message ID after restarting.
- Deletes a downloaded local media file after its upload succeeds.
- Keeps a failed media download on disk so it can be inspected or retried.

## Requirements

- Python 3.9 or newer
- A Telegram account
- Telegram API credentials (`api_id` and `api_hash`) from [my.telegram.org](https://my.telegram.org/)
- Access to the source channel and permission to post in the destination channel

## Installation

Clone the repository:

```bash
git clone https://github.com/gamestag-py/telegram-downloader.git
cd telegram-downloader
```

Create and activate a virtual environment (recommended):

**Linux / macOS**
```bash
python3 -m venv venv
source venv/bin/activate
```

**Windows**
```powershell
python -m venv venv
venv\\Scripts\\activate
```

Install Telethon:

```bash
pip install telethon
```

## Configuration

Open the Python script and update the configuration values:

```python
API_ID = 123456
API_HASH = "YOUR_API_HASH"

SESSION_NAME = "channel_exporter"

SOURCE_CHANNEL = "https://t.me/source_channel"
DESTINATION_CHANNEL = "https://t.me/destination_channel"

BATCH_SIZE = 10
DELAY_BETWEEN_POSTS = 1.5
MAX_RETRIES = 5
RETRY_BASE_DELAY = 3
```

Get your API credentials from [my.telegram.org](https://my.telegram.org/). Keep your API hash private. Do not commit credentials or session files to a public repository.

Use a public channel link or an entity that your Telegram account can access. For private channels, the account used to sign in must already be a member. The destination account must have permission to post there.

## Run

Run the script from the project directory:

```bash
python channel_batch_exporter.py
```

On the first run, Telethon will ask you to sign in using your Telegram phone number and verification code. Depending on your account settings, it may also ask for your two-step verification password. The login session is saved locally and reused on later runs.

## Progress and downloads

The script uses these local files and directories:

| Path | Purpose |
| --- | --- |
| `channel_exporter.session` | Telethon login session |
| `export_progress.json` | ID of the last successfully processed source post |
| `downloads/` | Temporary local media downloads |

Progress is saved after each successful post. If the script stops, run it again with the same session and progress file to continue.

**Important:** Keep `export_progress.json` if you want to resume an existing export. Removing it makes the script start from the beginning. Keep the session file private as it can provide access to your Telegram account.

## How it works

1. The script signs in to Telegram and resolves the source and destination channels.
2. It reads source messages in ascending message-ID order, starting after the saved progress ID.
3. It collects messages into batches and processes each post in order.
4. For a media post, it downloads the media locally, uploads it to the destination, and removes the local file after a successful upload.
5. For a text-only post, it sends the text to the destination.
6. It saves the source message ID after each successfully processed post.

The progress file tracks source message IDs, not destination message IDs.

## Notes and limitations

- The script sends a new message to the destination; it does not preserve the original Telegram message ID.
- It does not delete or modify posts in the source channel.
- Telegram may restrict forwarding, downloading, or posting in some chats. The script cannot bypass those restrictions.
- Albums or grouped media may need separate handling; this basic implementation processes messages individually.
- Unsupported or empty messages may be skipped.
- If an upload fails, the downloaded media file is kept locally for inspection. Check the logs before restarting.
- A retry after an ambiguous network failure can result in a duplicate destination post if Telegram accepted the upload but the client did not receive its confirmation.
- Avoid running multiple copies of the script against the same progress file at the same time.

## Troubleshooting

**Flood wait errors**

Telegram can temporarily limit requests. The script waits for the duration returned by Telegram and retries the operation.

**Cannot access a channel**

Make sure the signed-in Telegram account can open the source channel. For a private channel, the account must be a member. Also check that the destination account has posting permission.

**Export starts from an unexpected point**

Check `export_progress.json`. The saved source message ID determines where the next run resumes. Back up the file before changing it.

**Login is requested again**

Check that the session file is still present and that the script is being run from the same working directory.

## Disclaimer

This project is an independent utility and is not affiliated with Telegram. Use it only with channels and content you are authorized to access, download, and repost. Follow Telegram's terms and applicable copyright and privacy laws.

## License

No license has been specified for this repository yet. Until one is added, the project should not be assumed to grant permission to reuse, modify, or distribute its code.
