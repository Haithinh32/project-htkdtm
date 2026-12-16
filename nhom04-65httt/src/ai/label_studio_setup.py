"""Dựng project Label Studio cho Owner Score và xuất kết quả gán nhãn.

Chỉ gọi Label Studio chạy local (profile ``labeling`` trong docker-compose).
Không đọc / ghi PostgreSQL, không đưa dữ liệu ra ngoài máy.

    python label_studio_setup.py setup  --dir "%LOCALAPPDATA%\\htkdtm-ai\\owner_score_v4"
    python label_studio_setup.py export --dir "%LOCALAPPDATA%\\htkdtm-ai\\owner_score_v4"
    python label_studio_setup.py merge  --dir ... --inputs a.json b.json c.json

``setup``  tạo project (nếu chưa có) từ label_config.xml và nạp tasks.json, mỗi
           task được gắn ``phan`` = 1/2/3 để chia việc: mỗi người gán 2 phần,
           nên mỗi mẫu có 2 người gán độc lập.
           ``--member N``: mỗi người chạy Label Studio trên máy mình, chỉ nạp
           2 phần của người N.
``export`` tải JSON đầy đủ thành annotations.json (hoặc ``--out``) và in độ
           đồng thuận giữa người gán (Cohen's kappa).
``merge``  gộp file export của từng người thành annotations.json, rồi chạy
           ``owner_dataset.py import``.
"""

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from collections import Counter
from itertools import combinations
from pathlib import Path

AI_DIR = Path(__file__).resolve().parent
ROOT_DIR = AI_DIR.parent.parent if AI_DIR.parent.name == "src" else AI_DIR

CONTAINER = "htkdtm-label-studio"

DEFAULT_TITLE = "Owner Score v4 - người đăng"

PARTS = 3

# Người gán i làm phần i và phần i+1 -> mỗi phần có đúng 2 người gán.
ASSIGNMENT = {
    member: (member, member % PARTS + 1)
    for member in range(1, PARTS + 1)
}

ENABLE_LEGACY_TOKEN = (
    "from jwt_auth.models import JWTSettings\n"
    "from organizations.models import Organization\n"
    "for o in Organization.objects.all():\n"
    "    s, _ = JWTSettings.objects.get_or_create(organization=o)\n"
    "    s.legacy_api_tokens_enabled = True\n"
    "    s.save()\n"
)


def read_env():
    """Biến môi trường, bổ sung từ .env ở gốc dự án nếu thiếu."""

    env = {}

    path = ROOT_DIR / ".env"

    if path.exists():

        for line in path.read_text(encoding="utf-8").splitlines():

            key, sep, value = line.partition("=")

            if sep and not key.strip().startswith("#"):
                env[key.strip()] = value.strip()

    env.update({k: v for k, v in os.environ.items() if k.startswith("LABEL_STUDIO_")})

    return env


class LabelStudio:

    def __init__(self, url, token):

        if not token:
            raise SystemExit("Thiếu LABEL_STUDIO_TOKEN trong .env")

        self.url = url.rstrip("/")

        self.token = token

    def call(self, method, path, body=None, raw=False):

        data = None if body is None else json.dumps(body).encode("utf-8")

        req = urllib.request.Request(
            self.url + path,
            data=data,
            method=method,
            headers={
                "Authorization": f"Token {self.token}",
                "Content-Type": "application/json",
            },
        )

        with urllib.request.urlopen(req, timeout=120) as resp:

            payload = resp.read()

        return payload if raw else json.loads(payload or b"null")

    def ensure_token(self):
        """Label Studio >= 1.17 tắt token kiểu cũ theo mặc định: bật lại
        cho tổ chức local (chỉ tác động container của nhóm)."""

        try:
            self.call("GET", "/api/projects?page_size=1")
            return

        except urllib.error.HTTPError as exc:

            if exc.code != 401:
                raise

        subprocess.run(
            [
                "docker", "exec", CONTAINER, "sh", "-c",
                "cd /label-studio/label_studio && python manage.py shell -c "
                + json.dumps(ENABLE_LEGACY_TOKEN),
            ],
            check=True,
            capture_output=True,
        )

        self.call("GET", "/api/projects?page_size=1")

    def find_project(self, title):

        page = self.call("GET", "/api/projects?page_size=1000")

        items = page.get("results", page) if isinstance(page, dict) else page

        return next((p for p in items if p.get("title") == title), None)


def split_tasks(tasks):
    """Gắn phần 1..PARTS theo thứ tự (tasks.json đã được xáo bằng seed)."""

    return [
        {"data": {**task["data"], "phan": i % PARTS + 1}}
        for i, task in enumerate(tasks)
    ]


def setup(ls, folder, title, member=None):

    tasks = split_tasks(
        json.loads((folder / "tasks.json").read_text(encoding="utf-8"))
    )

    if member:
        tasks = [t for t in tasks if t["data"]["phan"] in ASSIGNMENT[member]]

    config = (folder / "label_config.xml").read_text(encoding="utf-8")

    project = ls.find_project(title)

    if project is None:

        project = ls.call("POST", "/api/projects", {
            "title": title,
            "label_config": config,
            "description": (
                "Gán vai trò người đăng từ nội dung tin công khai. "
                "Không gọi điện, không tra cứu thêm thông tin cá nhân. "
                "Không chắc -> khong_du_can_cu."
            ),
            "show_skip_button": True,
            "maximum_annotations": 2,
        })

    pid = project["id"]

    existing = ls.call("GET", f"/api/projects/{pid}")["task_number"]

    if existing:

        print(f"Project {pid} đã có {existing} task, không nạp lại.")

    else:

        ls.call("POST", f"/api/projects/{pid}/import", tasks)

        print(f"Đã nạp {len(tasks)} task vào project {pid}.")

    print(f"Mở {ls.url}/projects/{pid}/data")

    for member, parts in ASSIGNMENT.items():
        print(f"  Người {member}: lọc cột phan = {parts[0]} rồi phan = {parts[1]}")

    return pid


def cohen_kappa(pairs):

    n = len(pairs)

    if not n:
        return None

    agree = sum(a == b for a, b in pairs) / n

    left = Counter(a for a, _ in pairs)

    right = Counter(b for _, b in pairs)

    expected = sum(left[k] * right[k] for k in left) / (n * n)

    return None if expected == 1 else (agree - expected) / (1 - expected)


def agreement(tasks):
    """Đồng thuận giữa các cặp người gán trên cùng task (bỏ bản bị hủy)."""

    pairs = []

    for task in tasks:

        votes = []

        for ann in task.get("annotations") or []:

            if ann.get("was_cancelled"):
                continue

            for r in ann.get("result") or []:

                if r.get("from_name") == "poster_group":
                    votes.append((r.get("value") or {}).get("choices", [None])[0])

        pairs.extend(combinations(votes, 2))

    done = Counter(
        sum(not a.get("was_cancelled") for a in t.get("annotations") or [])
        for t in tasks
    )

    return {
        "tasks": len(tasks),
        "tasks_by_annotation_count": dict(sorted(done.items())),
        "pairs": len(pairs),
        "percent_agreement": (
            round(sum(a == b for a, b in pairs) / len(pairs), 4) if pairs else None
        ),
        "cohen_kappa": (
            None if not pairs else round(cohen_kappa(pairs), 4)
        ),
    }


def merge(paths):
    """Gộp nhiều file export: 1 task / sample_id, nối annotations."""

    merged = {}

    for path in paths:

        for task in json.loads(Path(path).read_text(encoding="utf-8")):

            sid = task["data"]["sample_id"]

            slot = merged.setdefault(sid, {"data": task["data"], "annotations": []})

            if slot["data"] != task["data"]:
                raise SystemExit(f"Dữ liệu task {sid} khác nhau giữa các file")

            slot["annotations"].extend(task.get("annotations") or [])

    return list(merged.values())


def export(ls, folder, title, out=None):

    project = ls.find_project(title)

    if project is None:
        raise SystemExit("Chưa có project, chạy setup trước.")

    raw = ls.call(
        "GET",
        f"/api/projects/{project['id']}/export?exportType=JSON&download_all_tasks=true",
        raw=True,
    )

    tasks = json.loads(raw)

    out = Path(out) if out else folder / "annotations.json"

    out.write_text(json.dumps(tasks, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(
        {"output": str(out), **agreement(tasks)},
        ensure_ascii=False,
        indent=2,
    ))


def main():

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

    parser.add_argument("command", choices=("setup", "export", "merge"))

    parser.add_argument("--dir", required=True)

    parser.add_argument("--title", default=DEFAULT_TITLE)

    parser.add_argument("--member", type=int, choices=sorted(ASSIGNMENT))

    parser.add_argument("--out")

    parser.add_argument("--inputs", nargs="+")

    args = parser.parse_args()

    folder = Path(args.dir)

    if args.command == "merge":

        if not args.inputs:
            raise SystemExit("merge cần --inputs")

        tasks = merge(args.inputs)

        out = Path(args.out) if args.out else folder / "annotations.json"

        out.write_text(json.dumps(tasks, ensure_ascii=False, indent=2), encoding="utf-8")

        print(json.dumps({"output": str(out), **agreement(tasks)}, ensure_ascii=False, indent=2))

        return

    env = read_env()

    ls = LabelStudio(
        env.get("LABEL_STUDIO_URL", "http://127.0.0.1:8091"),
        env.get("LABEL_STUDIO_TOKEN"),
    )

    ls.ensure_token()

    if args.command == "setup":
        setup(ls, folder, args.title, args.member)
    else:
        export(ls, folder, args.title, args.out)


if __name__ == "__main__":

    sys.exit(main())
