#!/usr/bin/env python3

import json
import os
import signal
import subprocess
import sys
import time
import shutil
import redis
from pathlib import Path

import coords
from click import *
from checker import *

REDIS_URL = os.environ.get("REDIS_URL", "redis://redis:6379/0")
TIMEOUT = int(os.environ.get("CONVERT_TIMEOUT", "600"))
STATUS_PREFIX = os.environ.get("STATUS_PREFIX", "laravel-database-model:status:")
BAZIS_QUEUE = os.environ.get("BAZIS_QUEUE", "laravel-database-model:bazis")
BLENDER_QUEUE = os.environ.get("BLENDER_QUEUE", "laravel-database-model:blender")
MODEL_B3D_DIR_PREFIX = os.environ.get("MODEL_B3D_DIR_PREFIX", r"C:\Users\app\Desktop\Shared\model")
MODEL_OBJ_DIR_PREFIX = os.environ.get("MODEL_OBJ_DIR_PREFIX", r"C:\Users\app\Desktop\Shared\model")

_stop = False

def _handle_signal(signum, frame):
    global _stop
    _stop = True

def dispatch_save_done(r, id, file_name):
    pipe = r.pipeline(transaction=True)

    pipe.hset(STATUS_PREFIX + id, mapping={
        "stage": "saver",
        "status": "queued"
    })

    pipe.lpush(BLENDER_QUEUE, json.dumps({
        "id": id,
        "fileName": file_name
    }, ensure_ascii=False))

    pipe.execute()

def run_bazis_clicker(file_b3d_path, file_obj_path):
    # p1 =  Path(r"C:\Users\app\Desktop\cabinet.b3d")
    # p2 =  Path(r"C:\Users\app\Desktop\blender\shkaf.obj")

    result = subprocess.run(
        [sys.executable, "convert.py", file_b3d_path, file_obj_path],
        capture_output=True,
        text=True,
        check=True,  # выбросит CalledProcessError при ошибке
        timeout=TIMEOUT,
    )

def main():
    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    click(coords.BAZIS_EXE)
    wait_until(coords.BAZIS_IS_READY_REGION, coords.BAZIS_IS_READY_RGB)
    print("Bazis is ready")

    r = redis.Redis.from_url(REDIS_URL, decode_responses=True)
    print(f"worker started: redis={REDIS_URL} queue={BAZIS_QUEUE} blender_queue={BLENDER_QUEUE}", flush=True)

    while not _stop:
        try:
            item = r.brpop(BAZIS_QUEUE, timeout=5)
        except redis.RedisError as e:
            print(f"redis error: {e}; retry in 2s", flush=True)
            time.sleep(2)
            continue

        if item is None:
            continue

        _queue, payload = item

        data = json.loads(payload)
        id = data['id']

        model_path = MODEL_B3D_DIR_PREFIX + "\\" + id + "\\bazis\\" + data['fileName']
        print(f"Found model: {model_path}", flush=True)

        if not os.path.exists(model_path):
#             report(r, job_id, "error", error=f"input not found: {src}")
            print(f"job {id}: input not found: {model_path}", flush=True)
            continue

        print("__Create dir")
        obj_file_dir = MODEL_OBJ_DIR_PREFIX  + "\\" + id + "\\blender\\"
        p = Path(obj_file_dir)
        if p.exists():
            shutil.rmtree(p)
        Path(obj_file_dir).mkdir(parents=True, exist_ok=True)

        dst = obj_file_dir + data['transFileName'] + ".obj"
        print(dst)

        try:
            r.hset(STATUS_PREFIX + id, mapping={"stage": "bazis", "status": "processing"})

            proc = run_bazis_clicker(model_path, dst)

            print(proc)
        except subprocess.TimeoutExpired:
#             report(r, job_id, "error", error=f"blender timed out after {TIMEOUT}s")
            print(f"job {id}: timeout", flush=True)
            continue
        except FileNotFoundError as e:
#             report(r, job_id, "error", error=f"blender not found: {e}")
            print(f"job {id}: convert.py not found", flush=True)
            continue

#         if proc.returncode != 0 or not os.path.exists(dst):
#             log = ((proc.stdout or "") + "\n" + (proc.stderr or ""))[-4000:]
#             err = f"conversion failed (rc={proc.returncode})"
# #             report(r, job_id, "error", error=err, log=log)
# #             print(f"job {job_id}: {err}\n{log}", flush=True)
#             continue

        dispatch_save_done(r, id, data['transFileName'])

        size = os.path.getsize(dst)
        print(f"Done - ID: {id}: done -> {dst} ({size} bytes)", flush=True)

    print("worker stopped", flush=True)


if __name__ == "__main__":
#     time.sleep(5)
    main()


