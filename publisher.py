"""Buffer publisher. State is persisted by the workflow before external writes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import re
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent
STATE = ROOT / os.environ.get("PUBLISHER_STATE_FILE", "state.json")
CONFIG = ROOT / "config.json"
INBOX = ROOT / "content"


def load(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def split_posts(text):
    return [block.strip() for block in re.split(r"\n(?:[ \t]*\n){2,}|(?m:^[ \t]*---[ \t]*$)", text.replace("\r\n", "\n")) if block.strip()]


def recent_image_hashes(state):
    items = list(state["items"].values())
    # A new post must differ from the previous nine successful posts.
    recent = [item for item in items if item.get("status") == "sent"][-9:]
    pending = [item for item in items if item.get("status") in {"reserved", "queued", "uncertain"}
               or (item.get("status") == "failed" and item.get("retryable"))]
    return {h for item in recent + pending for h in item.get("image_hashes", [])}


def candidates(state):
    source = INBOX / "posts.txt"
    if not source.exists():
        return []
    blocks = split_posts(source.read_text(encoding="utf-8-sig"))
    used_images = recent_image_hashes(state)
    image_pool = []
    folder = INBOX / "images"
    if folder.exists():
        for path in sorted(folder.iterdir()):
            if not path.is_file() or path.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
                continue
            data = path.read_bytes()
            if len(data) > 5_000_000 or not (data.startswith(b"\xff\xd8\xff") or data.startswith(b"\x89PNG\r\n\x1a\n")):
                raise ValueError(f"Invalid image: {path.name}")
            h = digest(data)
            if h not in used_images:
                image_pool.append((path, h))
                used_images.add(h)
    result = []
    seen = set(state["items"])
    for block in blocks:
        text = block.strip()
        if not text:
            continue
        if len(text) > 280:
            raise ValueError("A post in posts.txt exceeds 280 characters")
        key = digest(text.encode())
        if key not in seen:
            result.append((key, text, [], "posts.txt"))
            seen.add(key)
    if folder.exists() and not image_pool:
        return []
    for i, candidate in enumerate(result):
        if image_pool:
            result[i] = (candidate[0], candidate[1], image_pool, candidate[3])
    return result


class Buffer:
    def __init__(self):
        self.key = os.environ["BUFFER_API_KEY"]
        self.remaining = None
        self.reset_in = None

    def request(self, query, variables=None):
        payload = json.dumps({"query": query, "variables": variables or {}}).encode()
        req = urllib.request.Request("https://api.buffer.com", payload, {
            "Authorization": "Bearer " + self.key, "Content-Type": "application/json"})
        try:
            response_context = urllib.request.urlopen(req, timeout=40)
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                retry_after = exc.headers.get("Retry-After", "")
                try:
                    retry_after = int(retry_after)
                except (TypeError, ValueError):
                    retry_after = 900
                raise BufferRateLimitError(retry_after) from None
            # Keep the HTTP status and a bounded response body in the Actions log.
            # Never include request headers, which contain the API key.
            detail = exc.read(1200).decode("utf-8", "replace").replace("\n", " ")
            raise RuntimeError(f"Buffer HTTP {exc.code}: {detail}") from None
        with response_context as response:
            self.remaining = {}
            self.reset_in = {}
            for window, remaining, reset in re.findall(
                    r'"(15m|24h|30d)";\s*r=(\d+)(?:;\s*t=(\d+))?',
                    ",".join(response.headers.get_all("RateLimit", []))):
                self.remaining[window] = int(remaining)
                if reset:
                    self.reset_in[window] = int(reset)
            data = json.load(response)
        if data.get("errors"):
            raise RuntimeError("Buffer GraphQL error; inspect account permissions or schema")
        return data["data"]

    def upload(self, path, org):
        import base64
        enc = lambda s: base64.b64encode(s.encode()).decode()
        data = path.read_bytes()
        req = urllib.request.Request("https://uploads.buffer.com/uploads", data, {
            "Authorization": "Bearer " + self.key, "Tus-Resumable": "1.0.0",
            "Content-Type": "application/offset+octet-stream",
            "Upload-Length": str(len(data)),
            "Upload-Metadata": f"filename {enc(path.name)},organizationId {enc(org)}"}, method="POST")
        with urllib.request.urlopen(req, timeout=60) as response:
            asset = json.load(response)
        if asset.get("status") != "ready" or not asset.get("id"):
            raise RuntimeError("Image upload not ready")
        return asset["id"]


class BufferRateLimitError(RuntimeError):
    def __init__(self, retry_after):
        super().__init__("Buffer API rate limit reached")
        self.retry_after = max(int(retry_after), 60)


def initial():
    return {"items": {}, "next_at": 0, "pause": "", "pause_until": 0,
            "organization_id": "", "api_rate": {}}


def due(state, config, now):
    return (config.get("posting_enabled") is True and not state["pause"]
            and now >= state["next_at"])


def count_month(state, month):
    return sum(v.get("month") == month and v["status"] == "sent"
               for v in state["items"].values())


def next_time(config, now):
    return now + random.randint(config["interval_min_minutes"], config["interval_max_minutes"]) * 60


def save_api_rate(state, api, now=None):
    if api.remaining:
        state["api_rate"] = {
            "remaining": api.remaining,
            "reset_in": api.reset_in or {},
            "observed_at": int(now if now is not None else time.time()),
        }


def quota_is_safe(rate):
    remaining = rate.get("remaining", {})
    return bool(remaining) and all(
        int(remaining.get(window, 0)) >= minimum
        for window, minimum in {"15m": 10, "24h": 20, "30d": 100}.items())


def quota_pause_until(rate, now):
    reset_in = rate.get("reset_in", {})
    below = [window for window, minimum in {"15m": 10, "24h": 20, "30d": 100}.items()
             if int(rate.get("remaining", {}).get(window, 0)) < minimum]
    delay = max((int(reset_in.get(window, 900)) for window in below), default=900)
    return int(now) + max(delay, 60)


def target(api, channel):
    orgs = api.request("query { account { organizations { id } } }")["account"]["organizations"]
    for org in orgs:
        channels = api.request("query($org: OrganizationId!) { channels(input: {organizationId: $org}) { id service } }", {"org": org["id"]})["channels"]
        if any(c["id"] == channel and c["service"] == "twitter" for c in channels):
            return org["id"]
    raise RuntimeError("Configured X channel not found")


def resolve_org(api, channel, config, state, now):
    org = config.get("organization_id") or state.get("organization_id")
    if org:
        return org
    org = target(api, channel)
    state["organization_id"] = org
    save_api_rate(state, api, now)
    return org


def ensure_quota(api, state, now):
    rate = state.get("api_rate", {})
    observed_at = int(rate.get("observed_at", 0))
    # Reuse headers from ordinary API calls. Refresh only on first use or after
    # six hours without a GraphQL response, so other API-key usage is noticed.
    if not rate or now - observed_at >= 6 * 60 * 60:
        api.request("query { account { id } }")
        save_api_rate(state, api, now)
        rate = state.get("api_rate", {})
    if not rate.get("remaining"):
        state["pause"] = "Buffer quota headers unavailable; review required"
        state["pause_until"] = 0
        return False
    if not quota_is_safe(rate):
        state["pause"] = "Buffer API quota below reserve"
        state["pause_until"] = quota_pause_until(rate, now)
        return False
    return True


def available(state, cfg):
    if cfg.get("mixed"):
        import mixed
        return mixed.options(state, cfg, INBOX, recent_image_hashes(state))
    return candidates(state)


def confirmed(state, cfg, sent_at):
    from datetime import datetime
    stamp = datetime.fromisoformat(sent_at.replace("Z", "+00:00")).timestamp()
    state["next_at"] = next_time(cfg, stamp)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["check", "reserve", "preflight", "mark-send", "send", "reconcile", "test", "pause"])
    args = parser.parse_args()
    mode = args.mode
    cfg = load(CONFIG, {})
    state_path = STATE
    state = load(state_path, initial())
    if mode == "pause":
        state["pause"] = "Workflow error or uncertain submission; inspect Actions and Buffer before resuming"
        save(state_path, state)
        return
    if mode == "test":
        assert cfg["interval_min_minutes"] == 55
        assert cfg["interval_max_minutes"] == 65
        assert not due(initial(), {"posting_enabled": False}, 100)
        assert count_month(initial(), "2026-12") == 0
        print("Basic checks passed")
        return
    if mode == "check":
        print(f"Validated {len(available(state, cfg))} unused content files")
        return
    now = int(time.time())
    month = time.strftime("%Y-%m", time.gmtime(now))
    attempt_id = os.environ.get("PUBLISHER_ATTEMPT_ID", "")
    if mode == "reserve":
        cleared_pause = False
        if state["pause"] == "monthly limit" and count_month(state, month) < cfg["monthly_success_limit"]:
            state["pause"] = ""
            cleared_pause = True
        if state["pause"] in {"Buffer API quota below reserve", "Buffer API rate limit reached"}:
            if now < int(state.get("pause_until", 0)):
                print("Waiting for Buffer quota reset")
                return
            state["pause"] = ""
            state["pause_until"] = 0
            state.setdefault("api_rate", {})["observed_at"] = 0
            if any(v["status"] == "reserved" for v in state["items"].values()):
                state["next_at"] = now
            cleared_pause = True
        if state["pause"] == "content exhausted":
            try:
                if available(state, cfg):
                    state["pause"] = ""
                    cleared_pause = True
            except (ValueError, OSError, json.JSONDecodeError):
                pass
        if not due(state, cfg, now):
            print("Paused or not due")
            if cleared_pause:
                save(state_path, state)
            return
        if count_month(state, month) >= cfg["monthly_success_limit"]:
            state["pause"] = "monthly limit"
        elif any(v["status"] == "uncertain" for v in state["items"].values()):
            state["pause"] = "Uncertain submission; inspect Buffer and state before resuming"
        elif any(v["status"] == "queued" for v in state["items"].values()):
            print("Pending Buffer confirmation")
        elif any(v["status"] == "reserved" for v in state["items"].values()):
            # A reservation is safe to retry until mark-send durably changes it
            # to uncertain before the external mutation.
            for item in state["items"].values():
                if item["status"] == "reserved":
                    item["attempt_id"] = attempt_id
            print("Reusing an unsubmitted reservation")
        else:
            try:
                retry = next((v for v in state["items"].values()
                              if v["status"] == "failed" and v["attempts"] < 3
                              and v.get("retryable")), None)
                if retry:
                    retry["status"] = "reserved"
                    retry["attempt_id"] = attempt_id
                    state["next_at"] = next_time(cfg, now)
                    save(state_path, state)
                    return
                options = available(state, cfg)
                if not options:
                    state["pause"] = "content exhausted"
                else:
                    key, text, images, filename = random.choice(options)
                    if filename == "posts.txt" and images:
                        images = [random.choice(images)]
                    state["items"][key] = {"status": "reserved", "file": filename,
                        "text": text,
                        "images": [p.relative_to(INBOX).as_posix() for p, _ in images],
                        "image_hashes": [h for _, h in images], "attempts": 0,
                        "attempt_id": attempt_id}
                    state["next_at"] = next_time(cfg, now)
            except (ValueError, OSError, json.JSONDecodeError) as exc:
                state["pause"] = str(exc)
        save(state_path, state)
        return
    if mode == "preflight" and not any(v["status"] == "reserved" for v in state["items"].values()):
        return
    if mode == "preflight" and state["pause"]:
        return
    if mode == "mark-send":
        if state["pause"]:
            return
        changed = False
        for item in state["items"].values():
            if item["status"] == "reserved" and item.get("attempt_id") == attempt_id:
                item["status"] = "uncertain"
                item["submission_started_at"] = now
                changed = True
        if changed:
            save(state_path, state)
        return
    if mode == "reconcile" and not any(v["status"] == "queued" for v in state["items"].values()):
        return
    if mode == "reconcile" and time.time() < state.get("next_poll_at", 0):
        return
    if mode == "reconcile" and state["pause"] in {"Buffer API quota below reserve", "Buffer API rate limit reached"} \
            and now < int(state.get("pause_until", 0)):
        return
    if mode == "send" and not any(v["status"] == "uncertain" and v.get("attempt_id") == attempt_id
                                   for v in state["items"].values()):
        return
    if mode == "preflight":
        if not cfg.get("posting_enabled"):
            print("Publishing disabled")
            return
        api = Buffer()
        channel = os.environ.get("BUFFER_CHANNEL_ID", cfg.get("channel_id"))
        if not channel:
            raise RuntimeError("Configured channel is missing")
        org = resolve_org(api, channel, cfg, state, now)
        if not ensure_quota(api, state, now):
            save(state_path, state)
            return
        save_api_rate(state, api, now)
        state["organization_id"] = org
        save(state_path, state)
        return
    api = Buffer()
    channel = os.environ.get("BUFFER_CHANNEL_ID", cfg.get("channel_id"))
    if not channel:
        raise RuntimeError("Configured channel is missing")
    if not cfg.get("posting_enabled"):
        print("Publishing disabled")
        return
    org = (cfg.get("organization_id") or state.get("organization_id")) if mode == "send" else ""
    if mode == "send" and not org:
        raise RuntimeError("Buffer organization ID was not saved during preflight")
    for key, item in state["items"].items():
        if mode == "reconcile" and item["status"] == "queued":
            query = "query($id: PostId!) { post(input: {id: $id}) { id status sentAt } }"
            post = api.request(query, {"id": item["buffer_id"]})["post"]
            save_api_rate(state, api, now)
            if post and post["status"] == "sent" and post.get("sentAt"):
                item["status"] = "sent"
                item["month"] = post["sentAt"][:7]
                confirmed(state, cfg, post["sentAt"])
            elif post and post["status"] == "error":
                item["status"] = "failed"
                state["pause"] = "Buffer publication failed; review before retry"
            state["next_poll_at"] = now + 900
            if not quota_is_safe(state.get("api_rate", {})):
                state["pause"] = "Buffer API quota below reserve"
                state["pause_until"] = quota_pause_until(state["api_rate"], now)
        if mode == "send" and item["status"] == "uncertain" and item.get("attempt_id") == attempt_id:
            if state["pause"] or count_month(state, month) >= cfg["monthly_success_limit"]:
                return
            text = item["text"]
            if digest(text.encode()) != key:
                state["pause"] = "reserved content changed"
                break
            if item["file"] in ("goal", "quote", "question"):
                import mixed
                mixed.restore(item, INBOX)
            elif item["file"] == "posts.txt":
                if text not in split_posts((INBOX / "posts.txt").read_text(encoding="utf-8-sig")):
                    state["pause"] = "reserved content changed"
                    break
            else:
                state["pause"] = "Legacy reservation requires review"
                break
            if [digest((INBOX / name).read_bytes()) for name in item["images"]] != item["image_hashes"]:
                state["pause"] = "reserved image changed"
                break
            assets = [api.upload(INBOX / name, org) for name in item["images"]]
            query = """mutation($input: CreatePostInput!) {
              createPost(input: $input) {
                ... on PostActionSuccess { post { id status sentAt } }
                ... on MutationError { message }
              }
            }"""
            data = {"text": text, "channelId": channel,
                    "schedulingType": "automatic", "mode": "shareNow"}
            if assets:
                data["assets"] = [{"image": {"id": a}} for a in assets]
            # The uncertain state was committed before this mutation. If this
            # request has an unknown outcome, later runs must not resubmit it.
            result = api.request(query, {"input": data})["createPost"]
            save_api_rate(state, api, now)
            if result.get("post"):
                item["buffer_id"] = result["post"]["id"]
                post = result["post"]
                item.pop("attempt_id", None)
                item.pop("submission_started_at", None)
                if post.get("status") == "sent" and post.get("sentAt"):
                    item["status"] = "sent"
                    item["month"] = post["sentAt"][:7]
                    confirmed(state, cfg, post["sentAt"])
                else:
                    item["status"] = "queued"
                    state["next_poll_at"] = now + 900
            else:
                item["attempts"] += 1
                item["status"] = "failed"
                item.pop("attempt_id", None)
                item.pop("submission_started_at", None)
                item["retryable"] = item["attempts"] < 3
                if not item["retryable"]:
                    state["pause"] = "Buffer rejected post three times; review required"
            if not quota_is_safe(state.get("api_rate", {})):
                state["pause"] = "Buffer API quota below reserve"
                state["pause_until"] = quota_pause_until(state["api_rate"], now)
            break
    save(state_path, state)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        import sys
        if len(sys.argv) > 1 and sys.argv[1] in {"send", "preflight", "reconcile", "reserve"}:
            state = load(STATE, initial())
            if isinstance(exc, BufferRateLimitError):
                state["pause"] = "Buffer API rate limit reached"
                state["pause_until"] = int(time.time()) + exc.retry_after
                for item in state["items"].values():
                    if item["status"] == "uncertain" and item.get("attempt_id") == os.environ.get("PUBLISHER_ATTEMPT_ID", ""):
                        item["status"] = "reserved"
                        item.pop("attempt_id", None)
                        item.pop("submission_started_at", None)
            else:
                state["pause"] = f"Operation failed ({type(exc).__name__}); inspect Buffer before resuming"
            save(STATE, state)
        raise
