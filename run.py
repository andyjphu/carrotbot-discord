import os
import random
from datetime import datetime, timedelta, timezone

import discord
import dotenv
dotenv.load_dotenv()

# ---- config ----
SPAN = timedelta(minutes=0.25)
WHO_PROB = 1
RESPONSES = ["asked", "cares", "farted", "gooned", "sharted"]

def utcnow() -> datetime:
    return datetime.now(timezone.utc)

# ---- discord setup ----
intents = discord.Intents.default()
intents.message_content = True  # make sure this is enabled in the Developer Portal too

client = discord.Client(intents=intents)

# channel_id -> {"active_until": datetime, "waiting_for_response": bool}
channel_state: dict[int, dict[str, object]] = {}

@client.event
async def on_ready():
    print(f"Logged in as {client.user} (id={client.user.id})")

@client.event
async def on_message(message: discord.Message):
    # ignore bots (including self)
    if message.author.bot:
        return

    now = utcnow()
    cid = message.channel.id

    state = channel_state.get(cid)
    if state is None or now > state["active_until"]:
        # start a new fixed 3-minute span for this channel
        state = {"active_until": now + SPAN, "waiting_for_response": False}
        channel_state[cid] = state

    # If we previously said "who", then any next message counts as "a response in chat"
    if state["waiting_for_response"] and now <= state["active_until"]:
        word = random.choice(RESPONSES)
        await message.reply(word, mention_author=False)
        state["waiting_for_response"] = False
        return

    # Otherwise, for any message in the active 3-minute span: 50% chance to say "who"
    if now <= state["active_until"] and random.random() < WHO_PROB:
        await message.reply("who", mention_author=False)
        state["waiting_for_response"] = True


token = os.getenv("DISCORD_TOKEN")
if not token:
    raise RuntimeError("DISCORD_TOKEN env var not set")

client.run(token.strip())
