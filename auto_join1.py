import asyncio
import json
import os
import re
import sys
from telethon import TelegramClient, errors
from telethon.tl.functions.channels import JoinChannelRequest, GetFullChannelRequest
from telethon.tl.functions.messages import ImportChatInviteRequest

CONFIG_FILE = "config.json"
SESSION_NAME = "tg_session"

def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return None

def save_config(config):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)

def extract_invite_hash(link: str):
    m = re.search(r'(joinchat/|\\+)([A-Za-z0-9_-]{5,})$', link)
    if m:
        return m.group(2)
    m2 = re.search(r't.me/(joinchat/)?([A-Za-z0-9_-]{5,})', link)
    return m2.group(2) if m2 else None

async def join_by_username(client, username):
    username = username.lstrip("@")
    try:
        await client(JoinChannelRequest(username))
        print(f"[OK] Приєднався до @{username}")
        return True
    except errors.UserAlreadyParticipantError:
        print(f"[SKIP] Вже учасник @{username}")
        return True
    except Exception as e:
        print(f"[ERR] Не вдалось приєднатися до @{username}: {e}")
        return False

async def join_by_invite(client, link):
    invite_hash = extract_invite_hash(link)
    if not invite_hash:
        print(f"[ERR] Не знайдено хеш у {link}")
        return False
    try:
        await client(ImportChatInviteRequest(invite_hash))
        print(f"[OK] Приєднався через invite-link: {link}")
        return True
    except errors.UserAlreadyParticipantError:
        print(f"[SKIP] Вже учасник {link}")
        return True
    except Exception as e:
        print(f"[ERR] Не вдалось приєднатися по invite: {e}")
        return False

async def join_linked_chat(client, username):
    try:
        full_channel = await client(GetFullChannelRequest(username))
        if full_channel.full_chat and getattr(full_channel.full_chat, "linked_chat_id", None):
            linked_chat_id = full_channel.full_chat.linked_chat_id
            entity = await client.get_entity(linked_chat_id)
            try:
                await client(JoinChannelRequest(entity))
                print(f"[OK] Приєднався до чату обговорень: {entity.title}")
            except errors.UserAlreadyParticipantError:
                print(f"[SKIP] Вже у чаті обговорень: {entity.title}")
            except Exception as e:
                print(f"[ERR] Не вдалось приєднатися до чату обговорень: {e}")
        else:
            print(f"[INFO] У @{username} немає пов’язаного чату")
    except Exception as e:
        print(f"[ERR] Не вдалося отримати інформацію про @{username}: {e}")

async def join_targets(api_id, api_hash, targets):
    client = TelegramClient(SESSION_NAME, api_id, api_hash)
    await client.start()

    for target in targets:
        target = target.strip()
        if not target:
            continue

        success = False
        if "joinchat" in target or target.startswith("https://t.me/"):
            success = await join_by_invite(client, target)
        else:
            success = await join_by_username(client, target)

        if success and not ("joinchat" in target or target.startswith("https://t.me/")):
            await join_linked_chat(client, target.lstrip("@"))

    await client.disconnect()

def input_new_config():
    api_id = input("Введіть API ID: ").strip()
    api_hash = input("Введіть API HASH: ").strip()
    print("Введіть канали/чати (по одному в рядку), після завершення введіть пустий рядок:")
    targets = []
    while True:
        line = input("> ").strip()
        if not line:
            break
        targets.append(line)
    config = {
        "api_id": api_id,
        "api_hash": api_hash,
        "targets": targets
    }
    save_config(config)
    return config

def main():
    config = None
    if os.path.exists(CONFIG_FILE):
        print("=== Знайдено збережені налаштування ===")
        choice = input("Введіть 1 щоб використати їх, або 2 щоб ввести нові: ").strip()
        if choice == "1":
            config = load_config()
        elif choice == "2":
            config = input_new_config()
        else:
            print("Невірний вибір. Вихід.")
            sys.exit(0)
    else:
        print("=== Налаштування вперше ===")
        config = input_new_config()

    asyncio.run(join_targets(config["api_id"], config["api_hash"], config["targets"]))

if __name__ == "__main__":
    main()
