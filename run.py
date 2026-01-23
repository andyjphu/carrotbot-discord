import asyncio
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

# ---- replyable messages storage ----
# Stores messages that can be replied to: list of discord.Message
replyable_messages: list[discord.Message] = []
MAX_REPLYABLE = 20  # keep last 20 messages

def utcnow() -> datetime:
    return datetime.now(timezone.utc)

# ---- discord setup ----
intents = discord.Intents.default()
intents.message_content = True  # make sure this is enabled in the Developer Portal too
intents.members = True  # needed to list server members - enable in Developer Portal too
intents.voice_states = True  # needed for voice channel operations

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

    # Store message as replyable
    replyable_messages.append(message)
    if len(replyable_messages) > MAX_REPLYABLE:
        replyable_messages.pop(0)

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


# ---- Interactive CLI for manual replies ----
def clear_screen():
    os.system('cls' if os.name == 'nt' else 'clear')


async def async_input(prompt: str) -> str:
    """Run input() in a thread to avoid blocking the event loop."""
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, input, prompt)


# Store defaults for selections
defaults = {
    "main_menu": "/r",
    "reply_person": 0,
    "send_guild": 0,
    "send_channel": 0,
    "send_member": "/n",  # Default to no mention
    "voice_guild": 0,
    "voice_channel": 0,
}


def show_option(index, label, default_value, is_default):
    """Show an option with default marker if applicable."""
    marker = " >" if is_default else "  "
    print(f"{marker}[{index}] {label}")


async def reply_menu():
    """Handle the reply-to-message flow."""
    global defaults
    clear_screen()

    if not replyable_messages:
        print("No messages available to reply to yet.")
        await async_input("\nPress Enter to go back...")
        return

    # Show available people to reply to
    print("--- Select a person to reply to ---")
    print("(Press Enter for default, or type message to send to default)")
    print()
    for i, msg in enumerate(replyable_messages):
        channel_name = getattr(msg.channel, 'name', 'DM')
        preview = msg.content[:50] + "..." if len(msg.content) > 50 else msg.content
        is_default = (i == defaults["reply_person"] and defaults["reply_person"] < len(replyable_messages))
        marker = " >" if is_default else "  "
        print(f"{marker}[{i}] {msg.author.display_name} in #{channel_name}: {preview}")
    print("  /e Go back")

    choice = await async_input("\n> ")
    if choice.lower() == '/e':
        return

    # Empty = use default
    if choice == '':
        msg_index = defaults["reply_person"]
        if msg_index >= len(replyable_messages):
            msg_index = 0
    else:
        try:
            msg_index = int(choice)
            if msg_index < 0 or msg_index >= len(replyable_messages):
                print("Invalid selection.\n")
                return
        except ValueError:
            print("Invalid input.\n")
            return

    defaults["reply_person"] = msg_index
    selected_msg = replyable_messages[msg_index]

    # Stay in conversation loop - custom message by default
    while True:
        clear_screen()

        print(f"--- Chatting with {selected_msg.author.display_name} ---")
        print("(Type a message to send, or use a preset)")
        print()
        for i, resp in enumerate(RESPONSES):
            print(f"  [{i}] {resp}")
        print("  /e End conversation")

        msg_input = await async_input("\n> ")
        if msg_input.lower() == '/e':
            return

        # Check if it's a preset number
        try:
            resp_index = int(msg_input)
            if 0 <= resp_index < len(RESPONSES):
                selected_response = RESPONSES[resp_index]
            else:
                # Treat as custom message
                selected_response = msg_input
        except ValueError:
            # Not a number = custom message
            if not msg_input:
                continue
            selected_response = msg_input

        # Send the reply
        await selected_msg.reply(selected_response, mention_author=False)
        print(f"Sent '{selected_response}' to {selected_msg.author.display_name}!")
        await asyncio.sleep(0.5)


async def send_menu():
    """Handle the send-new-message flow."""
    global defaults
    clear_screen()

    # Get available guilds
    guilds = list(client.guilds)
    if not guilds:
        print("Bot is not in any servers.\n")
        return

    print("--- Select a server ---")
    print("(Press Enter for default)")
    print()
    for i, guild in enumerate(guilds):
        is_default = (i == defaults["send_guild"])
        marker = " >" if is_default else "  "
        print(f"{marker}[{i}] {guild.name}")
    print("  /e Go back")

    guild_choice = await async_input("\n> ")
    if guild_choice.lower() == '/e':
        return

    if guild_choice == '':
        guild_index = defaults["send_guild"]
        if guild_index >= len(guilds):
            guild_index = 0
    else:
        try:
            guild_index = int(guild_choice)
            if guild_index < 0 or guild_index >= len(guilds):
                print("Invalid selection.\n")
                return
        except ValueError:
            print("Invalid input.\n")
            return

    defaults["send_guild"] = guild_index
    selected_guild = guilds[guild_index]
    clear_screen()

    # Get text channels
    text_channels = [ch for ch in selected_guild.channels if isinstance(ch, discord.TextChannel)]
    if not text_channels:
        print("No text channels available.\n")
        return

    print(f"--- Select a channel in {selected_guild.name} ---")
    print("(Press Enter for default)")
    print()
    for i, ch in enumerate(text_channels):
        is_default = (i == defaults["send_channel"])
        marker = " >" if is_default else "  "
        print(f"{marker}[{i}] #{ch.name}")
    print("  /e Go back")

    ch_choice = await async_input("\n> ")
    if ch_choice.lower() == '/e':
        return

    if ch_choice == '':
        ch_index = defaults["send_channel"]
        if ch_index >= len(text_channels):
            ch_index = 0
    else:
        try:
            ch_index = int(ch_choice)
            if ch_index < 0 or ch_index >= len(text_channels):
                print("Invalid selection.\n")
                return
        except ValueError:
            print("Invalid input.\n")
            return

    defaults["send_channel"] = ch_index
    selected_channel = text_channels[ch_index]
    clear_screen()

    # Get members
    members = [m for m in selected_guild.members if not m.bot]
    if not members:
        print("No members found (may need Members Intent enabled).\n")
        return

    print(f"--- Select a member to mention in #{selected_channel.name} ---")
    print("(Press Enter for default)")
    print()
    for i, member in enumerate(members[:20]):
        is_default = (i == defaults["send_member"])
        marker = " >" if is_default else "  "
        print(f"{marker}[{i}] {member.display_name}")
    if len(members) > 20:
        print(f"  ... and {len(members) - 20} more")
    is_no_mention_default = (defaults["send_member"] == "/n")
    marker = " >" if is_no_mention_default else "  "
    print(f"{marker}/n No mention (just send message)")
    print("  /e Go back")

    member_choice = await async_input("\n> ")
    if member_choice.lower() == '/e':
        return

    selected_member = None
    if member_choice == '':
        # Use default
        if defaults["send_member"] == "/n":
            selected_member = None
        elif isinstance(defaults["send_member"], int) and defaults["send_member"] < len(members):
            selected_member = members[defaults["send_member"]]
        else:
            selected_member = None
    elif member_choice.lower() == '/n':
        defaults["send_member"] = "/n"
        selected_member = None
    else:
        try:
            member_index = int(member_choice)
            if member_index < 0 or member_index >= len(members):
                print("Invalid selection.\n")
                return
            defaults["send_member"] = member_index
            selected_member = members[member_index]
        except ValueError:
            print("Invalid input.\n")
            return

    # Stay in conversation loop - custom message by default
    while True:
        clear_screen()

        print(f"--- Chatting in #{selected_channel.name} ---")
        if selected_member:
            print(f"Mentioning: @{selected_member.display_name}")
        print("(Type a message to send, or use a preset)")
        print()

        for i, resp in enumerate(RESPONSES):
            print(f"  [{i}] {resp}")
        print("  /e End conversation")

        msg_input = await async_input("\n> ")
        if msg_input.lower() == '/e':
            return

        # Check if it's a preset number
        try:
            msg_index = int(msg_input)
            if 0 <= msg_index < len(RESPONSES):
                message_text = RESPONSES[msg_index]
            else:
                # Treat as custom message
                message_text = msg_input
        except ValueError:
            # Not a number = custom message
            if not msg_input:
                continue
            message_text = msg_input

        # Send the message
        if selected_member:
            await selected_channel.send(f"<@{selected_member.id}> {message_text}")
            print(f"Sent '{message_text}' mentioning @{selected_member.display_name}!")
        else:
            await selected_channel.send(message_text)
            print(f"Sent '{message_text}'!")
        await asyncio.sleep(0.5)


async def voice_menu():
    """Handle the join voice channel flow."""
    global defaults
    clear_screen()

    # Get available guilds
    guilds = list(client.guilds)
    if not guilds:
        print("Bot is not in any servers.\n")
        await async_input("\nPress Enter to go back...")
        return

    print("--- Select a server ---")
    print("(Press Enter for default)")
    print()
    for i, guild in enumerate(guilds):
        is_default = (i == defaults["voice_guild"])
        marker = " >" if is_default else "  "
        print(f"{marker}[{i}] {guild.name}")
    print("  /e Go back")

    guild_choice = await async_input("\n> ")
    if guild_choice.lower() == '/e':
        return

    if guild_choice == '':
        guild_index = defaults["voice_guild"]
        if guild_index >= len(guilds):
            guild_index = 0
    else:
        try:
            guild_index = int(guild_choice)
            if guild_index < 0 or guild_index >= len(guilds):
                print("Invalid selection.\n")
                await async_input("\nPress Enter to go back...")
                return
        except ValueError:
            print("Invalid input.\n")
            await async_input("\nPress Enter to go back...")
            return

    defaults["voice_guild"] = guild_index
    selected_guild = guilds[guild_index]
    clear_screen()

    # Get voice channels
    voice_channels = [ch for ch in selected_guild.channels if isinstance(ch, discord.VoiceChannel)]
    if not voice_channels:
        print("No voice channels available.\n")
        await async_input("\nPress Enter to go back...")
        return

    print(f"--- Select a voice channel in {selected_guild.name} ---")
    print("(Press Enter for default)")
    print()

    # Show current connection status
    current_vc = selected_guild.voice_client
    if current_vc and current_vc.is_connected():
        print(f"Currently connected to: {current_vc.channel.name}")
        print()

    for i, ch in enumerate(voice_channels):
        is_default = (i == defaults["voice_channel"])
        marker = " >" if is_default else "  "
        member_count = len(ch.members)
        print(f"{marker}[{i}] {ch.name} ({member_count} member{'s' if member_count != 1 else ''})")

    if current_vc and current_vc.is_connected():
        print("  /d Disconnect from voice")
    print("  /e Go back")

    ch_choice = await async_input("\n> ")
    if ch_choice.lower() == '/e':
        return

    if ch_choice.lower() == '/d':
        if current_vc and current_vc.is_connected():
            await current_vc.disconnect()
            print("Disconnected from voice channel.")
        else:
            print("Not connected to any voice channel.")
        await async_input("\nPress Enter to continue...")
        return

    if ch_choice == '':
        ch_index = defaults["voice_channel"]
        if ch_index >= len(voice_channels):
            ch_index = 0
    else:
        try:
            ch_index = int(ch_choice)
            if ch_index < 0 or ch_index >= len(voice_channels):
                print("Invalid selection.\n")
                await async_input("\nPress Enter to go back...")
                return
        except ValueError:
            print("Invalid input.\n")
            await async_input("\nPress Enter to go back...")
            return

    defaults["voice_channel"] = ch_index
    selected_vc = voice_channels[ch_index]

    # Join the voice channel
    try:
        # Disconnect from current VC in this guild if connected
        if current_vc and current_vc.is_connected():
            await current_vc.disconnect()

        await selected_vc.connect()
        print(f"Joined voice channel: {selected_vc.name}")
    except Exception as e:
        print(f"Failed to join voice channel: {e}")

    await async_input("\nPress Enter to continue...")


async def interactive_menu():
    """Main interactive CLI menu."""
    global defaults
    await client.wait_until_ready()

    while not client.is_closed():
        try:
            clear_screen()
            print("--- Main Menu ---")
            print("(Press Enter for default)")
            print()
            is_r_default = (defaults["main_menu"] == "/r")
            is_s_default = (defaults["main_menu"] == "/s")
            is_v_default = (defaults["main_menu"] == "/v")
            print(f"{' >' if is_r_default else '  '}/r Reply to a message")
            print(f"{' >' if is_s_default else '  '}/s Send new message")
            print(f"{' >' if is_v_default else '  '}/v Join voice channel")

            choice = await async_input("\n> ")

            if choice == '':
                choice = defaults["main_menu"]

            if choice.lower() == '/s':
                defaults["main_menu"] = "/s"
                await send_menu()
            elif choice.lower() == '/r':
                defaults["main_menu"] = "/r"
                await reply_menu()
            elif choice.lower() == '/v':
                defaults["main_menu"] = "/v"
                await voice_menu()

        except Exception as e:
            print(f"Error: {e}\n")


token = os.getenv("DISCORD_TOKEN")
if not token:
    raise RuntimeError("DISCORD_TOKEN env var not set")


async def main():
    async with client:
        # Start the interactive menu as a background task
        client.loop.create_task(interactive_menu())
        await client.start(token.strip())


asyncio.run(main())
