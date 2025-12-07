#!/usr/bin/env python3
"""
Unified Data Processing Script for Telegram Wrapped Bot
Runs both statistics processing and achievement calculation in one step.
"""

import sys
import argparse
import glob
from src.stats_processor import ChatStatsProcessor
from src.achievements import update_user_achievements

def main():
    parser = argparse.ArgumentParser(description='Process Telegram chat exports and generate achievements')
    parser.add_argument('json_files', nargs='+', help='One or more JSON export files (supports glob patterns like "data/*.json")')
    parser.add_argument('--db', default='data/chat_stats.db', help='Output database path (default: data/chat_stats.db)')
    
    args = parser.parse_args()

    # Expand glob patterns (e.g. data/*.json)
    all_files = []
    for pattern in args.json_files:
        # Check if it's a glob pattern
        if any(char in pattern for char in ['*', '?', '[']):
            matched = glob.glob(pattern)
            if matched:
                all_files.extend(matched)
            else:
                print(f"Warning: No files found for pattern '{pattern}'")
        else:
            all_files.append(pattern)

    # Filter out duplicates and non-existent files
    unique_files = []
    for f in all_files:
        if f not in unique_files:
            unique_files.append(f)
            
    if not unique_files:
        print("Error: No valid JSON files provided!")
        sys.exit(1)

    print(f"=== Step 1: Processing {len(unique_files)} chat export file(s) ===")
    for f in unique_files:
        print(f"- {f}")
    
    try:
        # 1. Process Stats
        processor = ChatStatsProcessor(args.db)
        processor.process_json_files(unique_files)
        processor.db.close()
        print("\n✅ Statistics processing complete.")

        # 2. Update Achievements
        print("\n=== Step 2: Updating Achievements ===")
        update_user_achievements(args.db)
        print("\n✅ Achievements updated successfully.")
        
        print(f"\n🎉 All done! Data saved to: {args.db}")
        print("You can now run the bot using: python -m src.bot")

    except Exception as e:
        print(f"\n❌ Error during processing: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
