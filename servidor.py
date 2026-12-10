import io
import json
import os
import shutil
import hashlib
import base64
import hmac
import smtplib
import sqlite3
import secrets
import re
import time
import uuid
from contextlib import closing
from email.message import EmailMessage
from decimal import Decimal, InvalidOperation
from urllib.parse import parse_qsl, urlencode, urlsplit
from urllib.request import Request, urlopen
import subprocess
import sys
import tempfile
import textwrap
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import BoundedSemaphore, Lock

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
FONT_ROOT = Path(os.environ.get("NOEL_FONT_DIR", "/usr/share/fonts/truetype/dejavu"))
CLIP_ROOT = Path(os.environ.get("NOEL_CLIP_DIR", ROOT / "trechos"))
GIFTS = ("uma bicicleta", "uma boneca", "um jogo", "um kit de desenho", "surpresa")
ACHIEVEMENTS = (
    "se dedicou na escola", "ajudou em casa", "aprendeu a ler",
    "foi gentil com os amigos",
)
WISHES = (
    "continue acreditando no que consegue fazer",
    "continue ajudando quem precisa",
    "continue descobrindo coisas novas",
)
RENDER_SLOTS = BoundedSemaphore(2)
ORDER_LOCKS = tuple(Lock() for _ in range(16))
DATA = Path(os.environ.get("NOEL_DATA_DIR", ROOT / "dados"))
OFFER = json.loads((ROOT / "oferta.json").read_text())
PAYMENT_MODE = os.environ.get("NOEL_PAGAMENTO", "demo")
LIVE = PAYMENT_MODE != "demo"
MP_TOKEN = os.environ.get("MP_ACCESS_TOKEN", "")
PUBLIC_URL = os.environ.get("NOEL_PUBLIC_URL", "").rstrip("/")
HOTMART_CHECKOUT = os.environ.get("NOEL_HOTMART_CHECKOUT", "")
HOTMART_TOKEN = os.environ.get("NOEL_HOTMART_HOTTOK", "")
LINK_SECRET = os.environ.get("NOEL_LINK_SECRET", "")
SMTP_HOST = os.environ.get("NOEL_SMTP_HOST", "")
SMTP_FROM = os.environ.get("NOEL_SMTP_FROM", "")
RESEND_KEY = os.environ.get("NOEL_RESEND_API_KEY", "")
RESEND_FROM = os.environ.get("NOEL_RESEND_FROM", "")
PRODUCT_ID = "9206934"
LETTER_PRODUCT_ID = "9207042"
VOICE = shutil.which("espeak-ng") or shutil.which("espeak")
RETENTION_SECONDS = 30 * 24 * 60 * 60


def read_message(payload):
    if not isinstance(payload, dict):
        raise ValueError("Dados do recado inválidos.")
    name = payload.get("nome")
    if not isinstance(name, str):
        raise ValueError("Preencha o nome.")
    name = " ".join(unicodedata.normalize("NFC", name).split())
    if (not 1 <= len(name) <= 36
            or not any(c.isalpha() for c in name)
            or not all(c.isalpha() or unicodedata.category(c).startswith("M")
                       or c in " -’'" for c in name)):
        raise ValueError("Use um nome com letras, espaços ou hífen.")
    achievement = payload.get("conquista")
    wish = payload.get("incentivo")
    if achievement not in ACHIEVEMENTS or wish not in WISHES:
        raise ValueError("Escolha uma conquista e um incentivo.")
    gift = payload.get("presente", "surpresa")
    if gift not in GIFTS:
        raise ValueError("Escolha um presente.")
    return name, achievement, wish, gift


def font(size, serif=False):
    family = "DejaVuSerif" if serif else "DejaVuSans"
    return ImageFont.truetype(str(FONT_ROOT / (family + ".ttf")), size)


def centered(draw, value, y, width, typeface, fill):
    left, _, right, _ = draw.textbbox((0, 0), value, font=typeface)
    draw.text(((width - (right - left)) / 2 - left, y), value, font=typeface, fill=fill)


def render_card(path, heading, body, scene, preview):
    width, height = 540, 960
    image = Image.new("RGB", (width, height), "#102e29")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((26, 26, 513, 933), radius=35, outline="#e5bd7d", width=2)
    for x, y in [(90, 184), (435, 163), (400, 740), (105, 753), (140, 148)]:
        draw.line((x - 6, y, x + 6, y), fill="#debd82", width=2)
        draw.line((x, y - 6, x, y + 6), fill="#debd82", width=2)
    draw.rounded_rectangle((62, 235, 477, 719), radius=15, fill="#fff7e6")
    draw.rounded_rectangle((229, 196, 310, 274), radius=39, fill="#a13742")
    centered(draw, "N", 210, width, font(33, True), "#fff7e6")
    centered(draw, OFFER["marca"].upper(), 90, width, font(22), "#e5bd7d")
    heading_lines = textwrap.wrap(heading, width=18)
    for index, line in enumerate(heading_lines):
        size = 37
        while draw.textlength(line, font=font(size, True)) > 365:
            size -= 1
        centered(draw, line, 308 + index * 40, width, font(size, True), "#792c36")
    for index, line in enumerate(textwrap.wrap(body, width=25)):
        centered(draw, line, 450 + index * 38, width, font(25), "#183830")
    centered(draw, "PRÉVIA" if preview else scene, 843, width, font(19), "#e5bd7d")
    image.save(path)


def render_segment(path, scene, voice, preview=False):
    heading, body, label, duration = scene
    frame = path.with_suffix(".png")
    render_card(frame, heading, body, label, preview)
    command = ["ffmpeg", "-nostdin", "-v", "error", "-loop", "1",
               "-framerate", "25", "-i", str(frame)]
    if voice:
        audio = path.with_suffix(".wav")
        subprocess.run([voice, "-v", "pt-br", "-s", "141", "-p", "33",
                        "-w", str(audio), "--", f"{heading} {body}"],
                       check=True, timeout=15, capture_output=True)
        command += ["-i", str(audio), "-af", "apad=pad_dur=0.5", "-shortest"]
    else:
        command += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", str(duration)]
    command += ["-vf", "fade=t=in:st=0:d=0.25", "-c:v", "libx264",
                "-threads", "2", "-pix_fmt", "yuv420p", "-preset", "fast",
                "-c:a", "aac", "-ar", "48000", "-ac", "1", "-movflags", "+faststart", str(path)]
    subprocess.run(command, check=True, timeout=45, capture_output=True)
    frame.unlink()
    if voice:
        audio.unlink()


def reusable_scenes():
    gifts = (
        ("Um pedido de Natal",
         f"Soube que {gift} está na sua lista de desejos." if gift != "surpresa"
         else "Vou guardar a sua lista de desejos como surpresa.",
         "DA LISTA DE NATAL", 5)
        for gift in GIFTS
    )
    achievements = (
        ("Que orgulho!", f"Soube que você {achievement} este ano.",
         "UMA CONQUISTA PARA LEMBRAR", 6)
        for achievement in ACHIEVEMENTS
    )
    wishes = (
        ("Para o próximo ano", f"Espero que você {wish}.",
         "UM PEDIDO DO NOEL", 7)
        for wish in WISHES
    )
    scenes = {
        f"{prefix}-{index}": scene
        for prefix, options in (("presente", gifts), ("conquista", achievements), ("incentivo", wishes))
        for index, scene in enumerate(options, start=1)
    }
    scenes["final"] = ("Feliz Natal!", "Um abraço do Papai Noel!", "COM CARINHO", 4)
    return scenes


def prepare_demo_clips(voice):
    CLIP_ROOT.mkdir(parents=True, exist_ok=True)
    for key, scene in reusable_scenes().items():
        with tempfile.TemporaryDirectory(dir=CLIP_ROOT) as folder:
            clip = Path(folder) / f"{key}.mp4"
            render_segment(clip, scene, voice)
            clip.replace(CLIP_ROOT / clip.name)


def render_video(name, achievement, wish, gift, preview):
    voice = VOICE
    with tempfile.TemporaryDirectory(prefix="carta-noel-") as folder:
        work = Path(folder)
        greeting = work / "abertura.mp4"
        render_segment(greeting, ("Olá, " + name + "!", "Uma carta chegou especialmente para você.",
                                  "DO PAPAI NOEL", 5), voice, preview)
        if preview:
            return greeting.read_bytes(), bool(voice)
        keys = (f"presente-{GIFTS.index(gift) + 1}",
                f"conquista-{ACHIEVEMENTS.index(achievement) + 1}",
                f"incentivo-{WISHES.index(wish) + 1}", "final")
        for key in keys:
            shutil.copyfile(CLIP_ROOT / f"{key}.mp4", work / f"{key}.mp4")
        listing = work / "cenas.txt"
        listing.write_text("file 'abertura.mp4'\n" + "".join(f"file '{key}.mp4'\n" for key in keys),
                           encoding="utf-8")
        output = work / "recado.mp4"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "concat", "-safe", "1",
                        "-i", str(listing), "-c", "copy", "-movflags", "+faststart", str(output)],
                       check=True, timeout=20, capture_output=True)
        return output.read_bytes(), bool(voice)


def render_certificate(name, achievement):
    width, height = 1240, 877
    image = Image.new("RGB", (width, height), "#fff8e9")
    draw = ImageDraw.Draw(image)
    for inset in (36, 49):
        draw.rectangle((inset, inset, width - inset, height - inset), outline="#957044", width=3)
    centered(draw, OFFER["marca"].upper(), 135, width, font(27), "#385348")
    centered(draw, "Certificado de Conquista", 216, width, font(57, True), "#193631")
    centered(draw, "Concedido a", 334, width, font(28), "#385348")
    name_size = 51 if len(name) < 24 else 40
    centered(draw, name, 385, width, font(name_size, True), "#873843")
    message = f"O Papai Noel soube que você {achievement} este ano e ficou muito orgulhoso!"
    for index, line in enumerate(textwrap.wrap(message, width=64)):
        centered(draw, line, 495 + index * 39, width, font(26), "#193631")
    centered(draw, "Com carinho, Papai Noel", 665, width, font(32, True), "#873843")
    stream = io.BytesIO()
    image.save(stream, "PDF", resolution=106)
    return stream.getvalue()


def database():
    connection = sqlite3.connect(DATA / "pedidos.sqlite3")
    connection.row_factory = sqlite3.Row
    return connection


def prepare_database():
    DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(database()) as connection, connection:
        connection.execute("""CREATE TABLE IF NOT EXISTS pedidos (
            token_hash TEXT PRIMARY KEY, reference TEXT NOT NULL UNIQUE,
            message TEXT NOT NULL, letter INTEGER NOT NULL, cents INTEGER NOT NULL,
            paid INTEGER NOT NULL, demo INTEGER NOT NULL, created INTEGER NOT NULL
        )""")
        connection.execute("""CREATE TABLE IF NOT EXISTS hotmart_payment (
            transaction_id TEXT PRIMARY KEY, parent_id TEXT NOT NULL,
            product_id TEXT NOT NULL, reference TEXT, email TEXT,
            revoked INTEGER NOT NULL, received INTEGER NOT NULL
        )""")
        connection.execute("""CREATE TABLE IF NOT EXISTS hotmart_delivery (
            reference TEXT PRIMARY KEY, transaction_id TEXT NOT NULL,
            email TEXT NOT NULL, sent INTEGER NOT NULL DEFAULT 0
        )""")
    purge_expired()


def purge_expired():
    with closing(database()) as connection, connection:
        expired = connection.execute(
            "DELETE FROM pedidos WHERE created < ? RETURNING token_hash",
            (int(time.time()) - RETENTION_SECONDS,),
        ).fetchall()
        connection.execute("DELETE FROM hotmart_payment WHERE received < ?",
                           (int(time.time()) - RETENTION_SECONDS,))
        connection.execute("DELETE FROM hotmart_delivery WHERE reference NOT IN (SELECT reference FROM pedidos)")
    for row in expired:
        shutil.rmtree(DATA / row["token_hash"], ignore_errors=True)


def mercado_pago(path, body=None):
    request = Request(
        "https://api.mercadopago.com" + path,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + MP_TOKEN, "Content-Type": "application/json"},
    )
    with urlopen(request, timeout=12) as response:
        return json.load(response)


def hotmart_delivery_token(reference):
    digest = hmac.digest(LINK_SECRET.encode(), ("entrega:" + reference).encode(), "sha256")
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def make_order(message, letter):
    purge_expired()
    reference = uuid.uuid4().hex if PAYMENT_MODE == "hotmart" else str(uuid.uuid4())
    if PAYMENT_MODE == "hotmart":
        token = hotmart_delivery_token(reference)
        letter = False
    else:
        token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    items = [{"id": "recado", "title": OFFER["marca"] + " · Vídeo e certificado",
              "currency_id": "BRL", "quantity": 1, "unit_price": OFFER["preco_centavos"] / 100}]
    cents = OFFER["preco_centavos"]
    if letter:
        cents += OFFER["adicional_centavos"]
        items.append({"id": "carta", "title": "Cartinha personalizada em PDF",
                      "currency_id": "BRL", "quantity": 1, "unit_price": OFFER["adicional_centavos"] / 100})
    with closing(database()) as connection, connection:
        connection.execute("INSERT INTO pedidos VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                           (token_hash, reference, json.dumps(message, ensure_ascii=False),
                            letter, cents, not LIVE, not LIVE, int(time.time())))
    if not LIVE:
        return {"token": token}
    if PAYMENT_MODE == "hotmart":
        checkout = urlsplit(HOTMART_CHECKOUT)
        parameters = dict(parse_qsl(checkout.query, keep_blank_values=True))
        parameters["sck"] = reference
        return {"pagamento": checkout._replace(query=urlencode(parameters)).geturl()}
    return_url = PUBLIC_URL + "/#pedido=" + token
    checkout = mercado_pago("/checkout/preferences", {
        "items": items, "external_reference": reference,
        "back_urls": dict.fromkeys(("success", "pending", "failure"), return_url),
        "auto_return": "approved",
    })
    url = urlsplit(checkout["init_point"])
    if url.scheme != "https" or not (
        url.hostname == "mercadopago.com.br" or (url.hostname or "").endswith(".mercadopago.com.br")
    ):
        raise RuntimeError("Endereço de pagamento inesperado.")
    return {"pagamento": checkout["init_point"]}


def find_order(token):
    if len(token) != 43 or not all(c.isascii() and (c.isalnum() or c in "_-") for c in token):
        return None
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    with closing(database()) as connection:
        return connection.execute("SELECT * FROM pedidos WHERE token_hash = ? AND created >= ? AND demo = ?",
                                  (token_hash, int(time.time()) - RETENTION_SECONDS, not LIVE)).fetchone()


def check_payment(order):
    if order["paid"] or PAYMENT_MODE != "mercadopago":
        return bool(order["paid"])
    query = urlencode({"external_reference": order["reference"], "sort": "date_created",
                       "criteria": "desc", "range": "date_created"})
    response = mercado_pago("/v1/payments/search?" + query)
    for payment in response["results"]:
        if (payment.get("external_reference") == order["reference"]
                and payment.get("status") == "approved"
                and payment.get("currency_id") == "BRL"
                and Decimal(str(payment.get("transaction_amount"))) == Decimal(order["cents"]) / 100):
            with closing(database()) as connection, connection:
                connection.execute("UPDATE pedidos SET paid = 1 WHERE token_hash = ?", (order["token_hash"],))
            return True
    return False


def record_hotmart_event(payload):
    event = payload["event"]
    if event not in ("PURCHASE_APPROVED", "PURCHASE_REFUNDED", "PURCHASE_CHARGEBACK", "PURCHASE_CANCELED"):
        return
    data = payload["data"]
    purchase = data["purchase"]
    product = str(data["product"]["id"])
    if product not in (PRODUCT_ID, LETTER_PRODUCT_ID):
        return
    transaction = purchase["transaction"]
    if not isinstance(transaction, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", transaction):
        raise ValueError("Transação inválida.")
    parent = (purchase.get("order_bump") or {}).get("parent_purchase_transaction") or transaction
    reference = (purchase.get("origin") or {}).get("sck")
    email = (data.get("buyer") or {}).get("email")
    revoked = event != "PURCHASE_APPROVED"
    if product == PRODUCT_ID and not revoked and (
        not isinstance(reference, str) or not re.fullmatch(r"[0-9a-f]{32}", reference)
        or not isinstance(email, str) or not re.fullmatch(r"[^@\s,;<>]+@[^@\s,;<>]+", email)
    ):
        raise ValueError("Pedido ou e-mail ausente.")
    with closing(database()) as connection, connection:
        connection.execute("""INSERT INTO hotmart_payment VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(transaction_id) DO UPDATE SET revoked = MAX(revoked, excluded.revoked),
            reference = COALESCE(hotmart_payment.reference, excluded.reference),
            email = COALESCE(hotmart_payment.email, excluded.email)""",
            (transaction, parent, product, reference, email, revoked, int(time.time())))
        main = connection.execute("""SELECT * FROM hotmart_payment
            WHERE transaction_id = ? AND product_id = ?""", (transaction if product == PRODUCT_ID else parent, PRODUCT_ID)).fetchone()
        if main is None or not main["reference"]:
            return
        order = connection.execute("SELECT token_hash FROM pedidos WHERE reference = ? AND demo = 0",
                                   (main["reference"],)).fetchone()
        if order is None:
            return
        delivery = connection.execute("SELECT transaction_id FROM hotmart_delivery WHERE reference = ?",
                                      (main["reference"],)).fetchone()
        if delivery and delivery["transaction_id"] != main["transaction_id"]:
            return
        letter = connection.execute("""SELECT 1 FROM hotmart_payment
            WHERE parent_id = ? AND product_id = ? AND revoked = 0""",
            (main["transaction_id"], LETTER_PRODUCT_ID)).fetchone()
        connection.execute("UPDATE pedidos SET paid = ?, letter = ? WHERE token_hash = ?",
                           (not main["revoked"], bool(letter), order["token_hash"]))
        if not main["revoked"] and main["email"]:
            connection.execute("""INSERT OR IGNORE INTO hotmart_delivery
                (reference, transaction_id, email) VALUES (?, ?, ?)""",
                (main["reference"], main["transaction_id"], main["email"]))


def send_delivery_email(order):
    subject = "Seu recado do Papai Noel está pronto"
    link = PUBLIC_URL + "/#pedido=" + hotmart_delivery_token(order["reference"])
    body = "Abra seu link para assistir ao vídeo e baixar os arquivos do pedido.\n\n" + link
    if RESEND_KEY:
        request = Request("https://api.resend.com/emails", data=json.dumps({
            "from": RESEND_FROM, "to": [order["email"]], "subject": subject, "text": body,
        }).encode(), headers={
            "Authorization": "Bearer " + RESEND_KEY,
            "Content-Type": "application/json",
            "Idempotency-Key": "noel-delivery-" + order["reference"],
        })
        with urlopen(request, timeout=15) as response:
            if not json.load(response).get("id"):
                raise ValueError("Identificador de entrega ausente.")
        return
    message = EmailMessage()
    message["From"] = SMTP_FROM
    message["To"] = order["email"]
    message["Subject"] = subject
    message["Message-ID"] = f'<{order["reference"]}@{urlsplit(PUBLIC_URL).hostname}>'
    message.set_content(body)
    with smtplib.SMTP_SSL(SMTP_HOST, int(os.environ.get("NOEL_SMTP_PORT", "465")), timeout=15) as smtp:
        smtp.login(os.environ["NOEL_SMTP_USER"], os.environ["NOEL_SMTP_PASSWORD"])
        smtp.send_message(message)


def send_pending_email():
    with closing(database()) as connection:
        pending = connection.execute("""SELECT h.reference, h.email FROM hotmart_delivery h
            JOIN pedidos p ON p.reference = h.reference WHERE h.sent = 0 AND p.paid = 1""").fetchall()
        for order in pending:
            try:
                send_delivery_email(order)
            except (OSError, ValueError):
                continue
            with connection:
                connection.execute("UPDATE hotmart_delivery SET sent = 1, email = '' WHERE reference = ?",
                                   (order["reference"],))
                connection.execute("UPDATE hotmart_payment SET email = NULL WHERE reference = ? AND product_id = ?",
                                   (order["reference"], PRODUCT_ID))


def render_letter(name, achievement, wish, gift):
    page = Image.new("RGB", (1240, 1754), "#fff8e9")
    draw = ImageDraw.Draw(page)
    draw.rectangle((46, 46, 1194, 1708), outline="#957044", width=4)
    centered(draw, OFFER["marca"], 170, 1240, font(28), "#385348")
    centered(draw, "Uma cartinha para você", 285, 1240, font(62, True), "#193631")
    lines = [f"Olá, {name}!", f"Soube que você {achievement} este ano. Que orgulho!",
             f"Soube do seu pedido de Natal, {gift}." if gift != "surpresa" else "Seu pedido de Natal fica em segredo.",
             f"Para o próximo ano, espero que você {wish}.", "Com carinho, Papai Noel"]
    y = 475
    for paragraph in lines:
        for line in textwrap.wrap(paragraph, 56):
            centered(draw, line, y, 1240, font(34, True), "#193631")
            y += 54
        y += 65
    stream = io.BytesIO()
    page.save(stream, "PDF", resolution=150)
    return stream.getvalue()


def order_video(order, message):
    key = order["token_hash"]
    with ORDER_LOCKS[int(key[0], 16)]:
        folder = DATA / key
        output = folder / "recado.mp4"
        if not output.exists():
            if not RENDER_SLOTS.acquire(blocking=False):
                raise BlockingIOError
            try:
                video, _ = render_video(*message, False)
                folder.mkdir(mode=0o700, exist_ok=True)
                staged = folder / "gerando.mp4"
                staged.write_bytes(video)
                staged.replace(output)
            finally:
                RENDER_SLOTS.release()
        return output.read_bytes()


class Handler(BaseHTTPRequestHandler):
    def log_request(self, code="-", size="-"):
        # Keep delivery links and provider return parameters out of request logs.
        return

    def send_file(self, data, mime, filename=None, voice=None):
        total = len(data)
        content_range = None
        if mime == "video/mp4" and not filename:
            range_match = re.fullmatch(r"bytes=(\d{0,13})-(\d{0,13})", self.headers.get("Range", ""))
            if range_match and any(range_match.groups()):
                start, end = range_match.groups()
                first = int(start) if start else max(0, total - int(end))
                last = min(int(end), total - 1) if start and end else total - 1
                if first > last:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{total}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                content_range = f"bytes {first}-{last}/{total}"
                data = data[first:last + 1]
        self.send_response(206 if content_range else 200)
        if mime == "video/mp4" and not filename:
            self.send_header("Accept-Ranges", "bytes")
        if content_range:
            self.send_header("Content-Range", content_range)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        if voice is not None:
            self.send_header("X-Noel-Voice", "yes" if voice else "no")
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, data):
        self.send_file(json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            self.send_file((ROOT / "index.html").read_bytes(), "text/html; charset=utf-8")
        elif path == "/exemplo.mp4":
            self.send_file((ROOT / "exemplo.mp4").read_bytes(), "video/mp4")
        elif path == "/api/oferta":
            self.send_json({**OFFER, "demo": not LIVE, "pagamento": PAYMENT_MODE})
        elif path.startswith("/api/pedido/"):
            parts = path.removeprefix("/api/pedido/").split("/")
            try:
                self.serve_order(parts[0], parts[1:])
            except BlockingIOError:
                self.send_error(503, "Gerador ocupado")
            except (OSError, RuntimeError, InvalidOperation, KeyError, subprocess.SubprocessError):
                self.send_error(502, "Pedido temporariamente indisponivel")
        else:
            self.send_error(404)

    def serve_order(self, token, parts):
        order = find_order(token)
        if order is None or len(parts) > 1:
            self.send_error(404)
            return
        message = json.loads(order["message"])
        name, achievement, wish, gift = message
        if not parts:
            paid = check_payment(order)
            self.send_json({"pago": paid, **({"nome": name, "conquista": achievement,
                                             "carta": bool(order["letter"])} if paid else {})})
        elif not order["paid"]:
            self.send_error(403)
        elif parts[0] in ("video", "baixar-video"):
            filename = "recado-do-noel.mp4" if parts[0] == "baixar-video" else None
            self.send_file(order_video(order, message), "video/mp4", filename)
        elif parts[0] == "certificado":
            self.send_file(render_certificate(name, achievement), "application/pdf", "certificado-do-noel.pdf")
        elif parts[0] == "carta" and order["letter"]:
            self.send_file(render_letter(*message), "application/pdf", "cartinha-do-noel.pdf")
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path == "/api/hotmart":
            if PAYMENT_MODE != "hotmart" or not hmac.compare_digest(
                self.headers.get("X-HOTMART-HOTTOK", "").encode(), HOTMART_TOKEN.encode()
            ):
                self.send_error(403)
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 1 <= size <= 65536 or self.headers.get_content_type() != "application/json":
                    raise ValueError
                record_hotmart_event(json.loads(self.rfile.read(size)))
            except (ValueError, TypeError, KeyError, AttributeError):
                self.send_error(400, "Notificacao invalida")
                return
            except sqlite3.Error:
                self.send_error(503, "Notificacao temporariamente indisponivel")
                return
            self.send_json({"recebido": True})
            return
        if self.path not in ("/api/previa", "/api/pedido"):
            self.send_error(404)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 1 <= size <= 4096 or self.headers.get_content_type() != "application/json":
                raise ValueError
            payload = json.loads(self.rfile.read(size))
            message = read_message(payload)
            letter = payload.get("carta", False)
            if not isinstance(letter, bool):
                raise ValueError
        except (ValueError, UnicodeError):
            self.send_error(400, "Dados do recado invalidos")
            return
        try:
            if self.path == "/api/pedido":
                self.send_json(make_order(message, letter))
                return
            if not RENDER_SLOTS.acquire(blocking=False):
                self.send_error(503, "Gerador ocupado")
                return
            try:
                video, voice = render_video(*message, True)
            finally:
                RENDER_SLOTS.release()
            self.send_file(video, "video/mp4", voice=voice)
        except (OSError, RuntimeError, KeyError, subprocess.SubprocessError):
            self.send_error(502, "Nao foi possivel preparar o recado")


if __name__ == "__main__":
    if sys.argv[1:] == ["--preparar-trechos"]:
        prepare_demo_clips(VOICE)
    else:
        missing = [key for key in reusable_scenes() if not (CLIP_ROOT / f"{key}.mp4").is_file()]
        if missing:
            sys.exit("Prepare os trechos com python3 servidor.py --preparar-trechos.")
        if PAYMENT_MODE not in ("demo", "mercadopago", "hotmart"):
            sys.exit("NOEL_PAGAMENTO deve ser demo, mercadopago ou hotmart.")
        origin = urlsplit(PUBLIC_URL)
        if LIVE and (origin.scheme != "https" or not origin.hostname
                     or origin.path or origin.query or origin.fragment or origin.username):
            sys.exit("Configure NOEL_PUBLIC_URL com a origem HTTPS do site.")
        if PAYMENT_MODE == "mercadopago" and not MP_TOKEN:
            sys.exit("Configure MP_ACCESS_TOKEN.")
        if PAYMENT_MODE == "hotmart":
            checkout = urlsplit(HOTMART_CHECKOUT)
            email_ready = bool(RESEND_FROM) if RESEND_KEY else all((
                SMTP_HOST, SMTP_FROM, os.environ.get("NOEL_SMTP_USER"), os.environ.get("NOEL_SMTP_PASSWORD")
            ))
            if (checkout.scheme != "https" or checkout.netloc != "pay.hotmart.com"
                    or not checkout.path.strip("/") or not HOTMART_TOKEN or len(LINK_SECRET) < 32
                    or not email_ready):
                sys.exit("Configure checkout, webhook e e-mail da Hotmart antes de habilitar esse modo.")
        prepare_database()
        import threading
        def deliver():
            while True:
                try:
                    send_pending_email()
                except sqlite3.Error:
                    pass
                time.sleep(10)
        if PAYMENT_MODE == "hotmart":
            threading.Thread(target=deliver, daemon=True).start()
        def sweep():
            while True:
                time.sleep(3600)
                purge_expired()
        threading.Thread(target=sweep, daemon=True).start()
        port = int(os.environ.get("PORT", os.environ.get("NOEL_PORT", "8000")))
        host = os.environ.get("NOEL_HOST", "127.0.0.1")
        print(f"Servidor do Noel na porta {port}.", flush=True)
        ThreadingHTTPServer((host, port), Handler).serve_forever()
