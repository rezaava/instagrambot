import os, json, sys, base64, hashlib, requests
from cryptography.fernet import Fernet, InvalidToken

TG = os.environ["TELEGRAM_BOT_TOKEN"]
FERNET = Fernet(base64.urlsafe_b64encode(hashlib.sha256(os.environ["ENCRYPTION_KEY"].encode()).digest()))
IG = os.environ.get("IG_API", "https://graph.instagram.com/v21.0")
DB = "data.enc"
MAX_REPLIES_PER_RUN = 30  # per rule, to avoid spam limits


def load():
    if not os.path.exists(DB):
        return {"offset": 0, "users": {}}
    try:
        return json.loads(FERNET.decrypt(open(DB, "rb").read()))
    except InvalidToken:
        sys.exit("ENCRYPTION_KEY wrong")


def save(d):
    open(DB, "wb").write(FERNET.encrypt(json.dumps(d).encode()))


def tg(method, **p):
    try:
        r = requests.post(f"https://api.telegram.org/bot{TG}/{method}", json=p, timeout=30).json()
        if not r.get("ok"):
            print("TG API ERROR", method, r)
        return r
    except Exception as e:
        print("tg error", e)
        return {}


def say(chat, text):
    tg("sendMessage", chat_id=chat, text=text)


HELP = ("سلام! این ربات به کامنت‌های پست اینستاگرامت خودکار جواب میده.\n\n"
        "/add - افزودن پست جدید\n/list - لیست پست‌ها\n/remove شماره - حذف\n/cancel - لغو\n\n"
        "⚠️ توکن پیام‌ت بعد از دریافت از چت حذف میشه، ولی فقط اگه به صاحب ربات اعتماد داری توکن بده.\n"
        "اکانت باید Business/Creator باشه و توکن دسترسی مدیریت کامنت داشته باشه.")


def handle(d, m):
    chat = str(m["chat"]["id"])
    text = (m.get("text") or "").strip()
    u = d["users"].setdefault(chat, {"state": None, "tmp": {}, "rules": []})
    if text.startswith("/start") or text.startswith("/help"):
        return say(chat, HELP)
    if text.startswith("/cancel"):
        u["state"], u["tmp"] = None, {}
        return say(chat, "لغو شد.")
    if text.startswith("/add"):
        u["state"], u["tmp"] = "token", {}
        return say(chat, "توکن دسترسی اینستاگرام رو بفرست:")
    if text.startswith("/list"):
        if not u["rules"]:
            return say(chat, "چیزی ثبت نشده.")
        return say(chat, "\n\n".join(f"{i+1}) پست {r['media_id']}\nپاسخ: {r['reply']}" for i, r in enumerate(u["rules"])))
    if text.startswith("/remove"):
        try:
            i = int(text.split()[1]) - 1
            u["rules"].pop(i)
            return say(chat, "حذف شد.")
        except Exception:
            return say(chat, "مثال: /remove 1")
    st = u["state"]
    if st == "token":
        tg("deleteMessage", chat_id=chat, message_id=m["message_id"])
        try:
            r = requests.get(f"{IG}/me", params={"fields": "username", "access_token": text}, timeout=30).json()
        except Exception:
            r = {}
        if "username" not in r:
            return say(chat, "توکن نامعتبره. دوباره بفرست یا /cancel")
        u["tmp"] = {"token": text, "username": r["username"]}
        u["state"] = "media"
        return say(chat, f"اکانت @{r['username']} تایید شد ✅\nحالا شناسه پست (media id) رو بفرست:")
    if st == "media":
        u["tmp"]["media_id"] = text
        u["state"] = "reply"
        return say(chat, "متن پاسخ خودکار رو بفرست:")
    if st == "reply":
        t = u["tmp"]
        u["rules"].append({"token": t["token"], "username": t["username"], "media_id": t["media_id"],
                           "reply": text, "replied": [], "init": False})
        u["state"], u["tmp"] = None, {}
        return say(chat, "ثبت شد ✅ از این به بعد به کامنت‌های جدید جواب داده میشه (کامنت‌های قبلی نادیده گرفته میشن).")
    say(chat, HELP)


def fetch_comments(r):
    out, url = [], f"{IG}/{r['media_id']}/comments"
    params = {"fields": "id,username,text", "limit": 50, "access_token": r["token"]}
    for _ in range(5):
        j = requests.get(url, params=params, timeout=30).json()
        if "error" in j:
            raise RuntimeError(j["error"].get("message", "error"))
        out += j.get("data", [])
        url = j.get("paging", {}).get("next")
        if not url:
            break
        params = None
    return out


def process_rule(chat, r):
    comments = fetch_comments(r)
    seen = set(r["replied"])
    if not r["init"]:
        r["replied"] = [c["id"] for c in comments]
        r["init"] = True
        return
    n = 0
    for c in reversed(comments):
        if c["id"] in seen or c.get("username") == r["username"]:
            continue
        if n >= MAX_REPLIES_PER_RUN:
            break
        j = requests.post(f"{IG}/{c['id']}/replies",
                          data={"message": r["reply"], "access_token": r["token"]}, timeout=30).json()
        if "error" in j:
            print("reply fail", j["error"].get("message"))
            if j["error"].get("code") in (4, 17, 32, 613):
                break
            continue
        r["replied"].append(c["id"])
        n += 1
    r["replied"] = r["replied"][-2000:]


def step(d):
    tg("deleteWebhook")
    ups = tg("getUpdates", offset=d["offset"], timeout=0).get("result", [])
    if ups:
        print("updates:", len(ups))
    for up in ups:
        d["offset"] = up["update_id"] + 1
        if "message" in up:
            try:
                handle(d, up["message"])
            except Exception as e:
                print("handle error", e)
    save(d)


def comments_step(d):
    for chat, u in d["users"].items():
        for r in u["rules"]:
            try:
                process_rule(chat, r)
            except Exception as e:
                print("rule error", r["media_id"], e)
                if r.get("err") != str(e):
                    r["err"] = str(e)
                    say(chat, f"خطا برای پست {r['media_id']}: {e}\nشاید توکن منقضی شده؛ دوباره /add بزن.")
    save(d)


def main():
    import time
    total = int(os.environ.get("RUN_SECONDS", "0"))
    end = time.time() + total
    d = load()
    last_c = 0
    while True:
        step(d)
        if time.time() - last_c >= 120:  # comments every 2 min
            comments_step(d)
            last_c = time.time()
        if time.time() >= end:
            break
        time.sleep(5)


if __name__ == "__main__":
    main()
