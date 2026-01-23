# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Running the Bot

```bash
python run.py
```

Requires `DISCORD_TOKEN` in `.env` file. The bot also requires the Message Content Intent enabled in the Discord Developer Portal.

## Dependencies

- discord.py
- python-dotenv

## Architecture

Single-file Discord bot (`run.py`) with two main features:

1. **Automatic "who" replies**: Within a configurable time span (`SPAN`), the bot randomly replies "who" to messages, then follows up with a random response from `RESPONSES` when someone replies.

2. **Interactive CLI menu**: Press Enter while the bot is running to manually select a person from recent messages and send them a specific response. Last 20 messages are stored in `replyable_messages`.

### Key State

- `channel_state`: Per-channel dict tracking active time windows and whether bot is waiting for a response
- `replyable_messages`: List of recent discord.Message objects for manual reply feature

### Configuration

All config is at the top of `run.py`:
- `SPAN`: Time window duration
- `WHO_PROB`: Probability of saying "who" (0-1)
- `RESPONSES`: List of follow-up responses
