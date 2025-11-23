#!/usr/bin/env python3
"""
Automates the data ingestion → training → evaluation → canary deployment workflow.

Run with `python scripts/automate_release.py --execute` to perform the full release,
or without --execute to preview the steps (dry-run).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import requests

REPO_ROOT = Path(__file__).resolve().parent.parent
PYTHON_BIN = os.environ.get("PYTHON_BIN", sys.executable)


def run_cmd(cmd: List[str], dry_run: bool, cwd: Optional[Path] = None, check: bool = True):
    display = " ".join(cmd)
    print(f"\n$ {display}")
    if dry_run:
        print("  (dry-run) command skipped")
        return subprocess.CompletedProcess(cmd, 0)
    return subprocess.run(cmd, check=check, cwd=str(cwd) if cwd else None)


def append_release_log(log_path: Path, entry: dict):
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with open(log_path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


def wait_for_health(url: str, attempts: int, interval: float, dry_run: bool) -> bool:
    if dry_run:
        print(f"(dry-run) Skipping health checks for {url}")
        return True
    for attempt in range(1, attempts + 1):
        try:
            resp = requests.get(url, timeout=5)
            if resp.status_code == 200:
                print(f"Health check #{attempt} OK ({url})")
                return True
            print(f"Health check #{attempt} failed: {resp.status_code}")
        except requests.RequestException as exc:
            print(f"Health check #{attempt} error: {exc}")
        time.sleep(interval)
    return False


def stop_container(name: str, dry_run: bool):
    if not name:
        return
    run_cmd(["docker", "rm", "-f", name], dry_run=dry_run, check=False)


def main():
    parser = argparse.ArgumentParser(description="Automate retraining and deployment pipeline.")
    parser.add_argument("--execute", action="store_true",
                        help="Actually run commands (otherwise dry-run).")
    parser.add_argument("--skip-ingest", action="store_true",
                        help="Skip Kafka ingestion step.")
    parser.add_argument("--append-data", action="store_true",
                        help="Append to ratings CSV when ingesting.")
    parser.add_argument("--ingest-mode", choices=["stream", "historical"],
                        default="historical", help="Kafka ingestion mode.")
    parser.add_argument("--kafka-server", default="fall2025-comp585.cs.mcgill.ca:9092",
                        help="Kafka bootstrap server.")
    parser.add_argument("--team-number", type=int, default=2,
                        help="Team/topic identifier for Kafka.")
    parser.add_argument("--ratings-csv", default=str(REPO_ROOT / "data" / "explicit_ratings_from_kafka.csv"),
                        help="Path to ratings CSV.")
    parser.add_argument("--max-rows", type=int, default=100000,
                        help="Maximum new rows to pull from Kafka per run (0 = unlimited).")
    parser.add_argument("--trainset-path", default=str(REPO_ROOT / "data" / "surprise_trainset.pkl"))
    parser.add_argument("--testset-path", default=str(REPO_ROOT / "data" / "surprise_testset.pkl"))
    parser.add_argument("--model-path", default=str(REPO_ROOT / "models" / "svd_model.pkl"))
    parser.add_argument("--test-size", type=float, default=0.2, help="Test split fraction.")
    parser.add_argument("--k", type=int, default=20, help="Ranking cutoff for evaluation.")
    parser.add_argument("--threshold", type=float, default=3.5,
                        help="Relevance threshold for ranking metrics.")
    parser.add_argument("--rmse-max", type=float, default=1.0,
                        help="Abort if RMSE exceeds this value.")
    parser.add_argument("--precision-min", type=float, default=0.05,
                        help="Abort if precision@k falls below this value.")
    parser.add_argument("--recall-min", type=float, default=0.02,
                        help="Abort if recall@k falls below this value.")
    parser.add_argument("--hit-rate-min", type=float, default=0.1,
                        help="Abort if hit-rate@k falls below this value.")
    parser.add_argument("--mrr-min", type=float, default=0.05,
                        help="Abort if MRR falls below this value.")
    parser.add_argument("--image-name", default="comp585-recommender",
                        help="Docker image base name.")
    parser.add_argument("--canary-port", type=int, default=18080)
    parser.add_argument("--stable-port", type=int, default=8080)
    parser.add_argument("--canary-name", default="movie-rec-canary")
    parser.add_argument("--stable-name", default="movie-rec")
    parser.add_argument("--health-path", default="/health")
    parser.add_argument("--health-attempts", type=int, default=10)
    parser.add_argument("--health-interval", type=float, default=6.0)
    parser.add_argument("--skip-deploy", action="store_true",
                        help="Stop after evaluation without deploying.")
    parser.add_argument("--release-log", default=str(REPO_ROOT / "reports" / "release_history.jsonl"))
    parser.add_argument("--metrics-out", default=str(REPO_ROOT / "reports" / "latest_metrics.json"))
    args = parser.parse_args()

    dry_run = not args.execute
    release_id = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    release_entry = {
        "release_id": release_id,
        "timestamp": datetime.utcnow().isoformat(),
        "image": None,
        "status": "pending",
        "metrics_file": args.metrics_out,
    }
    release_log_path = Path(args.release_log)

    try:
        if not args.skip_ingest:
            ingest_cmd = [
                PYTHON_BIN,
                str(REPO_ROOT / "scripts" / "extract_explicit_ratings.py"),
                "--mode", args.ingest_mode,
                "--kafka-server", args.kafka_server,
                "--team-number", str(args.team_number),
                "--output-file", args.ratings_csv,
                "--max-rows", str(args.max_rows),
            ]
            if args.append_data:
                ingest_cmd.append("--append")
            run_cmd(ingest_cmd, dry_run=dry_run)

        split_cmd = [
            PYTHON_BIN,
            str(REPO_ROOT / "scripts" / "split_train_test_set.py"),
            "--csv-path", args.ratings_csv,
            "--trainset-output", args.trainset_path,
            "--testset-output", args.testset_path,
            "--test-size", str(args.test_size),
        ]
        run_cmd(split_cmd, dry_run=dry_run)

        train_cmd = [
            PYTHON_BIN,
            str(REPO_ROOT / "scripts" / "train_surprise_models.py"),
            "--model", "svd",
            "--output_model_path", args.model_path,
            "--trainset-path", args.trainset_path,
            "--testset-path", args.testset_path,
        ]
        run_cmd(train_cmd, dry_run=dry_run)

        eval_cmd = [
            PYTHON_BIN,
            str(REPO_ROOT / "scripts" / "offline_evaluation.py"),
            "--model-path", args.model_path,
            "--trainset-path", args.trainset_path,
            "--testset-path", args.testset_path,
            "--k", str(args.k),
            "--threshold", str(args.threshold),
            "--metrics-out", args.metrics_out,
            "--rmse-max", str(args.rmse_max),
            "--precision-min", str(args.precision_min),
            "--recall-min", str(args.recall_min),
            "--hit-rate-min", str(args.hit_rate_min),
            "--mrr-min", str(args.mrr_min),
        ]
        run_cmd(eval_cmd, dry_run=dry_run)

        if args.skip_deploy:
            release_entry["status"] = "evaluated"
            append_release_log(release_log_path, release_entry)
            print("Skipping deployment per --skip-deploy flag.")
            return

        image_tag = f"{args.image_name}:{release_id}"
        release_entry["image"] = image_tag
        build_cmd = ["docker", "build", "-t", image_tag, "."]
        run_cmd(build_cmd, dry_run=dry_run, cwd=REPO_ROOT)

        canary_cmd = [
            "docker",
            "run",
            "-d",
            "--rm",
            "--name",
            args.canary_name,
            "-p",
            f"{args.canary_port}:8080",
            image_tag,
        ]
        run_cmd(canary_cmd, dry_run=dry_run)

        health_url = f"http://127.0.0.1:{args.canary_port}{args.health_path}"
        healthy = wait_for_health(health_url, args.health_attempts, args.health_interval, dry_run)
        if not healthy:
            stop_container(args.canary_name, dry_run=dry_run)
            release_entry["status"] = "aborted"
            release_entry["reason"] = "Health checks failed"
            append_release_log(release_log_path, release_entry)
            raise SystemExit("Canary deployment failed health checks.")

        # Promote canary to stable deployment
        stop_container(args.stable_name, dry_run=dry_run)
        promote_cmd = [
            "docker",
            "run",
            "-d",
            "--rm",
            "--name",
            args.stable_name,
            "-p",
            f"{args.stable_port}:8080",
            image_tag,
        ]
        run_cmd(promote_cmd, dry_run=dry_run)

        release_entry["status"] = "deployed"
        append_release_log(release_log_path, release_entry)
        stop_container(args.canary_name, dry_run=dry_run)
        print("\n✅ Release deployed successfully.")

    except subprocess.CalledProcessError as exc:
        release_entry["status"] = "failed"
        release_entry["reason"] = f"Command failed: {' '.join(exc.cmd)}"
        append_release_log(release_log_path, release_entry)
        raise
    except Exception as exc:
        if release_entry.get("status") not in {"aborted", "failed"}:
            release_entry["status"] = "failed"
            release_entry["reason"] = str(exc)
            append_release_log(release_log_path, release_entry)
        raise


if __name__ == "__main__":
    main()
