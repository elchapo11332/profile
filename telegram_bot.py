"""
Telegram Bot implementation for sending trending token updates
Handles message formatting, sending, and error recovery
"""

import asyncio
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
import aiohttp
import json

from api_client import BlastFunAPIClient
from formatters import MessageFormatter

logger = logging.getLogger(__name__)

class TrendingTokensBot:
    """Telegram bot for posting trending token updates"""
    
    def __init__(self, config):
        self.config = config
        self.bot_token = config.BOT_TOKEN
        self.api_client = BlastFunAPIClient(config)
        self.formatter = MessageFormatter(config)
        self.last_update_time: Optional[datetime] = None
        self.last_message_id: Optional[int] = None  # Store last message ID for editing
        self.last_message_is_photo: bool = False  # Track if last message has photo
        self.session = None
        # Initialize buy alert monitor (will be set after bot is created)
        self.buy_alert_monitor: Optional[Any] = None
        # Initialize transaction monitor (will be set after bot is created)
        self.transaction_monitor: Optional[Any] = None
        
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session
        
    async def send_trending_update(self) -> bool:
        """Send trending tokens update to channel"""
        try:
            logger.info("Fetching trending tokens data...")
            
            # Fetch trending tokens and bonding curve tokens in parallel
            tokens = await self.api_client.get_trending_tokens()
            bonding_tokens = await self.api_client.get_bonding_curve_tokens()
            
            if not tokens:
                logger.warning("No token data available, skipping update")
                return False
            
            # Limit to top N tokens
            top_tokens = tokens[:self.config.MAX_TOKENS_DISPLAY]
            
            if not top_tokens:
                logger.warning("No processed tokens available, skipping update")
                return False
            
            # Format message with bonding curve data
            message = self.formatter.format_trending_tokens_message(top_tokens, bonding_tokens)
            
            # Always try to edit existing message first, only send new if no message exists
            if self.last_message_id:
                success = await self._edit_message_with_retry(message)
            else:
                # For initial post, check if image exists and send with photo
                import os
                photo_path = self.config.POST_IMAGE_PATH
                if os.path.exists(photo_path):
                    logger.info("Sending initial post with image...")
                    success = await self._send_photo_with_retry(photo_path, message)
                else:
                    logger.info("No image found, sending text message...")
                    success = await self._send_message_with_retry(message)
            
            if success:
                self.last_update_time = datetime.now()
                logger.info(f"Successfully updated message with {len(top_tokens)} tokens")
                
                # Check for buy alerts on top trending token
                if self.buy_alert_monitor:
                    try:
                        await self.buy_alert_monitor.check_buy_activity(top_tokens)
                    except Exception as e:
                        logger.error(f"Error checking buy alerts: {e}")
                
                # Update transaction monitor with current trending tokens
                if self.transaction_monitor:
                    try:
                        await self.transaction_monitor.update_monitored_tokens(top_tokens)
                    except Exception as e:
                        logger.error(f"Error updating transaction monitor: {e}")
            
            return success
            
        except Exception as e:
            logger.error(f"Error sending trending update: {e}", exc_info=True)
            
            # Send error notification
            error_message = self.formatter.format_error_message(
                "🚨 Bot Error",
                f"Failed to send trending update: {str(e)}"
            )
            await self._send_message_with_retry(error_message)
            return False
    
    async def _send_photo_with_retry(self, photo_path: str, caption: str, max_retries: int = 3) -> bool:
        """Send photo message with retry logic"""
        import os
        if not os.path.exists(photo_path):
            logger.warning(f"Photo not found: {photo_path}, falling back to text message")
            return await self._send_message_with_retry(caption)
            
        for attempt in range(max_retries):
            try:
                # Rate limiting
                if attempt > 0:
                    await asyncio.sleep(self.config.MESSAGE_RATE_LIMIT)
                
                url = f"https://api.telegram.org/bot{self.bot_token}/sendPhoto"
                
                session = await self._get_session()
                
                # Prepare multipart form data
                with open(photo_path, 'rb') as photo_file:
                    form_data = aiohttp.FormData()
                    form_data.add_field('chat_id', self.config.CHANNEL_ID)
                    form_data.add_field('caption', caption)
                    form_data.add_field('parse_mode', 'HTML')
                    form_data.add_field('photo', photo_file, filename='trending_tokens.jpg')
                    
                    async with session.post(url, data=form_data) as response:
                        if response.status == 200:
                            result = await response.json()
                            self.last_message_id = result['result']['message_id']
                            self.last_message_is_photo = True
                            logger.info(f"Photo message sent successfully to {self.config.CHANNEL_ID}, ID: {self.last_message_id}")
                            return True
                        else:
                            response_text = await response.text()
                            logger.error(f"Failed to send photo: {response.status} - {response_text}")
                            
                            if "chat not found" in response_text.lower():
                                logger.error(f"Channel not found: {self.config.CHANNEL_ID}")
                                return False
                            
            except Exception as e:
                logger.error(f"Unexpected error sending photo: {e}")
                if attempt == max_retries - 1:
                    logger.info("Falling back to text-only message...")
                    return await self._send_message_with_retry(caption)
                await asyncio.sleep(2 ** attempt)
        
        logger.error(f"Failed to send photo after {max_retries} attempts, falling back to text")
        return await self._send_message_with_retry(caption)

    async def _send_message_with_retry(self, message: str, max_retries: int = 3) -> bool:
        """Send message with retry logic and rate limiting"""
        for attempt in range(max_retries):
            try:
                # Rate limiting
                if attempt > 0:
                    await asyncio.sleep(self.config.MESSAGE_RATE_LIMIT)
                
                url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
                
                payload = {
                    "chat_id": self.config.CHANNEL_ID,
                    "text": message,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": True
                }
                
                session = await self._get_session()
                async with session.post(url, json=payload) as response:
                    if response.status == 200:
                        result = await response.json()
                        # Don't overwrite photo message IDs with text messages
                        if not self.last_message_is_photo:
                            self.last_message_id = result['result']['message_id']
                        logger.info(f"Message sent successfully to {self.config.CHANNEL_ID}, ID: {result['result']['message_id']}")
                        return True
                    else:
                        response_text = await response.text()
                        logger.error(f"Failed to send message: {response.status} - {response_text}")
                        
                        if "chat not found" in response_text.lower():
                            logger.error(f"Channel not found: {self.config.CHANNEL_ID}")
                            return False
                        elif "bot was blocked" in response_text.lower():
                            logger.error("Bot was blocked by the channel")
                            return False
                        
                await asyncio.sleep(2 ** attempt)
                        
            except Exception as e:
                logger.error(f"Unexpected error sending message: {e}")
                await asyncio.sleep(2 ** attempt)
        
        logger.error(f"Failed to send message after {max_retries} attempts")
        return False
    
    async def _edit_message_with_retry(self, message: str, max_retries: int = 3) -> bool:
        """Edit existing message with retry logic"""
        if not self.last_message_id:
            logger.warning("No message ID stored, cannot edit non-existent message")
            return False
            
        for attempt in range(max_retries):
            try:
                # Rate limiting
                if attempt > 0:
                    await asyncio.sleep(self.config.MESSAGE_RATE_LIMIT)
                
                # Use different endpoint based on message type
                if self.last_message_is_photo:
                    url = f"https://api.telegram.org/bot{self.bot_token}/editMessageCaption"
                    payload = {
                        "chat_id": self.config.CHANNEL_ID,
                        "message_id": self.last_message_id,
                        "caption": message,
                        "parse_mode": "HTML"
                    }
                else:
                    url = f"https://api.telegram.org/bot{self.bot_token}/editMessageText"
                    payload = {
                        "chat_id": self.config.CHANNEL_ID,
                        "message_id": self.last_message_id,
                        "text": message,
                        "parse_mode": "HTML",
                        "disable_web_page_preview": True
                    }
                
                session = await self._get_session()
                async with session.post(url, json=payload) as response:
                    if response.status == 200:
                        logger.info(f"Message edited successfully, ID: {self.last_message_id}")
                        return True
                    else:
                        response_text = await response.text()
                        
                        if "message is not modified" in response_text.lower():
                            logger.info("Message content unchanged, skipping edit")
                            return True
                        elif "message to edit not found" in response_text.lower():
                            logger.warning("Original message not found, skipping edit")
                            return False
                        elif "chat not found" in response_text.lower():
                            logger.error(f"Channel not found: {self.config.CHANNEL_ID}")
                            return False
                        else:
                            logger.warning(f"Edit failed: {response.status} - {response_text}")
                            await asyncio.sleep(2 ** attempt)
                    
            except Exception as e:
                logger.error(f"Unexpected error editing message: {e}")
                await asyncio.sleep(2 ** attempt)
        
        logger.error(f"Failed to edit message after {max_retries} attempts")
        return False
    
    async def send_startup_message(self) -> bool:
        """Send bot startup notification"""
        message = self.formatter.format_startup_message()
        return await self._send_message_with_retry(message)
    
    async def send_shutdown_message(self) -> bool:
        """Send bot shutdown notification"""
        message = self.formatter.format_shutdown_message()
        return await self._send_message_with_retry(message)
    
    async def test_connection(self) -> bool:
        """Test bot and API connections"""
        try:
            # Test Telegram bot
            url = f"https://api.telegram.org/bot{self.bot_token}/getMe"
            session = await self._get_session()
            
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    username = data.get('result', {}).get('username', 'Unknown')
                    logger.info(f"Bot connected: @{username}")
                else:
                    logger.error(f"Bot connection test failed: {response.status}")
                    return False
            
            # Test API
            tokens = await self.api_client.get_trending_tokens()
            logger.info(f"API connected: {len(tokens) if tokens else 0} tokens available")
            
            return True
            
        except Exception as e:
            logger.error(f"Connection test failed: {e}")
            return False
    
    async def cleanup(self):
        """Clean up resources"""
        try:
            await self.api_client.close()
            if self.session and not self.session.closed:
                await self.session.close()
            logger.info("Bot cleanup completed")
        except Exception as e:
            logger.error(f"Error during cleanup: {e}")