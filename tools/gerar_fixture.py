"""Gera pastas de teste (iOS e Android) a partir do index.html de referencia.

Uso:
    python -I tools/gerar_fixture.py <index.html de referencia> <pasta media de referencia> <saida>

Cria:
    <saida>/ios/ChatStorage.sqlite, ContactsV2.sqlite, Media/...   (esquema Core Data do WhatsApp iOS)
    <saida>/android/msgstore.db, wa.db, Media/...                  (esquema "novo" do WhatsApp Android)

Os bancos sao apenas fixtures para testar o visualizador; nao sao evidencia.
"""
import json
import shutil
import sqlite3
import sys
from pathlib import Path

APPLE_EPOCH = 978307200


def load_data(index_html: Path):
    t = index_html.read_text(encoding="utf-8", errors="replace")
    i = t.index("const DATA=") + len("const DATA=")
    data, _ = json.JSONDecoder().raw_decode(t, i)
    return data


def build_ios(data, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(out / "ChatStorage.sqlite")
    c = db.cursor()
    c.executescript(
        """
        CREATE TABLE ZWACHATSESSION (Z_PK INTEGER PRIMARY KEY, Z_ENT INTEGER, ZARCHIVED INTEGER, ZHIDDEN INTEGER,
            ZSESSIONTYPE INTEGER, ZUNREADCOUNT INTEGER, ZMESSAGECOUNTER INTEGER, ZLASTMESSAGEDATE TIMESTAMP,
            ZCONTACTJID VARCHAR, ZPARTNERNAME VARCHAR, ZLASTMESSAGETEXT VARCHAR);
        CREATE TABLE ZWAGROUPMEMBER (Z_PK INTEGER PRIMARY KEY, ZCHATSESSION INTEGER, ZISADMIN INTEGER,
            ZMEMBERJID VARCHAR, ZCONTACTNAME VARCHAR);
        CREATE TABLE ZWAMESSAGE (Z_PK INTEGER PRIMARY KEY, ZCHATSESSION INTEGER, ZGROUPMEMBER INTEGER,
            ZISFROMME INTEGER, ZMESSAGETYPE INTEGER, ZMESSAGESTATUS INTEGER, ZSTARRED INTEGER, ZMEDIAITEM INTEGER,
            ZMESSAGEDATE TIMESTAMP, ZSENTDATE TIMESTAMP, ZFROMJID VARCHAR, ZTOJID VARCHAR, ZPUSHNAME VARCHAR,
            ZSTANZAID VARCHAR, ZTEXT VARCHAR);
        CREATE TABLE ZWAMEDIAITEM (Z_PK INTEGER PRIMARY KEY, ZMESSAGE INTEGER, ZFILESIZE INTEGER,
            ZMOVIEDURATION INTEGER, ZLATITUDE FLOAT, ZLONGITUDE FLOAT, ZMEDIALOCALPATH VARCHAR,
            ZXMPPTHUMBPATH VARCHAR, ZTITLE VARCHAR, ZVCARDSTRING VARCHAR, ZMEDIAURL VARCHAR);
        CREATE TABLE ZWAPROFILEPUSHNAME (Z_PK INTEGER PRIMARY KEY, ZJID VARCHAR, ZPUSHNAME VARCHAR);
        """
    )
    for s in data["sessions"]:
        c.execute(
            "INSERT INTO ZWACHATSESSION VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (s["id"], 4, int(s["archived"]), int(s["hidden"]), 1 if s["isGroup"] else 0, s["unread"],
             s["count"], s["last"], s["jid"], s["name"], s["lastText"]),
        )
    members = {}
    push = {}
    media_pk = 0
    for m in data["messages"]:
        gm = None
        if not m["mine"] and m["from"] and m["sender"]:
            push.setdefault(m["from"].split("~")[0] if "@g.us" not in m["from"] else m["from"], m["sender"].strip())
        media_id = None
        if m["media"]:
            a = m["media"][0]
            media_pk += 1
            media_id = media_pk
            c.execute(
                "INSERT INTO ZWAMEDIAITEM VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (media_pk, m["id"], a.get("size"), a.get("duration"), a.get("lat"), a.get("lon"),
                 a.get("path"), a.get("thumb"), a.get("title"), a.get("vcard"), None),
            )
        c.execute(
            "INSERT INTO ZWAMESSAGE VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (m["id"], m["chat"], gm, int(m["mine"]), m["type"], 8 if m["mine"] else 6, int(m["starred"]),
             media_id, m["date"], m["date"], m["from"] or None, m["to"] or None,
             m["sender"].strip() if (m["sender"] and not m["mine"]) else None,
             f"3EB0{m['id']:012X}", m["text"] or None),
        )
    # membros de grupo (a partir dos remetentes das mensagens)
    gm_pk = 0
    for s in data["sessions"]:
        if not s["isGroup"]:
            continue
        senders = {}
        for m in data["messages"]:
            if m["chat"] == s["id"] and not m["mine"] and m["sender"]:
                senders.setdefault(m["sender"].strip(), [])
        for name in senders:
            gm_pk += 1
            jid = f"5511{gm_pk:07d}@s.whatsapp.net"
            members[(s["id"], name)] = gm_pk
            c.execute("INSERT INTO ZWAGROUPMEMBER VALUES (?,?,?,?,?)", (gm_pk, s["id"], 0, jid, name))
    for (sid, name), pk in members.items():
        c.execute(
            "UPDATE ZWAMESSAGE SET ZGROUPMEMBER=? WHERE ZCHATSESSION=? AND ZPUSHNAME=? AND ZISFROMME=0",
            (pk, sid, name),
        )
    for i, (jid, name) in enumerate(push.items(), 1):
        c.execute("INSERT INTO ZWAPROFILEPUSHNAME VALUES (?,?,?)", (i, jid, name))
    db.commit()
    db.close()

    cdb = sqlite3.connect(out / "ContactsV2.sqlite")
    cdb.executescript(
        """CREATE TABLE ZWAADDRESSBOOKCONTACT (Z_PK INTEGER PRIMARY KEY, ZFULLNAME VARCHAR, ZGIVENNAME VARCHAR,
            ZPHONENUMBER VARCHAR, ZWHATSAPPID VARCHAR, ZABOUTTEXT VARCHAR);"""
    )
    for i, ct in enumerate(data["contacts"], 1):
        cdb.execute(
            "INSERT INTO ZWAADDRESSBOOKCONTACT VALUES (?,?,?,?,?,?)",
            (i, ct["name"], ct["first"], ct["phone"], (ct["wa"] + "@s.whatsapp.net") if ct["wa"] else None, None),
        )
    cdb.commit()
    cdb.close()


ANDROID_TYPE = {0: 0, 1: 1, 2: 3, 3: 2, 4: 4, 5: 5, 6: 7, 7: 0, 8: 9, 10: 7}


def build_android(data, out: Path, max_chats=25):
    out.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(out / "msgstore.db")
    c = db.cursor()
    c.executescript(
        """
        CREATE TABLE jid (_id INTEGER PRIMARY KEY, user TEXT, server TEXT, agent INTEGER, device INTEGER,
            type INTEGER, raw_string TEXT);
        CREATE TABLE chat (_id INTEGER PRIMARY KEY, jid_row_id INTEGER, hidden INTEGER, subject TEXT,
            archived INTEGER, sort_timestamp INTEGER);
        CREATE TABLE message (_id INTEGER PRIMARY KEY, chat_row_id INTEGER, from_me INTEGER, key_id TEXT,
            sender_jid_row_id INTEGER, status INTEGER, broadcast INTEGER, recipient_count INTEGER,
            timestamp INTEGER, received_timestamp INTEGER, message_type INTEGER, text_data TEXT, starred INTEGER);
        CREATE TABLE message_media (message_row_id INTEGER PRIMARY KEY, chat_row_id INTEGER, file_path TEXT,
            file_size INTEGER, mime_type TEXT, media_name TEXT, media_caption TEXT, media_duration INTEGER);
        CREATE TABLE message_location (message_row_id INTEGER PRIMARY KEY, chat_row_id INTEGER,
            latitude REAL, longitude REAL, place_name TEXT);
        """
    )
    jids = {}

    def jid_id(raw):
        if raw not in jids:
            jids[raw] = len(jids) + 1
            user, _, server = raw.partition("@")
            c.execute("INSERT INTO jid VALUES (?,?,?,?,?,?,?)",
                      (jids[raw], user, server, 0, 0, 1 if server == "g.us" else 0, raw))
        return jids[raw]

    sessions = sorted(data["sessions"], key=lambda s: -s["count"])[:max_chats]
    keep = {s["id"] for s in sessions}
    for s in sessions:
        last = s["last"]
        c.execute("INSERT INTO chat VALUES (?,?,?,?,?,?)",
                  (s["id"], jid_id(s["jid"]), 0, s["name"] if s["isGroup"] else None, int(s["archived"]),
                   int((last + APPLE_EPOCH) * 1000)))
    members = {}
    for m in data["messages"]:
        if m["chat"] not in keep:
            continue
        sender = None
        if not m["mine"] and m["from"].endswith("@g.us") and m["sender"]:
            name = m["sender"].strip()
            if name not in members:
                members[name] = f"5521{len(members) + 1:07d}@s.whatsapp.net"
            sender = jid_id(members[name])
        ts = int((m["date"] + APPLE_EPOCH) * 1000)
        mt = ANDROID_TYPE.get(m["type"], 0)
        text = m["text"] or None
        c.execute("INSERT INTO message VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (m["id"], m["chat"], int(m["mine"]), f"3EB0{m['id']:012X}", sender, 13 if m["mine"] else 0,
                   0, 0, ts, ts, mt, None if m["media"] else text, int(m["starred"])))
        if m["media"]:
            a = m["media"][0]
            path = a.get("path")
            if path:
                path = "Media/WhatsApp Files/" + path.rsplit("/", 1)[-1]
            c.execute("INSERT INTO message_media VALUES (?,?,?,?,?,?,?,?)",
                      (m["id"], m["chat"], path, a.get("size"), None, a.get("title"), text, a.get("duration")))
            if a.get("lat"):
                c.execute("INSERT INTO message_location VALUES (?,?,?,?,?)",
                          (m["id"], m["chat"], a["lat"], a["lon"], None))
    db.commit()
    db.close()

    wa = sqlite3.connect(out / "wa.db")
    wa.execute("CREATE TABLE wa_contacts (_id INTEGER PRIMARY KEY, jid TEXT, is_whatsapp_user INTEGER, "
               "status TEXT, number TEXT, display_name TEXT, given_name TEXT, wa_name TEXT)")
    for i, ct in enumerate(data["contacts"], 1):
        wa.execute("INSERT INTO wa_contacts VALUES (?,?,?,?,?,?,?,?)",
                   (i, (ct["wa"] + "@s.whatsapp.net") if ct["wa"] else None, 1 if ct["wa"] else 0, None,
                    ct["phone"], ct["name"], ct["first"], None))
    for name, raw in members.items():
        wa.execute("INSERT INTO wa_contacts (jid,is_whatsapp_user,display_name,wa_name) VALUES (?,?,?,?)",
                   (raw, 1, None, name))
    wa.commit()
    wa.close()


def main():
    index_html, media_dir, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    data = load_data(index_html)
    if out.exists():
        shutil.rmtree(out)
    build_ios(data, out / "ios")
    shutil.copytree(media_dir, out / "ios" / "Media")
    build_android(data, out / "android")
    shutil.copytree(media_dir, out / "android" / "Media")
    print("ok", out)


if __name__ == "__main__":
    main()
