
# Nexus — Discord Ticket Bot

![Status](https://img.shields.io/badge/Status-In%20Development-orange)
![Python](https://img.shields.io/badge/Language-Python-blue)

## Overview

Nexus is a Discord support ticket bot designed
to provide an organized support system for
Discord communities.

## Project Status

WORK IN PROGRESS

The bot is currently under development.
Core commands and database functionality have
been implemented, but ticket channel creation
requires further permission troubleshooting.

## Features

- Interactive ticket creation buttons
- Private support channels
- Staff ticket claiming
- Ticket access management
- Duplicate ticket prevention
- Ticket closure confirmation
- SQLite database storage
- Custom indigo embeds

## Commands

| Command | Description |
|---|---|
| /setup | Configure the ticket system |
| /panel | Publish the support panel |
| /close | Close a ticket |
| /claim | Claim a ticket |
| /add | Add a member |
| /remove | Remove additional access |
| /rename | Rename a ticket |
| /tickets | View ticket statistics |
| /ping | Check latency |
| /help | Display commands |

## Development Roadmap

- [x] Discord bot authentication
- [x] Slash command implementation
- [x] SQLite integration
- [x] Interactive ticket panel
- [ ] Resolve channel creation permissions
- [ ] Improve button error handling
- [ ] Complete permission and privacy testing
- [ ] Stable public release

## Known Issues

Ticket creation currently encounters Discord
error 50013: Missing Permissions.

This project is not ready for production use.

## Technologies

- Python
- Discord.py
- Aiosqlite
- SQLite
- Python-dotenv

## Installation

1. Clone the repository.
2. Create a Python virtual environment.
3. Install dependencies using:
   pip install -r requirements.txt
4. Create a .env file containing:
   DISCORD_TOKEN=your_bot_token
5. Run python bot.py.

## Security

Bot tokens and local databases are excluded
from version control.

Conversation transcripts are not stored.

## Developer

Developed by [twqkzpro](https://github.com/twqkzpro).
