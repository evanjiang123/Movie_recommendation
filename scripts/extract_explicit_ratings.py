import csv
import sys
import re
from kafka import KafkaConsumer

from datetime import datetime
import pandas as pd

def edgecase_timestamp(ts: str) -> str:

    if not isinstance(ts, str):
        return ts
    s = ts.strip()

    # Match date (YYYY-MM-DD), separator (T or space), hour (1-2 digits), minute (2 digits)
    m = re.match(r"^(\d{4}-\d{2}-\d{2})[T ](\d{1,2}):(\d{2})$", s)
    if m:
        date_part, hour, minute = m.groups()
        return f"{date_part}T{int(hour):02d}:{minute}:00"

    # If it already contains seconds (e.g. ...:MM:SS) or doesn't match the short pattern,
    # return the trimmed original.
    return s



def extract_explicit_ratings_from_stream(kafka_server, output_file, max_rows=100000, team_number=2):
    full_topic = f"movielog{team_number}"
    # set to 0
    ratings_extracted=0
    try:
        consumer = KafkaConsumer(
            full_topic,
            bootstrap_servers=[kafka_server],
            auto_offset_reset='latest', # add comma
            enable_auto_commit=True,
            group_id='explicit_rating_extractor',
            value_deserializer=lambda x: x.decode('utf-8') if x else None
        )

        with open(output_file, 'w', newline='', encoding='utf-8') as outfile:
            writer = csv.writer(outfile)

            writer.writerow(['user_id', 'movie_id', 'rating', 'timestamp'])
            print("CSV header written: user_id, movie_id, rating, timestamp")

            for message in consumer:
                if message.value is None:
                    continue

                line = message.value.strip()
                rating_match = re.match(r'^([^,]+),(\d+),GET /rate/([^=]+)=([0-9.]+)', line)

                if rating_match:
                    #timestamp = rating_match.group(1)
                    #raw timestamp, before normalizing
                    #raw_ts = rating_match.group(1)
                    raw_ts = edgecase_timestamp(rating_match.group(1))


                    user_id = rating_match.group(2)
                    movie_id = rating_match.group(3)
                    rating = rating_match.group(4)

                    # Use the (fixed) raw timestamp directly — skip if empty/falsy
                    timestamp = raw_ts if raw_ts else None
                    if timestamp is None:
                        print(f"Skipped invalid/empty timestamp: {raw_ts!r}")
                        continue
                    else:
                        if ratings_extracted < 5:  # show first few only
                            print(f"Timestamp (edge-case fixed if needed): {raw_ts}")

                    try:

                        float(rating)
                        writer.writerow([user_id, movie_id, rating, timestamp])
                        ratings_extracted += 1
                        if ratings_extracted % 100 == 0:
                            print(f"Extracted {ratings_extracted} ratings...")
                        elif ratings_extracted <= 10:
                            print(f"Rating #{ratings_extracted}: User {user_id} rated '{movie_id}' = {rating}")

                        if ratings_extracted >= max_rows:
                            break

                    except ValueError:
                        continue

    except KeyboardInterrupt:
        print(f"Extraction interrupted")

    except Exception as e:
        return False

    finally:
        try:
            consumer.close()
        except:
            pass

    return True

def extract_from_beginning(kafka_server, topic, output_file, max_rows=100000, team_number=2):
    full_topic = f"movielog{team_number}"
    ratings_extracted = 0

    try:
        # Create Kafka consumer starting from beginning
        consumer = KafkaConsumer(
            full_topic,
            bootstrap_servers=[kafka_server],
            auto_offset_reset='earliest',
            enable_auto_commit=True,
            group_id='explicit_rating_extractor_historical',
            value_deserializer=lambda x: x.decode('utf-8') if x else None,
            consumer_timeout_ms=10000
        )

        print("✓ Connected to Kafka stream successfully!")

        with open(output_file, 'w', newline='', encoding='utf-8') as outfile:
            writer = csv.writer(outfile)

            # Write CSV header
            writer.writerow(['user_id', 'movie_id', 'rating', 'timestamp'])
            print("CSV header written: user_id, movie_id, rating, timestamp")
            for message in consumer:
                if message.value is None:
                    continue

                line = message.value.strip()
                rating_match = re.match(r'^([^,]+),(\d+),GET /rate/([^=]+)=([0-9.]+)', line)

                if rating_match:
                    #timestamp = rating_match.group(1)
                    #raw_ts = rating_match.group(1)
                    raw_ts = edgecase_timestamp(rating_match.group(1))

                    user_id = rating_match.group(2)
                    movie_id = rating_match.group(3)
                    rating = rating_match.group(4)

                    # Use the (fixed) raw timestamp directly — skip if empty/falsy
                    timestamp = raw_ts if raw_ts else None
                    if timestamp is None:
                        print(f"Skipped invalid/empty timestamp: {raw_ts!r}")
                        continue
                    else:
                        if ratings_extracted < 5:  # show first few only
                            print(f"Timestamp (edge-case fixed if needed): {raw_ts}")

                    try:
                        float(rating)
                        writer.writerow([user_id, movie_id, rating, timestamp])
                        ratings_extracted += 1
                        if ratings_extracted % 1000 == 0:
                            print(f"Extracted {ratings_extracted} ratings...")
                        elif ratings_extracted <= 10:
                            print(f"Rating #{ratings_extracted}: User {user_id} rated '{movie_id}' = {rating}")

                        if ratings_extracted >= max_rows:
                            break

                    except ValueError:
                        continue

    except Exception as e:
        return False

    finally:
        try:
            consumer.close()
        except:
            pass
    return True

def main():
    print("=" * 80)
    print("Kafka Data Stream")
    print("=" * 80)

    # Configuration
    kafka_server = "fall2025-comp585.cs.mcgill.ca:9092"
    output_file = "explicit_ratings_from_kafka.csv"
    max_rows = 100000

    print("\nSelect extraction mode:")
    print("1. Real-time stream (latest messages)")
    print("2. Historical data (from beginning of topic)")

    choice = input("Enter choice (1 or 2): ").strip()

    if choice == "1":
        print("\n🔄 Starting real-time extraction...")
        #success = extract_explicit_ratings_from_stream(kafka_server, None, output_file, max_rows)
        success = extract_explicit_ratings_from_stream(kafka_server, output_file, max_rows)
    elif choice == "2":
        print("\n📚 Starting historical extraction...")
        success = extract_from_beginning(kafka_server, None, output_file, max_rows)
    else:
        print("Invalid choice. Exiting.")
        sys.exit(1)

    if success:
        print("\n✅ Extraction completed successfully!")
        print(f"Check the file: {output_file}")
    else:
        print("\n❌ Extraction failed!")
        sys.exit(1)

if __name__ == "__main__":
    main()

