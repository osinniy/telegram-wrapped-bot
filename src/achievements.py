"""
Achievement/Badge System for Telegram Wrapped Bot
Defines all badges, checks, and progress tracking
"""

import sqlite3
from typing import Dict, List, Any
import logging

from .utils import safe_json_loads

logger = logging.getLogger(__name__)


# Complete badge definitions with check functions
BADGE_DEFINITIONS = {
    # ===== VOLUME ACHIEVEMENTS =====
    "milestone_100": {
        "name": "Century",
        "icon": "💯",
        "category": "Volume",
        "description": "Sent 100 messages",
        "tier": 1,
        "tier_category": "volume_messages",
        "tier_threshold": 100,
        "check": lambda s: s.get('total_messages', 0) >= 100
    },
    "milestone_500": {
        "name": "Quincentenary",
        "icon": "🎯",
        "category": "Volume",
        "description": "Sent 500 messages",
        "tier": 2,
        "tier_category": "volume_messages",
        "tier_threshold": 500,
        "check": lambda s: s.get('total_messages', 0) >= 500
    },
    "milestone_1k": {
        "name": "Chatterer",
        "icon": "💬",
        "category": "Volume",
        "description": "Sent 1,000 messages",
        "tier": 3,
        "tier_category": "volume_messages",
        "tier_threshold": 1000,
        "check": lambda s: s.get('total_messages', 0) >= 1000
    },
    "milestone_250": {
        "name": "Quarter Mill",
        "icon": "🎖️",
        "category": "Volume",
        "description": "Sent 250 messages",
        "tier": 2.5,
        "tier_category": "volume_messages",
        "tier_threshold": 250,
        "check": lambda s: s.get('total_messages', 0) >= 250
    },
    "milestone_5k": {
        "name": "Conversationalist",
        "icon": "🗣️",
        "category": "Volume",
        "description": "Sent 5,000 messages",
        "tier": 4,
        "tier_category": "volume_messages",
        "tier_threshold": 5000,
        "check": lambda s: s.get('total_messages', 0) >= 5000
    },
    "milestone_2500": {
        "name": "Message Master",
        "icon": "🏆",
        "category": "Volume",
        "description": "Sent 2,500 messages",
        "tier": 3.5,
        "tier_category": "volume_messages",
        "tier_threshold": 2500,
        "check": lambda s: s.get('total_messages', 0) >= 2500
    },
    "milestone_10k": {
        "name": "Legend",
        "icon": "🥇",
        "category": "Volume",
        "description": "Sent 10,000 messages",
        "tier": 5,
        "tier_category": "volume_messages",
        "tier_threshold": 10000,
        "check": lambda s: s.get('total_messages', 0) >= 10000
    },
    "milestone_15k": {
        "name": "Message Titan",
        "icon": "🏅",
        "category": "Volume",
        "description": "Sent 15,000 messages",
        "tier": 5.5,
        "tier_category": "volume_messages",
        "tier_threshold": 15000,
        "check": lambda s: s.get('total_messages', 0) >= 15000
    },
    "milestone_25k": {
        "name": "Icon",
        "icon": "👑",
        "category": "Volume",
        "description": "Sent 25,000 messages",
        "tier": 6,
        "tier_category": "volume_messages",
        "tier_threshold": 25000,
        "check": lambda s: s.get('total_messages', 0) >= 25000
    },
    "milestone_50k": {
        "name": "Diamond",
        "icon": "💎",
        "category": "Volume",
        "description": "Sent 50,000 messages",
        "tier": 7,
        "tier_category": "volume_messages",
        "tier_threshold": 50000,
        "check": lambda s: s.get('total_messages', 0) >= 50000
    },
    "milestone_100k": {
        "name": "Immortal",
        "icon": "⚡",
        "category": "Volume",
        "description": "Sent 100,000 messages",
        "tier": 8,
        "tier_category": "volume_messages",
        "tier_threshold": 100000,
        "check": lambda s: s.get('total_messages', 0) >= 100000
    },

    # ===== CONSISTENCY & DEDICATION =====
    "streak_3": {
        "name": "Three Days",
        "icon": "🔥",
        "category": "Consistency",
        "description": "3-day activity streak",
        "tier": 1,
        "tier_category": "streak_days",
        "tier_threshold": 3,
        "check": lambda s: s.get('longest_streak', 0) >= 3
    },
    "streak_7": {
        "name": "Week Warrior",
        "icon": "🔥",
        "category": "Consistency",
        "description": "7-day activity streak",
        "tier": 2,
        "tier_category": "streak_days",
        "tier_threshold": 7,
        "check": lambda s: s.get('longest_streak', 0) >= 7
    },
    "streak_14": {
        "name": "Fortnight Fighter",
        "icon": "🌟",
        "category": "Consistency",
        "description": "14-day activity streak",
        "tier": 3,
        "tier_category": "streak_days",
        "tier_threshold": 14,
        "check": lambda s: s.get('longest_streak', 0) >= 14
    },
    "streak_21": {
        "name": "Three Week Warrior",
        "icon": "⚡",
        "category": "Consistency",
        "description": "21-day activity streak",
        "tier": 3.5,
        "tier_category": "streak_days",
        "tier_threshold": 21,
        "check": lambda s: s.get('longest_streak', 0) >= 21
    },
    "streak_30": {
        "name": "Monthly Marvel",
        "icon": "🌟",
        "category": "Consistency",
        "description": "30-day activity streak",
        "tier": 4,
        "tier_category": "streak_days",
        "tier_threshold": 30,
        "check": lambda s: s.get('longest_streak', 0) >= 30
    },
    "streak_45": {
        "name": "Six Week Stalwart",
        "icon": "💪",
        "category": "Consistency",
        "description": "45-day activity streak",
        "tier": 4.5,
        "tier_category": "streak_days",
        "tier_threshold": 45,
        "check": lambda s: s.get('longest_streak', 0) >= 45
    },
    "streak_60": {
        "name": "Bimonthly Boss",
        "icon": "💪",
        "category": "Consistency",
        "description": "60-day activity streak",
        "tier": 5,
        "tier_category": "streak_days",
        "tier_threshold": 60,
        "check": lambda s: s.get('longest_streak', 0) >= 60
    },
    "streak_100": {
        "name": "Centurion Streak",
        "icon": "⚔️",
        "category": "Consistency",
        "description": "100-day activity streak",
        "tier": 6,
        "tier_category": "streak_days",
        "tier_threshold": 100,
        "check": lambda s: s.get('longest_streak', 0) >= 100
    },
    "streak_365": {
        "name": "Eternal Flame",
        "icon": "🔆",
        "category": "Consistency",
        "description": "365-day activity streak",
        "tier": 7,
        "tier_category": "streak_days",
        "tier_threshold": 365,
        "check": lambda s: s.get('longest_streak', 0) >= 365
    },
    "dedication_25": {
        "name": "Quarter Present",
        "icon": "📅",
        "category": "Consistency",
        "description": "Active 25% of days",
        "tier": 1,
        "tier_category": "dedication_percent",
        "tier_threshold": 25,
        "check": lambda s: (s.get('active_days', 0) / max(s.get('total_days_in_period', 1), 1)) >= 0.25
    },
    "dedication_50": {
        "name": "Half Timer",
        "icon": "⏰",
        "category": "Consistency",
        "description": "Active 50% of days",
        "tier": 2,
        "tier_category": "dedication_percent",
        "tier_threshold": 50,
        "check": lambda s: (s.get('active_days', 0) / max(s.get('total_days_in_period', 1), 1)) >= 0.50
    },
    "dedication_75": {
        "name": "Devoted",
        "icon": "⭐",
        "category": "Consistency",
        "description": "Active 75% of days",
        "tier": 3,
        "tier_category": "dedication_percent",
        "tier_threshold": 75,
        "check": lambda s: (s.get('active_days', 0) / max(s.get('total_days_in_period', 1), 1)) >= 0.75
    },
    "dedication_90": {
        "name": "Ever-Present",
        "icon": "👁️",
        "category": "Consistency",
        "description": "Active 90% of days",
        "tier": 4,
        "tier_category": "dedication_percent",
        "tier_threshold": 90,
        "check": lambda s: (s.get('active_days', 0) / max(s.get('total_days_in_period', 1), 1)) >= 0.90
    },

    # ===== COMMUNICATION STYLE =====
    "wordsmith": {
        "name": "Wordsmith",
        "icon": "📚",
        "category": "Style",
        "description": "Average 150+ characters per message",
        "check": lambda s: s.get('avg_message_length', 0) >= 150
    },
    "novelist": {
        "name": "Novelist",
        "icon": "📕",
        "category": "Style",
        "description": "Average 250+ characters per message",
        "check": lambda s: s.get('avg_message_length', 0) >= 250
    },
    "haiku": {
        "name": "Haiku Master",
        "icon": "🎋",
        "category": "Style",
        "description": "Average <20 characters per message",
        "check": lambda s: 0 < s.get('avg_message_length', 0) < 20
    },
    "vocabulary_500": {
        "name": "Linguist",
        "icon": "📖",
        "category": "Style",
        "description": "Used 500+ unique words",
        "tier": 1,
        "tier_category": "vocabulary_words",
        "tier_threshold": 500,
        "check": lambda s: s.get('unique_word_count', 0) >= 500
    },
    "vocabulary_1500": {
        "name": "Polymath",
        "icon": "🎓",
        "category": "Style",
        "description": "Used 1,500+ unique words",
        "tier": 2,
        "tier_category": "vocabulary_words",
        "tier_threshold": 1500,
        "check": lambda s: s.get('unique_word_count', 0) >= 1500
    },
    "vocabulary_3000": {
        "name": "Lexicon Legend",
        "icon": "📕",
        "category": "Style",
        "description": "Used 3,000+ unique words",
        "tier": 3,
        "tier_category": "vocabulary_words",
        "tier_threshold": 3000,
        "check": lambda s: s.get('unique_word_count', 0) >= 3000
    },
    "vocabulary_rich": {
        "name": "Articulate",
        "icon": "✨",
        "category": "Style",
        "description": "40%+ vocabulary richness",
        "check": lambda s: s.get('vocabulary_richness', 0) >= 40
    },
    "caps_lock": {
        "name": "CAPS ENTHUSIAST",
        "icon": "🔊",
        "category": "Style",
        "description": "25%+ messages in caps",
        "check": lambda s: (s.get('caps_messages', 0) / max(s.get('total_messages', 1), 1)) >= 0.25
    },
    "question_master": {
        "name": "Curious Mind",
        "icon": "❓",
        "category": "Style",
        "description": "100+ messages with ?",
        "check": lambda s: s.get('question_count', 0) >= 100
    },
    "exclamation": {
        "name": "Excitement!",
        "icon": "❗",
        "category": "Style",
        "description": "200+ messages with !",
        "check": lambda s: s.get('exclamation_count', 0) >= 200
    },

    # ===== CONTENT TYPE MASTERY =====
    "shutterbug": {
        "name": "Shutterbug",
        "icon": "📸",
        "category": "Content",
        "description": "Shared 50+ photos",
        "tier": 1,
        "tier_category": "photo_count",
        "tier_threshold": 50,
        "check": lambda s: s.get('photo_count', 0) >= 50
    },
    "photographer": {
        "name": "Photographer",
        "icon": "📷",
        "category": "Content",
        "description": "Shared 150+ photos",
        "tier": 2,
        "tier_category": "photo_count",
        "tier_threshold": 150,
        "check": lambda s: s.get('photo_count', 0) >= 150
    },
    "paparazzi": {
        "name": "Paparazzi",
        "icon": "📷",
        "category": "Content",
        "description": "Shared 500+ photos",
        "tier": 3,
        "tier_category": "photo_count",
        "tier_threshold": 500,
        "check": lambda s: s.get('photo_count', 0) >= 500
    },
    "photojournalist": {
        "name": "Photojournalist",
        "icon": "🎬",
        "category": "Content",
        "description": "Shared 1000+ photos",
        "tier": 4,
        "tier_category": "photo_count",
        "tier_threshold": 1000,
        "check": lambda s: s.get('photo_count', 0) >= 1000
    },
    "link_sharer": {
        "name": "Link Sharer",
        "icon": "🔗",
        "category": "Content",
        "description": "Shared 50+ links",
        "tier": 1,
        "tier_category": "link_count",
        "tier_threshold": 50,
        "check": lambda s: s.get('link_count', 0) >= 50
    },
    "curator": {
        "name": "The Curator",
        "icon": "🗂️",
        "category": "Content",
        "description": "Shared 200+ links",
        "tier": 2,
        "tier_category": "link_count",
        "tier_threshold": 200,
        "check": lambda s: s.get('link_count', 0) >= 200
    },
    "link_legend": {
        "name": "Link Legend",
        "icon": "🌐",
        "category": "Content",
        "description": "Shared 500+ links",
        "tier": 3,
        "tier_category": "link_count",
        "tier_threshold": 500,
        "check": lambda s: s.get('link_count', 0) >= 500
    },
    "sticker_basic": {
        "name": "Sticker Starter",
        "icon": "🎯",
        "category": "Content",
        "description": "Sent 25+ stickers",
        "tier": 1,
        "tier_category": "sticker_count",
        "tier_threshold": 25,
        "check": lambda s: s.get('sticker_count', 0) >= 25
    },
    "sticker_fan": {
        "name": "Sticker Fan",
        "icon": "🎨",
        "category": "Content",
        "description": "Sent 50+ stickers",
        "tier": 2,
        "tier_category": "sticker_count",
        "tier_threshold": 50,
        "check": lambda s: s.get('sticker_count', 0) >= 50
    },
    "sticker_addict": {
        "name": "Sticker Addict",
        "icon": "🎭",
        "category": "Content",
        "description": "Sent 200+ stickers",
        "tier": 3,
        "tier_category": "sticker_count",
        "tier_threshold": 200,
        "check": lambda s: s.get('sticker_count', 0) >= 200
    },
    "sticker_master": {
        "name": "Sticker Master",
        "icon": "🎆",
        "category": "Content",
        "description": "Sent 500+ stickers",
        "tier": 4,
        "tier_category": "sticker_count",
        "tier_threshold": 500,
        "check": lambda s: s.get('sticker_count', 0) >= 500
    },
    "gif_user": {
        "name": "GIF User",
        "icon": "🎞️",
        "category": "Content",
        "description": "Sent 25+ GIFs",
        "tier": 1,
        "tier_category": "gif_count",
        "tier_threshold": 25,
        "check": lambda s: s.get('gif_count', 0) >= 25
    },
    "gif_master": {
        "name": "GIF Master",
        "icon": "🎞️",
        "category": "Content",
        "description": "Sent 100+ GIFs",
        "tier": 2,
        "tier_category": "gif_count",
        "tier_threshold": 100,
        "check": lambda s: s.get('gif_count', 0) >= 100
    },

    # ===== EMOJI EXPERTISE =====
    "emoji_user": {
        "name": "Emoji User",
        "icon": "😊",
        "category": "Emoji",
        "description": "Used 100+ emojis",
        "tier": 1,
        "tier_category": "emoji_count",
        "tier_threshold": 100,
        "check": lambda s: s.get('emoji_count', 0) >= 100
    },
    "emoji_lover": {
        "name": "Emoji Lover",
        "icon": "😍",
        "category": "Emoji",
        "description": "Used 500+ emojis",
        "tier": 2,
        "tier_category": "emoji_count",
        "tier_threshold": 500,
        "check": lambda s: s.get('emoji_count', 0) >= 500
    },
    "emoji_master": {
        "name": "Emoji Master",
        "icon": "🎨",
        "category": "Emoji",
        "description": "Used 1,000+ emojis",
        "tier": 3,
        "tier_category": "emoji_count",
        "tier_threshold": 1000,
        "check": lambda s: s.get('emoji_count', 0) >= 1000
    },
    "emoji_legend": {
        "name": "Emoji Legend",
        "icon": "🌟",
        "category": "Emoji",
        "description": "Used 2,500+ emojis",
        "tier": 4,
        "tier_category": "emoji_count",
        "tier_threshold": 2500,
        "check": lambda s: s.get('emoji_count', 0) >= 2500
    },
    "emoji_expert": {
        "name": "Emoji Expert",
        "icon": "🎨",
        "category": "Emoji",
        "description": "Used 1,500+ emojis",
        "tier": 3.5,
        "tier_category": "emoji_count",
        "tier_threshold": 1500,
        "check": lambda s: s.get('emoji_count', 0) >= 1500
    },
    "emoji_variety_basic": {
        "name": "Emoji Explorer",
        "icon": "🎯",
        "category": "Emoji",
        "description": "Used 25+ unique emojis",
        "tier": 1,
        "tier_category": "emoji_variety",
        "tier_threshold": 25,
        "check": lambda s: s.get('unique_emoji_count', 0) >= 25
    },
    "emoji_variety": {
        "name": "Emoji Collector",
        "icon": "🌈",
        "category": "Emoji",
        "description": "Used 50+ unique emojis",
        "tier": 2,
        "tier_category": "emoji_variety",
        "tier_threshold": 50,
        "check": lambda s: s.get('unique_emoji_count', 0) >= 50
    },
    "emoji_rainbow": {
        "name": "Rainbow Expresser",
        "icon": "🦄",
        "category": "Emoji",
        "description": "Used 150+ unique emojis",
        "tier": 3,
        "tier_category": "emoji_variety",
        "tier_threshold": 150,
        "check": lambda s: s.get('unique_emoji_count', 0) >= 150
    },
    "emoji_completionist": {
        "name": "Emoji Completionist",
        "icon": "💯",
        "category": "Emoji",
        "description": "Used 300+ unique emojis",
        "tier": 4,
        "tier_category": "emoji_variety",
        "tier_threshold": 300,
        "check": lambda s: s.get('unique_emoji_count', 0) >= 300
    },

    # ===== SPECIAL BEHAVIORS =====
    "reply_king": {
        "name": "Reply King",
        "icon": "↩️",
        "category": "Special",
        "description": "500+ replies",
        "check": lambda s: s.get('reply_count', 0) >= 500
    },
    "forward_champion": {
        "name": "Forward Champion",
        "icon": "⏩",
        "category": "Special",
        "description": "100+ forwards",
        "check": lambda s: s.get('forward_count', 0) >= 100
    },

    # ===== REACTION ACHIEVEMENTS =====
    "reaction_starter_10": {
        "name": "Reaction Starter",
        "icon": "🎬",
        "category": "Reactions",
        "description": "Got 10+ reactions on your messages",
        "check": lambda s: s.get('reactions_received', 0) >= 10
    },
    "reaction_starter_50": {
        "name": "Reaction Magnet",
        "icon": "🧲",
        "category": "Reactions",
        "description": "Got 50+ reactions on your messages",
        "check": lambda s: s.get('reactions_received', 0) >= 50
    },
    "reaction_starter_100": {
        "name": "Reaction Superstar",
        "icon": "⭐",
        "category": "Reactions",
        "description": "Got 100+ reactions on your messages",
        "check": lambda s: s.get('reactions_received', 0) >= 100
    },
    "generous_reactor_25": {
        "name": "Generous Reactor",
        "icon": "🤝",
        "category": "Reactions",
        "description": "Gave 25+ reactions to others",
        "check": lambda s: s.get('reactions_given', 0) >= 25
    },
    "generous_reactor_100": {
        "name": "Super Reactor",
        "icon": "🎆",
        "category": "Reactions",
        "description": "Gave 100+ reactions to others",
        "check": lambda s: s.get('reactions_given', 0) >= 100
    },
    "generous_reactor_250": {
        "name": "Reaction Master",
        "icon": "🏆",
        "category": "Reactions",
        "description": "Gave 250+ reactions to others",
        "check": lambda s: s.get('reactions_given', 0) >= 250
    },
    "balanced_reactor": {
        "name": "Balanced Reactor",
        "icon": "⚖️",
        "category": "Reactions",
        "description": "Gave and received 20+ reactions each",
        "check": lambda s: s.get('reactions_given', 0) >= 20 and s.get('reactions_received', 0) >= 20
    },
    "emoji_lover_reactions": {
        "name": "Emoji Enthusiast",
        "icon": "😍",
        "category": "Reactions",
        "description": "Used 10+ different emojis in reactions",
        "check": lambda s: len(s.get('top_reactions_given', {})) >= 10
    },

    # ===== RANKING ACHIEVEMENTS =====
    "top_1": {
        "name": "Number One",
        "icon": "🏆",
        "category": "Ranking",
        "description": "Rank #1 in message count",
        "check": lambda s: s.get('message_rank', 999) == 1
    },
    "top_2": {
        "name": "Silver Medal",
        "icon": "🥈",
        "category": "Ranking",
        "description": "Rank #2 in message count",
        "check": lambda s: s.get('message_rank', 999) == 2
    },
    "top_3": {
        "name": "Bronze Medal",
        "icon": "🥉",
        "category": "Ranking",
        "description": "Rank #3 in message count",
        "check": lambda s: s.get('message_rank', 999) == 3
    },
    "top_5": {
        "name": "Top Five",
        "icon": "🎖️",
        "category": "Ranking",
        "description": "Top 5 in message count",
        "check": lambda s: s.get('message_rank', 999) <= 5
    },
    "top_10": {
        "name": "Elite Member",
        "icon": "🔟",
        "category": "Ranking",
        "description": "Top 10 in message count",
        "check": lambda s: s.get('message_rank', 999) <= 10
    },
    "top_percentile_1": {
        "name": "One Percent",
        "icon": "💠",
        "category": "Ranking",
        "description": "Top 1% in message count",
        "tier": 4,
        "tier_category": "percentile_rank",
        "tier_threshold": 99,
        "check": lambda s: s.get('message_percentile', 0) >= 99
    },
    "top_percentile_5": {
        "name": "Five Percent",
        "icon": "💫",
        "category": "Ranking",
        "description": "Top 5% in message count",
        "tier": 3,
        "tier_category": "percentile_rank",
        "tier_threshold": 95,
        "check": lambda s: s.get('message_percentile', 0) >= 95
    },
    "top_percentile_10": {
        "name": "Ten Percent",
        "icon": "⭐",
        "category": "Ranking",
        "description": "Top 10% in message count",
        "tier": 2,
        "tier_category": "percentile_rank",
        "tier_threshold": 90,
        "check": lambda s: s.get('message_percentile', 0) >= 90
    },
    "top_percentile_25": {
        "name": "Quarter Club",
        "icon": "🌟",
        "category": "Ranking",
        "description": "Top 25% in message count",
        "tier": 1,
        "tier_category": "percentile_rank",
        "tier_threshold": 75,
        "check": lambda s: s.get('message_percentile', 0) >= 75
    },

    # ===== FUN & QUIRKY =====
    "single_day_50": {
        "name": "Fifty in a Day",
        "icon": "📊",
        "category": "Special",
        "description": "50 messages in one day",
        "tier": 1,
        "tier_category": "single_day_messages",
        "tier_threshold": 50,
        "check": lambda s: s.get('max_messages_single_day', 0) >= 50
    },
    "single_day_100": {
        "name": "Hundred in a Day",
        "icon": "📈",
        "category": "Special",
        "description": "100 messages in one day",
        "tier": 2,
        "tier_category": "single_day_messages",
        "tier_threshold": 100,
        "check": lambda s: s.get('max_messages_single_day', 0) >= 100
    },
    "single_day_500": {
        "name": "Daily Legend",
        "icon": "🌟",
        "category": "Special",
        "description": "200 messages in one day",
        "tier": 3,
        "tier_category": "single_day_messages",
        "tier_threshold": 200,
        "check": lambda s: s.get('max_messages_single_day', 0) >= 200
    },
    "single_day_1000": {
        "name": "Thousand Club",
        "icon": "💥",
        "category": "Special",
        "description": "400 messages in one day",
        "tier": 4,
        "tier_category": "single_day_messages",
        "tier_threshold": 400,
        "check": lambda s: s.get('max_messages_single_day', 0) >= 400
    },
    "consistency_king": {
        "name": "Consistency King",
        "icon": "👑",
        "category": "Ranking",
        "description": "Top 5% in consistency",
        "check": lambda s: s.get('consistency_percentile', 0) >= 95
    },
    "streak_king": {
        "name": "Streak King",
        "icon": "🔥",
        "category": "Ranking",
        "description": "Top 5% in streaks",
        "check": lambda s: s.get('streak_percentile', 0) >= 95
    },
}


def filter_to_highest_tiers(earned_badges: List[Dict]) -> List[Dict]:
    """
    Filter earned badges to show only highest tier in each tier_category.

    Args:
        earned_badges: List of earned badge dicts with 'id', 'tier', 'tier_category'

    Returns:
        Filtered list showing only highest tier per category
    """
    # Group badges by tier_category
    tier_groups = {}
    non_tiered = []

    for badge in earned_badges:
        tier_category = badge.get('tier_category')

        if tier_category:
            # Tiered badge
            tier = badge.get('tier', 0)
            if tier_category not in tier_groups or tier > tier_groups[tier_category]['tier']:
                tier_groups[tier_category] = {
                    'badge': badge,
                    'tier': tier
                }
        else:
            # Non-tiered badge (keep all)
            non_tiered.append(badge)

    # Extract highest tier badges
    highest_tiers = [group['badge'] for group in tier_groups.values()]

    return highest_tiers + non_tiered


def check_user_achievements(user_stats: Dict[str, Any], show_highest_only: bool = True) -> List[Dict[str, Any]]:
    """
    Check which badges a user has earned

    Args:
        user_stats: User statistics dictionary
        show_highest_only: If True, filter to highest tier in each category

    Returns:
        List of earned badge dictionaries
    """
    earned = []

    for badge_id, badge_def in BADGE_DEFINITIONS.items():
        try:
            if badge_def["check"](user_stats):
                earned.append({
                    "id": badge_id,
                    "name": badge_def["name"],
                    "icon": badge_def["icon"],
                    "category": badge_def["category"],
                    "description": badge_def["description"],
                    "tier": badge_def.get("tier", 0),
                    "tier_category": badge_def.get("tier_category", None)
                })
        except (KeyError, TypeError, ZeroDivisionError) as e:
            # Missing data for this check, skip
            logger.debug(f"Skipping achievement {badge_id}: {e}")
            continue

    # Apply tier filter if requested
    if show_highest_only:
        earned = filter_to_highest_tiers(earned)

    return earned


def get_badge_progress(user_stats: Dict[str, Any], badge_id: str) -> float:
    """
    Calculate progress toward a locked badge (0-100%)
    """
    badge = BADGE_DEFINITIONS.get(badge_id)
    if not badge:
        return 0.0

    # Extract threshold from badge ID and calculate progress
    try:
        if "milestone_" in badge_id:
            # Extract number from ID like "milestone_1k" -> 1000
            num_str = badge_id.split("_")[1]
            if "k" in num_str:
                target = int(num_str.replace("k", "")) * 1000
            elif "2500" in num_str:
                target = 2500
            elif "15000" in num_str:
                target = 15000
            else:
                target = int(num_str)
            current = user_stats.get('total_messages', 0)
            return min(100, (current / target) * 100)

        elif "streak_" in badge_id:
            target = int(badge_id.split("_")[1])
            current = user_stats.get('longest_streak', 0)
            return min(100, (current / target) * 100)

        elif "dedication_" in badge_id:
            target_pct = int(badge_id.split("_")[1]) / 100
            active = user_stats.get('active_days', 0)
            total = max(user_stats.get('total_days_in_period', 1), 1)
            current_pct = active / total
            return min(100, (current_pct / target_pct) * 100)

        elif "vocabulary_" in badge_id and badge_id != "vocabulary_rich":
            target = int(badge_id.split("_")[1])
            current = user_stats.get('unique_word_count', 0)
            return min(100, (current / target) * 100)

        elif "emoji_" in badge_id and "emoji_variety" not in badge_id:
            # Handle emoji count badges
            if "emoji_legend" in badge_id:
                target = 2500
            elif "emoji_expert" in badge_id:
                target = 1500
            elif "emoji_master" in badge_id:
                target = 1000
            elif "emoji_lover" in badge_id:
                target = 500
            elif "emoji_user" in badge_id:
                target = 100
            else:
                return 0
            current = user_stats.get('emoji_count', 0)
            return min(100, (current / target) * 100)

    except (ValueError, IndexError, ZeroDivisionError):
        pass

    return 0.0


def calculate_badge_rarity(badge_id: str, db_path: str) -> float:
    """
    Get unlock percentage for a badge from database
    """
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Get total users
    total_users = cursor.execute(
        "SELECT COUNT(*) FROM user_stats WHERE total_messages > 0"
    ).fetchone()[0]

    if total_users == 0:
        conn.close()
        return 0.0

    # Get unlock count
    unlocked = cursor.execute(
        "SELECT COUNT(*) FROM user_achievements WHERE badge_id = ?",
        (badge_id,)
    ).fetchone()[0]

    conn.close()

    return (unlocked / total_users) * 100


def update_user_achievements(db_path: str):
    """
    Recalculate achievements for all users and update database
    """
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Get all users with their stats and rankings
    cursor.execute("""
        SELECT
            us.*,
            ur.message_percentile,
            ur.message_rank,
            ur.consistency_percentile,
            ur.streak_percentile
        FROM user_stats us
        LEFT JOIN user_rankings ur ON us.user_id = ur.user_id
        WHERE us.total_messages > 0
    """)

    users = cursor.fetchall()
    print(f"Checking achievements for {len(users)} users...")

    # Batch insert list
    all_achievements = []

    for user_row in users:
        user_stats = dict(user_row)
        user_id = user_stats['user_id']

        # Parse JSON fields using safe helper
        user_stats['top_emojis'] = safe_json_loads(user_stats.get('top_emojis'), {})
        user_stats['top_words'] = safe_json_loads(user_stats.get('top_words'), {})
        user_stats['top_domains'] = safe_json_loads(user_stats.get('top_domains'), {})

        # Check all achievements
        earned = check_user_achievements(user_stats)

        # Collect for batch insert
        for badge in earned:
            all_achievements.append((user_id, badge['id']))

    # Batch insert achievements
    if all_achievements:
        cursor.executemany("""
            INSERT OR IGNORE INTO user_achievements (user_id, badge_id, earned_at)
            VALUES (?, ?, datetime('now'))
        """, all_achievements)
        conn.commit()

    # Update badge statistics
    print("Updating badge unlock statistics...")
    total_users = len(users)

    if total_users > 0:
        # Optimized: Single SQL query to calculate all badge counts
        cursor.execute("""
            SELECT badge_id, COUNT(*) as count 
            FROM user_achievements 
            GROUP BY badge_id
        """)
        
        badge_counts = {row['badge_id']: row['count'] for row in cursor.fetchall()}
        
        badge_stats_updates = []
        for badge_id in BADGE_DEFINITIONS.keys():
            count = badge_counts.get(badge_id, 0)
            percentage = (count / total_users) * 100
            badge_stats_updates.append((badge_id, count, percentage))
            
        cursor.executemany("""
            INSERT OR REPLACE INTO badge_stats (badge_id, unlock_count, unlock_percentage)
            VALUES (?, ?, ?)
        """, badge_stats_updates)
        
        conn.commit()

    conn.close()

    print(f"Achievement update complete!")


def main():
    """Test/update achievements"""
    import sys
    if len(sys.argv) < 2:
        print("Usage: python achievements.py <database_path>")
        sys.exit(1)

    db_path = sys.argv[1]
    update_user_achievements(db_path)


if __name__ == "__main__":
    main()
