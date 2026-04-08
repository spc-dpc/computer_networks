import socket
import ssl
import threading
import os
import queue
import time
from fpdf import FPDF
from PIL import Image
from docx import Document
import PyPDF2
import csv

HOST = "10.254.2.27"
PORT = 5000
BUFFER = 65536

job_queue = queue.PriorityQueue()

VALID = {
    ".txt": ["pdf", "docx", "csv", "bin"],
    ".docx": ["txt", "pdf", "csv", "bin"],
    ".pdf": ["txt", "docx", "csv", "bin"],
    ".csv": ["txt", "pdf", "bin"],
    ".png": ["jpg", "bin"],
    ".jpg": ["png", "bin"],
    ".jpeg": ["png", "bin"],
    ".bin": ["txt", "pdf", "docx", "csv", "png", "jpg"]
}


def convert_file(filename, fmt):
    name, ext = os.path.splitext(filename)
    ext = ext.lower()
    fmt = fmt.lower()

    # UNIVERSAL → BIN
    if fmt == "bin":
        out = name + ".bin"
        with open(filename, "rb") as f:
            data = f.read()

        binary = ""
        for byte in data:
            binary += format(byte, '08b') + " "

        with open(out, "w", encoding="utf-8") as f:
            f.write(binary)

        return out

    # BIN → ORIGINAL
    if ext == ".bin":
        out = name + "_restored." + fmt

        with open(filename, "r", encoding="utf-8") as f:
            bits = f.read().split()

        data = bytearray()
        for b in bits:
            try:
                data.append(int(b, 2))
            except:
                pass

        with open(out, "wb") as f:
            f.write(data)

        return out

    # TXT
    if ext == ".txt" and fmt == "pdf":
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Arial", size=12)
        with open(filename, encoding="utf-8") as f:
            pdf.multi_cell(0, 10, f.read())
        out = name + ".pdf"
        pdf.output(out)
        return out

    elif ext == ".txt" and fmt == "docx":
        doc = Document()
        with open(filename, encoding="utf-8") as f:
            for line in f:
                doc.add_paragraph(line.strip())
        out = name + ".docx"
        doc.save(out)
        return out

    elif ext == ".txt" and fmt == "csv":
        out = name + ".csv"
        with open(filename, encoding="utf-8") as f:
            with open(out, "w", newline='') as o:
                writer = csv.writer(o)
                for line in f:
                    writer.writerow([line.strip()])
        return out

    # DOCX
    elif ext == ".docx" and fmt == "txt":
        doc = Document(filename)
        out = name + ".txt"
        with open(out, "w", encoding="utf-8") as f:
            for p in doc.paragraphs:
                f.write(p.text + "\n")
        return out

    elif ext == ".docx" and fmt == "pdf":
        doc = Document(filename)
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Arial", size=12)
        for p in doc.paragraphs:
            pdf.multi_cell(0, 10, p.text)
        out = name + ".pdf"
        pdf.output(out)
        return out

    elif ext == ".docx" and fmt == "csv":
        doc = Document(filename)
        out = name + ".csv"
        with open(out, "w", newline='') as f:
            writer = csv.writer(f)
            for p in doc.paragraphs:
                writer.writerow([p.text])
        return out

    # PDF
    elif ext == ".pdf" and fmt == "txt":
        reader = PyPDF2.PdfReader(filename)
        out = name + ".txt"
        with open(out, "w", encoding="utf-8") as f:
            for page in reader.pages:
                f.write(page.extract_text() or "")
        return out

    elif ext == ".pdf" and fmt == "docx":
        reader = PyPDF2.PdfReader(filename)
        doc = Document()
        for page in reader.pages:
            doc.add_paragraph(page.extract_text() or "")
        out = name + ".docx"
        doc.save(out)
        return out

    elif ext == ".pdf" and fmt == "csv":
        reader = PyPDF2.PdfReader(filename)
        out = name + ".csv"
        with open(out, "w", newline='') as f:
            writer = csv.writer(f)
            for page in reader.pages:
                for line in (page.extract_text() or "").split("\n"):
                    writer.writerow([line])
        return out

    # CSV
    elif ext == ".csv" and fmt == "txt":
        out = name + ".txt"
        with open(filename) as f:
            reader = csv.reader(f)
            with open(out, "w", encoding="utf-8") as o:
                for row in reader:
                    o.write(", ".join(row) + "\n")
        return out

    elif ext == ".csv" and fmt == "pdf":
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Arial", size=12)
        with open(filename) as f:
            for line in f:
                pdf.cell(0, 10, line.strip(), ln=True)
        out = name + ".pdf"
        pdf.output(out)
        return out

    # IMAGE
    elif ext in [".png", ".jpg", ".jpeg"] and fmt == "jpg":
        out = name + ".jpg"
        Image.open(filename).convert("RGB").save(out)
        return out

    elif ext in [".png", ".jpg", ".jpeg"] and fmt == "png":
        out = name + ".png"
        Image.open(filename).convert("RGB").save(out)
        return out

    return None


def worker():
    while True:
        size, filename, fmt, conn = job_queue.get()
        ext = os.path.splitext(filename)[1].lower()

        if ext not in VALID or fmt not in VALID[ext]:
            conn.send(b"ERROR")
            conn.close()
            job_queue.task_done()
            continue

        converted = convert_file(filename, fmt)

        if not converted or not os.path.exists(converted):
            conn.send(b"ERROR")
            conn.close()
            job_queue.task_done()
            continue

        conn.send((converted + "\n").encode())
        time.sleep(0.1)

        with open(converted, "rb") as f:
            data = f.read()

        conn.send(str(len(data)).encode().ljust(16))
        conn.sendall(data)

        conn.close()
        job_queue.task_done()


def handle_client(conn):
    header = conn.recv(1024).decode()

    if "|" not in header:
        conn.close()
        return

    filename, fmt = header.split("|", 1)

    size = int(conn.recv(16).decode().strip())

    data = b''
    while len(data) < size:
        chunk = conn.recv(BUFFER)
        if not chunk:
            break
        data += chunk

    with open(filename, "wb") as f:
        f.write(data)

    job_queue.put((size, filename, fmt, conn))


def start_server():
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain("cert.pem", "key.pem")

    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    server.bind((HOST, PORT))
    server.listen()

    print("✅ Server Running+SSL")

    for _ in range(3):
        threading.Thread(target=worker, daemon=True).start()

    while True:
        client, addr = server.accept()
        secure = context.wrap_socket(client, server_side=True)
        threading.Thread(target=handle_client, args=(secure,)).start()


if __name__ == "__main__":
    start_server()