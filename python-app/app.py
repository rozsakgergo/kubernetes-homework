import os
import socket
import time
import math
import requests

from flask import Flask, jsonify, request
from concurrent.futures import ThreadPoolExecutor


app = Flask(__name__)

VERSION = "2.0"
HOSTNAME = socket.gethostname()


@app.route("/api/message")
def message():
    return jsonify({
        "message": "Hello from Python v2.0!",
        "application": "Kubernetes homework",
        "version": VERSION,
        "hostname": HOSTNAME
    })


@app.route("/api/info")
def info():
    return jsonify({
        "hostname": HOSTNAME,
        "version": VERSION
    })


def is_prime(number):
    if number < 2:
        return False

    for i in range(2, math.isqrt(number) + 1):
        if number % i == 0:
            return False

    return True


@app.route("/api/compute")
def compute():
    seconds = request.args.get("seconds", default=5, type=int)
    seconds = max(1, min(seconds, 15))

    start = time.perf_counter()
    count = 0
    number = 2

    while time.perf_counter() - start < seconds:
        if is_prime(number):
            count += 1

        number += 1

    execution_time = time.perf_counter() - start

    return jsonify({
        "hostname": HOSTNAME,
        "execution_time": round(execution_time, 2),
        "calculation": "prime numbers",
        "result": count
    })


@app.route("/health")
def health():
    return jsonify({"status": "OK"}), 200


def send_request(backend_url, duration):
    try:
        response = requests.get(
            f"{backend_url}/api/compute",
            params={"seconds": duration},
            timeout=30
        )

        response.raise_for_status()

        print(f"Response: {response.json()}", flush=True)

    except requests.RequestException as error:
        print(f"Request failed: {error}", flush=True)


def load_generator():
    backend_url = os.environ["BACKEND_URL"]
    interval = float(os.environ["REQUEST_INTERVAL"])
    duration = int(os.environ["COMPUTE_DURATION"])
    concurrency = int(os.environ["CONCURRENT_REQUESTS"])

    print("Load generator started", flush=True)
    print(f"Backend: {backend_url}", flush=True)
    print(f"Interval: {interval}s", flush=True)
    print(f"Duration: {duration}s", flush=True)
    print(f"Concurrent requests: {concurrency}", flush=True)

    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        while True:
            futures = []

            for _ in range(concurrency):
                future = executor.submit(
                    send_request,
                    backend_url,
                    duration
                )
                futures.append(future)

            for future in futures:
                future.result()

            time.sleep(interval)


if __name__ == "__main__":
    mode = os.getenv("APP_MODE", "server")

    if mode == "server":
        app.run(host="0.0.0.0", port=5000, threaded=True)

    elif mode == "load-generator":
        load_generator()

    else:
        raise ValueError(f"Unknown APP_MODE: {mode}")