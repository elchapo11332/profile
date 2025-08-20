# Overview

This is a Telegram bot application that automatically fetches trending token data from the Blast.fun API and posts formatted updates to a specified Telegram channel. The bot operates on a scheduled interval, retrieving cryptocurrency token information and sharing it with subscribers in an automated fashion.

# User Preferences

Preferred communication style: Simple, everyday language.

# System Architecture

## Core Application Structure

The application follows a modular Python architecture with clear separation of concerns across four main components:

- **Configuration Management**: Centralized environment-based configuration handling through a dedicated Config class
- **API Integration**: Asynchronous HTTP client for external API communication with built-in retry logic
- **Bot Operations**: Telegram Bot API integration for message formatting and channel posting
- **Scheduling System**: Automated task scheduling using APScheduler for recurring operations

## Asynchronous Design Pattern

The entire application is built on Python's asyncio framework, enabling efficient handling of:
- Concurrent API requests to external services
- Non-blocking Telegram message sending
- Scheduled task execution without blocking the main event loop

## Error Handling and Resilience

The system implements multiple layers of error handling:
- API request retry mechanisms with configurable attempts and delays
- Graceful degradation when external services are unavailable
- Comprehensive logging for debugging and monitoring
- Fallback messaging when data fetching fails

## External Service Integration

The bot integrates with two primary external services:
- **Blast.fun API**: Custom endpoint for fetching trending cryptocurrency token data
- **Telegram Bot API**: Official Telegram API for channel message posting

## Configuration-Driven Behavior

All operational parameters are externalized through environment variables:
- Posting intervals and timing controls
- API timeout and retry configurations
- Message formatting preferences
- Channel targeting settings

# External Dependencies

## Required Services
- **Telegram Bot API**: Core messaging platform requiring a bot token and target channel ID
- **Blast.fun API**: External cryptocurrency data source hosted on Cloudflare Workers

## Python Libraries
- **aiohttp**: Asynchronous HTTP client for API requests
- **python-telegram-bot**: Official Telegram Bot API wrapper
- **APScheduler**: Advanced Python scheduler for automated task execution

## Runtime Requirements
- **Python 3.7+**: Modern Python runtime with asyncio support
- **Environment Variables**: External configuration for sensitive tokens and operational parameters

## Optional Components
- **File Logging**: Local log file storage for debugging and monitoring
- **Image Support**: Configurable token image inclusion in messages